"""eval_benchmark.py — 按实体类型计算 Precision / Recall / F1（专家金标准评测）。

用法:
    python eval_benchmark.py --gold gold.json --ledger evidence.jsonl

    gold.json（专家金标准，见 benchmark/gold-labels.schema.json）:
        {"papers": [{"id": "...", "title": "...",
                     "gold": [{"type": "patent|product|competitor|funding|funding_opportunity|investor",
                               "key": "规范键（专利号/DOI/规范化名称）",
                               "labels": ["同义名称..."]}, ...]}, ...]}

    --ledger 直接读技能产出的 evidence.jsonl，按 claim_type 映射实体类型:
        patent → patent；product_status → product；comparison → competitor；
        funding → source_type == "investor" ? investor
                : source_type == "paper" ? funding（论文自报资助）
                : funding_opportunity（可申请公共资金/政策）。
        其余 claim_type（performance/inference）不参与实体评测。

匹配（同类型内，规范化名称）:
    gold.key 与 ledger 实体 key 规范化相等或子串；或 gold.labels 任一规范化后
    出现在 ledger 实体的 text（object_id+statement+source_url+notes）中。
    正式基准应改用带消歧的实体对齐（同名异义/更名/子母公司），本脚本为骨架。

输出: 每类 Precision/Recall/F1、宏平均、微平均、各类实体计数。
Precision 分母为「去重后的检索实体（同类型 + 规范化 key）」；Recall 分子为「命中的 gold 实体数」。
宏平均仅统计已标注（gold>0）的类型，未标注类型不参与平均。
退出码: 0 正常；1 数据/解析错误；2 用法错误。只依赖标准库。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Iterable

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


def _strip_prefix(object_id: str) -> str:
    if ":" in object_id:
        head = object_id.split(":", 1)[0]
        if head.isascii() and head.isalpha():
            return object_id.split(":", 1)[1]
    return object_id


def ledger_entities(records: Iterable[dict]) -> list[tuple[str, str, str]]:
    """从 evidence.jsonl 记录映射 (type, key, text)。"""
    out: list[tuple[str, str, str]] = []
    for r in records:
        ct = r.get("claim_type")
        if ct == "patent":
            typ = "patent"
        elif ct == "product_status":
            typ = "product"
        elif ct == "comparison":
            typ = "competitor"
        elif ct == "funding":
            st = r.get("source_type")
            if st == "investor":
                typ = "investor"
            elif st == "paper":
                typ = "funding"          # 论文自报资助（致谢/基金号）
            else:
                typ = "funding_opportunity"  # 可申请的公共资金/政策计划
        else:
            continue
        oid = str(r.get("object_id") or "")
        text = " ".join(
            str(r.get(k) or "")
            for k in ("object_id", "statement", "source_url", "notes")
        )
        out.append((typ, normalize(_strip_prefix(oid)), normalize(text)))
    return out


def _key_match(gold_key: str, rkey: str) -> bool:
    if gold_key and rkey and gold_key == rkey:
        return True
    if gold_key and rkey and (len(gold_key) >= 5 and gold_key in rkey):
        return True
    if gold_key and rkey and (len(rkey) >= 5 and rkey in gold_key):
        return True
    return False


def _token_or_substr(lb: str, rtext: str) -> bool:
    """标签命中：整词相等（短缩写/数字可靠命中），或按脚本感知的长串子串。

    避免短 Latin 词误配（如 "hina" 命中 "china"）：纯 Latin 标签仅当长度≥6 才允许子串，
    且整词相等优先；CJK 标签 ≥2 字即允许子串（中文无空格分词）。
    """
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


def gold_found(g: dict, typed_pool: list[tuple[str, str]]) -> bool:
    gk = normalize(str(g.get("key") or ""))
    for rkey, rtext in typed_pool:
        if _key_match(gk, rkey):
            return True
        for label in g.get("labels", []):
            lb = normalize(str(label))
            if _token_or_substr(lb, rtext):
                return True
    return False


def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise SystemExit(f"无法读取文件 {path}：{exc}")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"无法解析 JSON {path}：{exc}")
    if not isinstance(data, dict):
        raise SystemExit(f"{path} 顶层不是 JSON 对象")
    return data


def _load_ledger(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise SystemExit(f"无法读取台账 {path}：{exc}")
    records = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"台账第 {len(records)+1} 行 JSON 解析失败：{exc}")
        records.append(obj)
    return records


def _parse_args(argv: list[str]) -> tuple[Path, Path]:
    args = argv[1:]
    gold: Path | None = None
    ledger: Path | None = None
    i = 0
    while i < len(args):
        if args[i] == "--gold" and i + 1 < len(args):
            gold = Path(args[i + 1]); i += 2
        elif args[i] == "--ledger" and i + 1 < len(args):
            ledger = Path(args[i + 1]); i += 2
        else:
            raise ValueError(f"未知或缺少参数：{args[i]}")
    if gold is None or ledger is None:
        raise ValueError("需要 --gold 与 --ledger")
    return gold, ledger


def main(argv: list[str]) -> int:
    try:
        gold_path, ledger_path = _parse_args(argv)
    except ValueError as exc:
        print("用法：python eval_benchmark.py --gold gold.json --ledger evidence.jsonl",
              file=sys.stderr)
        print(f"{exc}", file=sys.stderr)
        return 2

    gold_data = _load_json(gold_path)
    records = _load_ledger(ledger_path)

    papers = gold_data.get("papers")
    if not isinstance(papers, list) or not papers:
        print("gold 中无 papers", file=sys.stderr)
        return 1

    retrieved = ledger_entities(records)

    # 检索侧去重（同类型 + 规范化 key）：Precision 以「去重实体」为分母
    distinct: dict[tuple[str, str], str] = {}
    for tp, key, text in retrieved:
        if (tp, key) not in distinct:
            distinct[(tp, key)] = text
    distinct_by_type: dict[str, list[tuple[str, str]]] = {t: [] for t in ENTITY_TYPES}
    for (tp, key), text in distinct.items():
        distinct_by_type[tp].append((key, text))

    # gold 按类型汇总（跨论文）
    gold_by_type: dict[str, list[dict]] = {t: [] for t in ENTITY_TYPES}
    for paper in papers:
        for g in paper.get("gold", []):
            if g.get("type") in ENTITY_TYPES:
                gold_by_type[g["type"]].append(g)

    per_type = {t: {"gold": 0, "retrieved": 0, "gold_matched": 0, "retrieved_correct": 0}
                for t in ENTITY_TYPES}
    # must_find=true 的核心必检子集（标注指南：false 为加分项）
    must = {t: {"gold": 0, "matched": 0} for t in ENTITY_TYPES}
    for paper in papers:
        pid = paper.get("id", "?")
        gold_list = [g for g in paper.get("gold", []) if g.get("type") in ENTITY_TYPES]
        print(f"== {pid}（gold 实体 {len(gold_list)} 个）")
        for g in gold_list:
            t = g["type"]
            per_type[t]["gold"] += 1
            hit = gold_found(g, distinct_by_type[t])
            if hit:
                per_type[t]["gold_matched"] += 1
                print(f"   [命中] {t}: {g.get('key')}")
            else:
                print(f"   [漏检] {t}: {g.get('key')}")
            if g.get("must_find") is True:
                must[t]["gold"] += 1
                if hit:
                    must[t]["matched"] += 1

    # 每个去重后的检索实体，是否命中任一 gold（Precision 分母 = 去重实体）
    for t in ENTITY_TYPES:
        per_type[t]["retrieved"] = len(distinct_by_type[t])
        for key, text in distinct_by_type[t]:
            if any(gold_found(g, [(key, text)]) for g in gold_by_type[t]):
                per_type[t]["retrieved_correct"] += 1

    print("\n== 分类型指标 ==")
    rows = []
    for t in ENTITY_TYPES:
        gold_n = per_type[t]["gold"]
        retr_n = per_type[t]["retrieved"]
        gold_matched = per_type[t]["gold_matched"]
        retr_correct = per_type[t]["retrieved_correct"]
        prec = retr_correct / retr_n if retr_n else 0.0
        rec = gold_matched / gold_n if gold_n else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        rows.append((t, prec, rec, f1, gold_n, retr_n, gold_matched, retr_correct))
        print(f"{t:12s} P={prec:.2f}  R={rec:.2f}  F1={f1:.2f}  "
              f"(gold={gold_n}, retrieved={retr_n}, 命中gold={gold_matched}, 正确retrieved={retr_correct})")

    # 微平均：正确 retrieved / 总 retrieved；命中 gold / 总 gold
    micro_correct = sum(r[7] for r in rows)
    micro_matched = sum(r[6] for r in rows)
    micro_gold = sum(r[4] for r in rows)
    micro_retr = sum(r[5] for r in rows)
    micro_p = micro_correct / micro_retr if micro_retr else 0.0
    micro_r = micro_matched / micro_gold if micro_gold else 0.0
    micro_f1 = 2 * micro_p * micro_r / (micro_p + micro_r) if (micro_p + micro_r) else 0.0
    annotated = [r for r in rows if r[4] > 0]
    if annotated:
        macro_p = sum(r[1] for r in annotated) / len(annotated)
        macro_r = sum(r[2] for r in annotated) / len(annotated)
        macro_f1 = sum(r[3] for r in annotated) / len(annotated)
    else:
        macro_p = macro_r = macro_f1 = 0.0
    unannotated = [r[0] for r in rows if r[4] == 0]
    print(f"\n宏平均  P={macro_p:.3f}  R={macro_r:.3f}  F1={macro_f1:.3f}  "
          f"（仅统计已标注类型 gold>0；未标注类型：{', '.join(unannotated) or '无'}）")
    print(f"微平均  P={micro_p:.3f}  R={micro_r:.3f}  F1={micro_f1:.3f}  "
          f"(命中gold={micro_matched}, 正确retrieved={micro_correct}, gold={micro_gold}, retrieved={micro_retr})")
    m_gold = sum(v["gold"] for v in must.values())
    m_match = sum(v["matched"] for v in must.values())
    if m_gold:
        print(f"核心必检（must_find=true）  Recall={m_match / m_gold:.3f}  "
              f"(命中 {m_match}/{m_gold}；其余 gold 视为加分项)")
    else:
        print("核心必检（must_find=true）：本 gold 未标注 must_find=true，跳过")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
