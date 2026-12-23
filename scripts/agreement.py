"""agreement.py — 双标注一致性（实体级 F1，作为「人类上限」参考）。

用法:
    python agreement.py --a gold-a.json --b gold-b.json

    两个 gold.json 使用相同的 papers[].gold[] 结构（benchmark/gold-labels.schema.json），
    分别由两名独立标注者产出。脚本对每篇论文做实体对齐（同类型内、规范化 key 相等或
    子串、或 label 交集），输出逐篇与宏平均 F1。

解释:
    - 两名标注者之间的 F1 是「该任务的人类上限」：技能相对金标准的 F1 不应显著超过它。
    - 自由发现式标注用实体集 F1；若改用「候选池逐条确认」范式，应算 Cohen's κ（见
      benchmark/annotation-plan.md），本脚本不实现 κ。

输出: 逐篇 F1、分类型 F1、宏平均 F1、逐条分歧（供第三位专家裁定）。
退出码: 0 正常；1 数据/解析错误；2 用法错误。只依赖标准库。
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ENTITY_TYPES = {"patent", "product", "competitor", "funding", "funding_opportunity", "investor"}
_SUFFIXES = frozenset(
    {
        "incorporated", "inc", "ltd", "limited", "llc", "corp", "corporation",
        "co", "company", "plc", "gmbh", "ag", "sa", "nv", "bv", "kk",
        "股份有限公司", "有限公司", "有限责任公司", "集团",
    }
)
_CN_SUFFIXES_ORDERED = ("股份有限公司", "有限责任公司", "有限公司", "集团")
_NON_ALNUM_RE = re.compile(r"[^0-9a-z\u4e00-\u9fff]+")


def normalize(name: str) -> str:
    text = name.lower().strip()
    while True:
        for suffix in _CN_SUFFIXES_ORDERED:
            if text.endswith(suffix):
                text = text[: -len(suffix)]
                break
        else:
            break
    text = _NON_ALNUM_RE.sub(" ", text)
    parts = [p for p in text.split() if p not in _SUFFIXES]
    while parts and parts[0] == "the":
        parts = parts[1:]
    return " ".join(parts)


def _keys_match(ka: str, kb: str) -> bool:
    if ka and kb and ka == kb:
        return True
    if ka and kb and len(ka) >= 5 and ka in kb:
        return True
    if ka and kb and len(kb) >= 5 and kb in ka:
        return True
    return False


def _blob(g: dict) -> str:
    return normalize(" ".join([str(g.get("key") or "")] + [str(l) for l in g.get("labels", [])]))


def _token_or_substr(lb: str, rtext: str) -> bool:
    """标签命中：整词相等优先；纯 Latin 标签仅长度≥6 才允许子串，CJK ≥2 字即允许子串。"""
    if not lb:
        return False
    if lb in rtext.split():
        return True
    cjk = sum(1 for ch in lb if "\u4e00" <= ch <= "\u9fff")
    if cjk >= 2 and lb in rtext:
        return True
    ascii_alpha = sum(1 for ch in lb if ch.isascii() and ch.isalpha())
    if ascii_alpha >= 6 and lb in rtext:
        return True
    return False


def entities_match(a: dict, b: dict) -> bool:
    if a.get("type") != b.get("type"):
        return False
    ka, kb = normalize(str(a.get("key") or "")), normalize(str(b.get("key") or ""))
    if _keys_match(ka, kb):
        return True
    for lab in a.get("labels", []):
        if _token_or_substr(normalize(str(lab)), _blob(b)):
            return True
    for lab in b.get("labels", []):
        if _token_or_substr(normalize(str(lab)), _blob(a)):
            return True
    return False


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise SystemExit(f"无法读取 {path}：{exc}")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"无法解析 {path}：{exc}")
    if not isinstance(data, dict):
        raise SystemExit(f"{path} 顶层不是 JSON 对象")
    return data


def _papers_by_id(data: dict) -> dict:
    papers = data.get("papers")
    if not isinstance(papers, list) or not papers:
        raise SystemExit("gold 中无 papers")
    return {p.get("id", "?"): p for p in papers}


def _align(a_ents: list[dict], b_ents: list[dict]) -> tuple[int, list, list]:
    """贪心一一匹配；返回 (命中数, A未命中, B未命中)。"""
    matched_b = set()
    hits = 0
    a_miss, b_miss = [], []
    for ia, a in enumerate(a_ents):
        for ib, b in enumerate(b_ents):
            if ib in matched_b:
                continue
            if entities_match(a, b):
                matched_b.add(ib)
                hits += 1
                break
        else:
            a_miss.append(a)
    for ib, b in enumerate(b_ents):
        if ib not in matched_b:
            b_miss.append(b)
    return hits, a_miss, b_miss


def _f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if (p + r) else 0.0


def _parse_args(argv: list[str]) -> tuple[Path, Path]:
    a = b = None
    i = 1
    while i < len(argv):
        if argv[i] == "--a" and i + 1 < len(argv):
            a = Path(argv[i + 1]); i += 2
        elif argv[i] == "--b" and i + 1 < len(argv):
            b = Path(argv[i + 1]); i += 2
        else:
            raise ValueError(f"未知或缺少参数：{argv[i]}")
    if a is None or b is None:
        raise ValueError("需要 --a 与 --b")
    return a, b


def main(argv: list[str]) -> int:
    try:
        a_path, b_path = _parse_args(argv)
    except ValueError as exc:
        print("用法：python agreement.py --a gold-a.json --b gold-b.json", file=sys.stderr)
        print(f"{exc}", file=sys.stderr)
        return 2

    pa = _papers_by_id(_load(a_path))
    pb = _papers_by_id(_load(b_path))
    common = sorted(set(pa) & set(pb))
    if not common:
        print("两个文件无共同 paper id", file=sys.stderr)
        return 1

    per_type_hits = defaultdict(int)
    per_type_a = defaultdict(int)
    per_type_b = defaultdict(int)
    paper_f1: list[float] = []
    diffs: list[tuple[str, str, str]] = []

    for pid in common:
        a_ents = [g for g in pa[pid].get("gold", []) if g.get("type") in ENTITY_TYPES]
        b_ents = [g for g in pb[pid].get("gold", []) if g.get("type") in ENTITY_TYPES]
        if not a_ents and not b_ents:
            p = r = f1 = 1.0
            paper_f1.append(f1)
            print(f"{pid}: 双方均未标注（记为一致 F1=1.0）")
            continue
        hits, a_miss, b_miss = _align(a_ents, b_ents)
        p = hits / len(a_ents) if a_ents else 0.0
        r = hits / len(b_ents) if b_ents else 0.0
        f1 = _f1(p, r)
        paper_f1.append(f1)
        print(f"{pid}: 命中 {hits}/{len(a_ents)} vs {len(b_ents)}  P={p:.2f} R={r:.2f} F1={f1:.2f}")
        for a in a_ents:
            per_type_a[a["type"]] += 1
        for b in b_ents:
            per_type_b[b["type"]] += 1
        # 命中数按 A 侧归属类型近似分配到各类型
        a_hit_types: dict[str, int] = defaultdict(int)
        matched_b = set()
        for a in a_ents:
            for ib, b in enumerate(b_ents):
                if ib in matched_b:
                    continue
                if entities_match(a, b):
                    matched_b.add(ib)
                    a_hit_types[a["type"]] += 1
                    break
        for t, n in a_hit_types.items():
            per_type_hits[t] += n
        for m in a_miss:
            diffs.append((pid, "A-only", f"{m.get('type')}:{m.get('key')}"))
        for m in b_miss:
            diffs.append((pid, "B-only", f"{m.get('type')}:{m.get('key')}"))

    print("\n== 分类型一致性（仅统计双方至少一方标注的类型）==")
    for t in sorted(ENTITY_TYPES):
        if per_type_a[t] == 0 and per_type_b[t] == 0:
            continue
        p = per_type_hits[t] / per_type_a[t] if per_type_a[t] else 0.0
        r = per_type_hits[t] / per_type_b[t] if per_type_b[t] else 0.0
        print(f"{t:12s} P={p:.2f} R={r:.2f} F1={_f1(p, r):.2f}  (A={per_type_a[t]}, B={per_type_b[t]}, 命中={per_type_hits[t]})")

    macro = sum(paper_f1) / len(paper_f1) if paper_f1 else 0.0
    print(f"\n逐篇宏平均 F1 = {macro:.3f}（n={len(common)} 篇）—— 人类一致性上限参考")

    if diffs:
        print("\n== 分歧（供第三位专家裁定）==")
        for pid, side, ent in diffs:
            print(f"  {pid}  {side}  {ent}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
