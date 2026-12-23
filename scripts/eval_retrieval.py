"""eval_retrieval.py — 计算科研成果转化扫描的 Recall（初步评测骨架）。

**已取代**：本脚本仅支持「扁平名称名单」的 Recall，无实体类型、无 Precision、
无检索侧去重。正式评测改用 `scripts/eval_benchmark.py`（实体级 P/R/F1）。
本脚本仅保留用于历史 pilot 数据（benchmark/seed-papers.json、retrieved.json）的复现。

用法:
    python eval_retrieval.py --seed seed.json --retrieved retrieved.json

只依赖标准库。按规范化名称匹配：小写、去标点空白、去常见公司后缀；
匹配采用规范化相等或子串包含（pilot 用，正式基准应改用带消歧的实体对齐）。

seed.json:
    {"papers": [{"id": "...", "expected": ["名称A", "名称B"]}, ...]}

retrieved.json:
    {"runs": [{"paper_id": "...", "retrieved": ["名称1", "名称2"]}, ...]}

Recall = 检索结果中命中的 expected 项数 / expected 总数。宏平均为各论文 Recall 的算术平均。

退出码: 0 正常；1 数据/解析错误；2 用法错误。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_SUFFIXES = frozenset(
    {
        "incorporated", "inc", "ltd", "limited", "llc", "corp", "corporation",
        "co", "company", "plc",
        "gmbh", "ag", "sa", "nv", "bv", "kk",
        "股份有限公司", "有限公司", "有限责任公司", "集团",
    }
)
_NON_ALNUM_RE = re.compile(r"[^0-9a-z\u4e00-\u9fff]+")
# 中文公司后缀按从长到短排列，逐个从尾部剥离，避免「股份有限公司」被误剥成「股份」。
_CN_SUFFIXES_ORDERED = ("股份有限公司", "有限责任公司", "有限公司", "集团")


def _normalize(name: str) -> str:
    text = name.lower().strip()
    # 中文名无空格分词，`split()` 去后缀会失效；先按尾部后缀循环剥离。
    while True:
        for suffix in _CN_SUFFIXES_ORDERED:
            if text.endswith(suffix):
                text = text[: -len(suffix)]
                break
        else:
            break
    text = _NON_ALNUM_RE.sub(" ", text)
    parts = [p for p in text.split() if p not in _SUFFIXES]
    return " ".join(parts)


def _is_match(expected: str, pool: set[str]) -> bool:
    e = _normalize(expected)
    return any(e == r or e in r or r in e for r in pool)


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


def _recall(expected: list[str], retrieved: list[str]) -> float:
    pool = {_normalize(r) for r in retrieved if r}
    hits = sum(1 for e in expected if _is_match(e, pool))
    return hits / len(expected) if expected else 0.0


def _parse_args(argv: list[str]) -> tuple[Path, Path]:
    args = argv[1:]
    seed: Path | None = None
    retrieved: Path | None = None
    i = 0
    while i < len(args):
        if args[i] == "--seed" and i + 1 < len(args):
            seed = Path(args[i + 1])
            i += 2
        elif args[i] == "--retrieved" and i + 1 < len(args):
            retrieved = Path(args[i + 1])
            i += 2
        else:
            raise ValueError(f"未知或缺少参数：{args[i]}")
    if seed is None or retrieved is None:
        raise ValueError("需要 --seed 与 --retrieved")
    return seed, retrieved


def main(argv: list[str]) -> int:
    try:
        seed_path, retr_path = _parse_args(argv)
    except ValueError as exc:
        print(
            "用法：python eval_retrieval.py --seed seed.json --retrieved retrieved.json",
            file=sys.stderr,
        )
        print(f"{exc}", file=sys.stderr)
        return 2

    seed_data = _load_json(seed_path)
    retr_data = _load_json(retr_path)

    papers = seed_data.get("papers", [])
    runs = {r.get("paper_id"): r.get("retrieved", []) for r in retr_data.get("runs", [])}

    if not papers:
        print("seed 中无 papers", file=sys.stderr)
        return 1

    scores: list[float] = []
    for paper in papers:
        pid = paper.get("id")
        expected = paper.get("expected", [])
        retrieved = runs.get(pid, [])
        recall = _recall(expected, retrieved)
        scores.append(recall)
        print(f"{pid}: Recall = {recall:.2f}（expected={len(expected)}, retrieved={len(retrieved)}）")

    macro = sum(scores) / len(scores) if scores else 0.0
    print(f"宏平均 Recall = {macro:.3f}（n={len(scores)} 篇）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
