"""build_gold.py — 从权威结构化库确定性生成金标准（独立于技能的自由网页检索）。

用途: 解决「金标准来自技能自身输出」的循环。金标准改由免密钥权威 API 生成:
    - Crossref   works/{doi} -> funder[]        => funding 金标准（论文自报资助）
    - DataCite  dois/{doi}（arXiv/Zenodo 等）    => funding 兜底（Crossref 失败/空时）
    - openFDA    510(k) 按 device_name 检索     => product 金标准（美国在售医疗器械）
    - NMPA UDI  本地索引（scripts/udi_index.py）=> product 金标准（中国在售器械，官方公开免密钥）
    - OpenAlex   works/doi:{doi}                => paper/competitor 金标准（引用/相关工作）
    - EPO OPS    published-data/search（CQL）    => patent 金标准（需免费注册的 key，见下）

独立性边界（诚实声明）:
    - 数据源与技能的网页搜索通道解耦、可复现、可审计；但不等于「人类专家判断相关性」。
    - 检索词（device_term）与入选规则仍包含人为主观性，正式基准应由专家先定域再跑脚本。
    - 专利通道需 key：EPO OPS（ops.epo.org，免费注册，4 GB/周）或 USPTO ODP（api.uspto.gov，
      需 USPTO.gov 账户 + ID.me 验证 + MFA）。本环境无 key，故该通道的联网环节未验证；
      设置环境变量 EPO_OPS_KEY / EPO_OPS_SECRET 后自动启用，未设置则跳过并提示。
      无 key 的替代路径：`patent_numbers` 人工核对公开号后写入（仍由脚本统一转 gold 条目）。

用法:
    python build_gold.py --papers in.json --out gold.json [--udi udi.sqlite]
    in.json = {"papers": [{"id": "...", "doi": "...",
                           "device_terms": ["可选", "openFDA 检索词", "可为多词"],
                           "udi_terms": ["可选", "NMPA UDI 中文检索词", "可为多词"],
                           "patent_terms": ["可选", "EPO OPS 标题检索词"],
                           "patent_numbers": ["可选，人工核对过的公开号（无 key 通道）"],
                           "product_code": "可选，openFDA 三级产品码（如 FRO=藻酸盐伤口敷料）",
                           "device_limit": 15, "udi_limit": 15, "patent_limit": 10,
                           "timeout": 30}]}

定域纪律（重要）: 检索词必须与论文方向对齐，用方向相关的多词并集
（如「水凝胶敷料 + 藻酸盐 + 米诺环素」），而不是单一材料词（如只查「藻酸盐」）。
单一窄词会把 Recall 压成下界，并混入相邻产品类（藻酸盐敷料 vs 牙科藻酸盐印模材料）。
单数字段 device_term/udi_term 仍兼容（视作单元素列表）。

输出 gold.json 直接兼容 benchmark/gold-labels.schema.json，供 eval_benchmark.py 读取。
退出码: 0 正常；1 数据/解析/网络错误；2 用法错误。仅标准库。
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "rcs-build-gold/1.0 (research evaluation; contact: local)"}


def _get(url: str, timeout: int) -> dict:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"请求失败 {url}：{type(exc).__name__}: {exc}")


def _crossref_funders(doi: str, timeout: int) -> list[dict]:
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
    msg = _get(url, timeout).get("message", {})
    out = []
    for f in msg.get("funder", []) or []:
        name = f.get("name") or ""
        awards = [a for a in f.get("award", []) or [] if a]
        if not name and not awards:
            continue
        out.append({
            "type": "funding",
            "key": name or awards[0],
            "labels": [x for x in [name] + awards if x],
            "notes": f"Crossref funder（DOI {f.get('DOI', '')}）",
        })
    return out


def _datacite_funders(doi: str, timeout: int) -> list[dict]:
    """DataCite 兜底：arXiv/Zenodo/figshare 等 DataCite 注册的 DOI 不在 Crossref。"""
    url = f"https://api.datacite.org/dois/{urllib.parse.quote(doi, safe='/')}"
    data = _get(url, timeout)
    attrs = (data.get("data") or {}).get("attributes") or {}
    out = []
    for f in attrs.get("fundingReferences", []) or []:
        name = f.get("funderName") or f.get("funder") or ""
        award = f.get("awardNumber") or ""
        if not name and not award:
            continue
        out.append({
            "type": "funding",
            "key": name or award,
            "labels": [x for x in [name, award] if x],
            "notes": "DataCite funder",
        })
    return out


def _openfda_products(term: str, limit: int, timeout: int, product_code: str = "") -> list[dict]:
    q = urllib.parse.quote(f'device_name:"{term}"')
    if product_code:
        q += urllib.parse.quote(f' AND product_code:"{product_code}"')
    url = f"https://api.fda.gov/device/510k.json?search={q}&limit={limit}"
    data = _get(url, timeout)
    out = []
    for r in data.get("results", []) or []:
        applicant = r.get("applicant") or ""
        device = r.get("device_name") or ""
        knum = r.get("k_number") or ""
        if not applicant and not device:
            continue
        labels = [x for x in [applicant, device] if x]
        out.append({
            "type": "product",
            "key": device or applicant,
            "labels": labels,
            "notes": f"FDA 510(k) {knum}，product_code={r.get('product_code', '')}",
        })
    return out


def _udi_products(term: str, db_path: str, limit: int) -> list[dict]:
    """NMPA UDI 本地索引（scripts/udi_index.py 生成）→ 中国在售器械金标准。

    按注册证号去重（同一证号多规格只算一个在售产品），避免颗粒度虚高。
    """
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    like = f"%{term}%"
    rows = con.execute(
        "SELECT * FROM devices WHERE name LIKE ? OR trade LIKE ? OR descr LIKE ? "
        "ORDER BY pubdate DESC, udi LIMIT ?",
        (like, like, like, limit * 5)).fetchall()
    con.close()
    out, seen = [], set()
    for r in rows:
        name = r["name"] or ""
        reg = r["registrant"] or ""
        dedup = r["cert"] or (name, reg)
        if dedup in seen:
            continue
        seen.add(dedup)
        out.append({
            "type": "product",
            "key": name or reg,
            "labels": [x for x in (name, r["trade"], reg) if x],
            "notes": f"NMPA UDI {r['cert'] or ''}，发布 {r['pubdate'] or ''}",
        })
        if len(out) >= limit:
            break
    return out


def _openalex_title(doi: str, timeout: int) -> str:
    url = f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi, safe='')}"
    w = _get(url, timeout)
    return w.get("title") or ""


# ------------------------------------------------------------------ EPO OPS 专利通道

_OPS_TOKEN: dict = {}


def _ops_token(key: str, secret: str, timeout: int) -> str:
    """OAuth client_credentials → access token（缓存 20 分钟，OPS token 有效期 20 分钟）。"""
    import base64
    now = time.time()
    if _OPS_TOKEN.get("token") and now - _OPS_TOKEN.get("ts", 0) < 1100:
        return _OPS_TOKEN["token"]
    basic = base64.b64encode(f"{key}:{secret}".encode()).decode()
    req = urllib.request.Request(
        "https://ops.epo.org/3.2/auth/accesstoken",
        data=b"grant_type=client_credentials",
        headers={**UA, "Authorization": f"Basic {basic}",
                 "Content-Type": "application/x-www-form-urlencoded"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"OPS 取 token 失败：{type(exc).__name__}: {exc}")
    token = data.get("access_token") or ""
    if not token:
        raise SystemExit("OPS 未返回 access_token（检查 key/secret 是否有效）")
    _OPS_TOKEN.update(token=token, ts=now)
    return token


def _txt(v, _depth: int = 0) -> str:
    """OPS JSON 值可能是 {"$": "..."}、字符串或嵌套/列表，统一递归取字符串。"""
    if _depth > 4:
        return ""
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, dict):
        if "$" in v:
            return str(v["$"]).strip()
        for k, sub in v.items():
            if k.startswith("@"):
                continue
            s = _txt(sub, _depth + 1)
            if s:
                return s
        return ""
    if isinstance(v, list):
        for it in v:
            s = _txt(it, _depth + 1)
            if s:
                return s
    return ""


def _parse_ops_search(data) -> list[dict]:
    """从 OPS search JSON 中防御性抽取 exchange-document → patent 金标准条目。"""
    docs: list[dict] = []

    def walk(o):
        if isinstance(o, dict):
            if "bibliographic-data" in o:
                docs.append(o)
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(data)
    out, seen = [], set()
    for d in docs:
        bd = d.get("bibliographic-data") or {}
        pub = ""
        pref = bd.get("publication-reference") or {}
        ids = pref.get("document-id") or []
        if isinstance(ids, dict):
            ids = [ids]
        for ident in ids:
            if not isinstance(ident, dict):
                continue
            country = _txt(ident.get("country"))
            num = _txt(ident.get("doc-number"))
            kind = _txt(ident.get("kind"))
            if country and num:
                pub = f"{country}{num}{kind}"
                break
        if not pub or pub in seen:
            continue
        seen.add(pub)
        title = _txt(bd.get("invention-title"))
        applicants = []
        parties = bd.get("parties") or {}
        app = parties.get("applicants") or {}
        alist = app.get("applicant") if isinstance(app, dict) else None
        if isinstance(alist, dict):
            alist = [alist]
        for a in alist or []:
            name = _txt((a or {}).get("applicant-name"))
            if name:
                applicants.append(name)
        labels = [x for x in [title] + applicants if x]
        if not labels:
            continue
        out.append({
            "type": "patent",
            "key": pub,
            "labels": labels,
            "notes": f"EPO OPS 检索（{title[:60]}）",
        })
    return out


def _epo_patents(term: str, limit: int, timeout: int) -> list[dict]:
    """EPO OPS 标题检索 → 专利金标准。需环境变量 EPO_OPS_KEY / EPO_OPS_SECRET（免费注册）。"""
    import os
    key = os.environ.get("EPO_OPS_KEY", "")
    secret = os.environ.get("EPO_OPS_SECRET", "")
    if not key or not secret:
        raise SystemExit(
            "未设置 EPO_OPS_KEY / EPO_OPS_SECRET（免费注册："
            "https://www.epo.org/en/searching-for-patents/data/web-services/ops）；"
            "或改用人工核对公开号写入 gold.json")
    token = _ops_token(key, secret, timeout)
    q = urllib.parse.quote(f'ti="{term}"')
    url = f"https://ops.epo.org/3.2/rest-services/published-data/search?q={q}&Range=1-{limit}"
    req = urllib.request.Request(url, headers={**UA, "Authorization": f"Bearer {token}",
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"OPS 检索失败（term={term}）：{type(exc).__name__}: {exc}")
    return _parse_ops_search(data)


def _manual_patents(items) -> list[dict]:
    """人工核对过的公开号 → patent 金标准（无 key 环境的补充路径）。

    items 元素可为字符串（公开号）或 {"number"/"key": "...", "title": "...", "assignee": "..."}。
    """
    out = []
    for it in items or []:
        if isinstance(it, str):
            num, title, assignee = it, "", ""
        elif isinstance(it, dict):
            num = str(it.get("number") or it.get("key") or "")
            title = str(it.get("title") or "")
            assignee = str(it.get("assignee") or "")
        else:
            continue
        num = num.strip()
        if not num:
            continue
        labels = [x for x in (title, assignee) if x] or [num]
        out.append({"type": "patent", "key": num, "labels": labels,
                    "notes": "人工提供公开号（无 key 通道，须标注来源 URL）"})
    return out


def _parse_args(argv: list[str]) -> tuple[Path, Path, str]:
    papers = out = None
    udi = ""
    i = 1
    while i < len(argv):
        if argv[i] == "--papers" and i + 1 < len(argv):
            papers = Path(argv[i + 1]); i += 2
        elif argv[i] == "--out" and i + 1 < len(argv):
            out = Path(argv[i + 1]); i += 2
        elif argv[i] == "--udi" and i + 1 < len(argv):
            udi = argv[i + 1]; i += 2
        else:
            raise ValueError(f"未知或缺少参数：{argv[i]}")
    if papers is None or out is None:
        raise ValueError("需要 --papers 与 --out")
    return papers, out, udi


def main(argv: list[str]) -> int:
    try:
        papers_path, out_path, udi_db = _parse_args(argv)
    except ValueError as exc:
        print("用法：python build_gold.py --papers in.json --out gold.json [--udi udi.sqlite]",
              file=sys.stderr)
        print(f"{exc}", file=sys.stderr)
        return 2

    try:
        spec = json.loads(papers_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"无法读取/解析 {papers_path}：{exc}", file=sys.stderr)
        return 1

    papers = spec.get("papers")
    if not isinstance(papers, list) or not papers:
        print("papers 列表为空", file=sys.stderr)
        return 1

    gold_papers = []
    for p in papers:
        pid = p.get("id", "?")
        doi = p.get("doi") or ""
        timeout = int(p.get("timeout", 30))
        gold = []
        print(f"== {pid}（doi={doi}）")
        if doi:
            funders: list[dict] = []
            try:
                funders = _crossref_funders(doi, timeout)
            except SystemExit as exc:
                print(f"   [Crossref 失败，尝试 DataCite] {exc}")
            if not funders:
                try:
                    funders = _datacite_funders(doi, timeout)
                except SystemExit as exc:
                    print(f"   [DataCite 失败] {exc}")
            gold += funders
            print(f"   funding：{len(funders)} 条（Crossref 优先，空/失败则 DataCite 兜底）")
            try:
                title = _openalex_title(doi, timeout)
                if title:
                    print(f"   paper（OpenAlex）：{title[:60]}")
            except SystemExit as exc:
                print(f"   [OpenAlex 失败] {exc}")
        terms = p.get("device_terms") or p.get("device_term")
        if isinstance(terms, str):
            terms = [terms]
        if terms:
            limit = int(p.get("device_limit", 15))
            pcode = p.get("product_code") or ""
            for term in terms:
                try:
                    gold += _openfda_products(term, limit, timeout, pcode)
                    print(f"   product（openFDA 510(k)，term={term}，limit={limit}，product_code={pcode or '不限'}）：已加入")
                except SystemExit as exc:
                    print(f"   [跳过 openFDA {term}] {exc}")
        udi_terms = p.get("udi_terms") or p.get("udi_term")
        if isinstance(udi_terms, str):
            udi_terms = [udi_terms]
        if udi_terms and udi_db:
            for term in udi_terms:
                try:
                    gold += _udi_products(term, udi_db, int(p.get("udi_limit", 15)))
                    print(f"   product（NMPA UDI，term={term}，limit={p.get('udi_limit', 15)}）：已加入")
                except (OSError, sqlite3.Error, KeyError) as exc:
                    print(f"   [跳过 UDI {term}] {exc}")
        patent_terms = p.get("patent_terms") or p.get("patent_term")
        if isinstance(patent_terms, str):
            patent_terms = [patent_terms]
        if patent_terms:
            plimit = int(p.get("patent_limit", 10))
            for term in patent_terms:
                try:
                    got = _epo_patents(term, plimit, timeout)
                    gold += got
                    print(f"   patent（EPO OPS，term={term}，Range=1-{plimit}）：{len(got)} 条")
                except SystemExit as exc:
                    print(f"   [跳过 OPS 专利 {term}] {exc}")
        patent_numbers = p.get("patent_numbers")
        if patent_numbers:
            got = _manual_patents(patent_numbers)
            gold += got
            print(f"   patent（人工公开号）：{len(got)} 条")
        gold_papers.append({"id": pid, "title": p.get("title", ""), "doi": doi,
                            "gold": gold, "source": "build_gold.py（结构化库自动生成）"})

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"papers": gold_papers}, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    total = sum(len(pp["gold"]) for pp in gold_papers)
    print(f"\n已写出 {out_path}：{len(gold_papers)} 篇、gold 实体 {total} 条。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
