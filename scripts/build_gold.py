"""build_gold.py — 从权威结构化库确定性生成金标准（独立于技能的自由网页检索）。

用途: 解决「金标准来自技能自身输出」的循环。金标准改由免密钥权威 API 生成:
    - Crossref   works/{doi} -> funder[]        => funding 金标准（论文自报资助）
    - DataCite  dois/{doi}（arXiv/Zenodo 等）    => funding 兜底（Crossref 失败/空时）
    - openFDA    510(k) 按 device_name 检索     => product 金标准（美国在售医疗器械）
    - NMPA UDI  本地索引（scripts/udi_index.py）=> product 金标准（中国在售器械，官方公开免密钥）
    - OpenAlex   works/doi:{doi}                => paper/competitor 金标准（引用/相关工作）

独立性边界（诚实声明）:
    - 数据源与技能的网页搜索通道解耦、可复现、可审计；但不等于「人类专家判断相关性」。
    - 检索词（device_term）与入选规则仍包含人为主观性，正式基准应由专家先定域再跑脚本。
    - 专利通道未实现：推荐键值源为 USPTO PatentsView（api.patentsview.org，免密钥），
      本开发环境对其 TLS 握手失败，故未接入验证；可用环境请按 PatentsView 查询语法补充，
      或改用 Espacenet OPS（需 key）／人工补充公开号。

用法:
    python build_gold.py --papers in.json --out gold.json [--udi udi.sqlite]
    in.json = {"papers": [{"id": "...", "doi": "...",
                           "device_terms": ["可选", "openFDA 检索词", "可为多词"],
                           "udi_terms": ["可选", "NMPA UDI 中文检索词", "可为多词"],
                           "product_code": "可选，openFDA 三级产品码（如 FRO=藻酸盐伤口敷料）",
                           "device_limit": 15, "udi_limit": 15, "timeout": 30}]}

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
