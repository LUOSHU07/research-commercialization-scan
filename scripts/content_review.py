#!/usr/bin/env python3
"""content_review.py — 内容质量双盲评分汇总（六维 0–4 分，量表见 references/evaluation.md）。

确定性校验（validate_ledger.py）只保证结构与引用一致，不保证内容正确。
本脚本把「专家双盲评分」变成可执行的记录与汇总：读入评分 JSONL，输出每案例总分/判定、
维度均值、评审间分歧（差值≥2 标出），以及评审间一致率。

用法:
    python content_review.py --reviews reviews.jsonl [--out summary.md]

输入 reviews.jsonl：每行一个评分记录（JSON 对象）
    {"case_id": "smcc", "reviewer": "R1",
     "scores": {"事实保真": 4, "可比性纪律": 3, "边界诚实": 4,
                "覆盖完整性": 3, "内部冲突识别": 4, "价值与路径": 3},
     "flagged": ["claim-205 的 C1 未写条件差异"]}

判定规则（evaluation.md）：每维 0–4 分，总分 24；总分 <18 不合格；任一维 0 分不合格。
案例级通过 = 各评审平均总分 ≥18，且没有任何评审在任何维度给 0 分。
退出码：0 正常；1 数据/解析错误；2 用法错误。仅标准库。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DIMENSIONS = ["事实保真", "可比性纪律", "边界诚实", "覆盖完整性", "内部冲突识别", "价值与路径"]
MAX_TOTAL = 4 * len(DIMENSIONS)  # 24
PASS_TOTAL = 18


def _qwk(a: list[int], b: list[int]) -> float | None:
    """两评审的二次加权 κ（ordinal 0–4）。全部相同=1.0；无法定义返回 None。"""
    n = len(a)
    if n == 0:
        return None
    k = 5
    O = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        O[x][y] += 1
    row = [sum(O[i]) for i in range(k)]
    col = [sum(O[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            w = (i - j) ** 2
            num += w * O[i][j]
            den += w * row[i] * col[j] / n
    if den == 0:
        return 1.0 if num == 0 else None
    return 1 - num / den


def _pairwise_kappa(records: list[dict]) -> dict:
    """跨（案例×维度）计算两两评审的二次加权 κ，返回总体与分维度均值。

    单个案例单维度只有 1 个评分，κ 无意义；故按评审对合并所有共同评分的
    （案例×维度）项目计算。分维度 κ 仅在该维度共同案例数 ≥2 时给出。
    """
    by_rev: dict[str, dict[str, dict]] = {}
    for r in records:
        by_rev.setdefault(r["reviewer"], {})[r["case_id"]] = r["scores"]
    revs = sorted(by_rev)
    overall_vals: list[float] = []
    dim_vals: dict[str, list[float]] = {d: [] for d in DIMENSIONS}
    for i in range(len(revs)):
        for j in range(i + 1, len(revs)):
            A, B = by_rev[revs[i]], by_rev[revs[j]]
            shared = sorted(set(A) & set(B))
            if not shared:
                continue
            a: list[int] = []
            b: list[int] = []
            for cid in shared:
                for d in DIMENSIONS:
                    a.append(A[cid][d])
                    b.append(B[cid][d])
            k = _qwk(a, b)
            if k is not None:
                overall_vals.append(k)
            for d in DIMENSIONS:
                if len(shared) >= 2:
                    kd = _qwk([A[c][d] for c in shared], [B[c][d] for c in shared])
                    if kd is not None:
                        dim_vals[d].append(kd)
    return {
        "overall": round(sum(overall_vals) / len(overall_vals), 3) if overall_vals else None,
        "by_dimension": {d: (round(sum(v) / len(v), 3) if v else None) for d, v in dim_vals.items()},
    }


def _usage(msg: str = "") -> int:
    print(__doc__.splitlines()[0], file=sys.stderr)
    print("用法：python content_review.py --reviews reviews.jsonl [--out summary.md]", file=sys.stderr)
    if msg:
        print(msg, file=sys.stderr)
    return 2


def _parse_args(argv: list[str]) -> tuple[Path, Path | None]:
    reviews = out = None
    i = 1
    while i < len(argv):
        if argv[i] == "--reviews" and i + 1 < len(argv):
            reviews = Path(argv[i + 1]); i += 2
        elif argv[i] == "--out" and i + 1 < len(argv):
            out = Path(argv[i + 1]); i += 2
        else:
            raise ValueError(f"未知或缺少参数：{argv[i]}")
    if reviews is None:
        raise ValueError("需要 --reviews")
    return reviews, out


def _load(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise SystemExit(f"无法读取 {path}：{exc}")
    records = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"第 {lineno} 行 JSON 解析失败：{exc}")
        if not isinstance(rec, dict):
            raise SystemExit(f"第 {lineno} 行不是 JSON 对象")
        cid = rec.get("case_id")
        reviewer = rec.get("reviewer")
        scores = rec.get("scores")
        if not cid or not reviewer:
            raise SystemExit(f"第 {lineno} 行缺少 case_id 或 reviewer")
        if not isinstance(scores, dict):
            raise SystemExit(f"第 {lineno} 行缺少 scores 对象")
        missing = [d for d in DIMENSIONS if d not in scores]
        if missing:
            raise SystemExit(f"第 {lineno} 行缺少维度评分：{missing}")
        for d in DIMENSIONS:
            v = scores[d]
            if not isinstance(v, int) or isinstance(v, bool) or not (0 <= v <= 4):
                raise SystemExit(f"第 {lineno} 行 {d} 分值非法（须为 0–4 整数）：{v!r}")
        records.append({"case_id": str(cid), "reviewer": str(reviewer),
                        "scores": {d: int(scores[d]) for d in DIMENSIONS},
                        "flagged": list(rec.get("flagged") or []),
                        "notes": str(rec.get("notes") or "")})
    if not records:
        raise SystemExit(f"{path} 没有评分记录")
    return records


def _summarize(records: list[dict]) -> dict:
    cases: dict[str, dict] = {}
    for r in records:
        c = cases.setdefault(r["case_id"], {"reviews": []})
        c["reviews"].append(r)

    out_cases: dict[str, dict] = {}
    for cid, c in sorted(cases.items()):
        reviews = c["reviews"]
        totals = {r["reviewer"]: sum(r["scores"].values()) for r in reviews}
        mean_total = sum(totals.values()) / len(totals)
        any_zero = any(v == 0 for r in reviews for v in r["scores"].values())
        passed = mean_total >= PASS_TOTAL and not any_zero

        dim_means = {d: sum(r["scores"][d] for r in reviews) / len(reviews) for d in DIMENSIONS}
        disagreements = []
        for d in DIMENSIONS:
            vals = {r["reviewer"]: r["scores"][d] for r in reviews}
            if len(vals) >= 2 and (max(vals.values()) - min(vals.values())) >= 2:
                disagreements.append({"dimension": d, "scores": vals,
                                      "range": max(vals.values()) - min(vals.values())})
        out_cases[cid] = {
            "n_reviewers": len(reviews),
            "totals": totals,
            "mean_total": round(mean_total, 2),
            "pass": passed,
            "dim_means": {d: round(v, 2) for d, v in dim_means.items()},
            "disagreements": disagreements,
        }

    # 评审间一致率（仅统计有 ≥2 位评审的案例）
    exact = total = 0
    within1 = 0
    for cid, c in out_cases.items():
        if c["n_reviewers"] < 2:
            continue
        reviews = cases[cid]["reviews"]
        for d in DIMENSIONS:
            vals = [r["scores"][d] for r in reviews]
            total += 1
            if len(set(vals)) == 1:
                exact += 1
            if max(vals) - min(vals) <= 1:
                within1 += 1

    all_totals = [c["mean_total"] for c in out_cases.values()]
    kap = _pairwise_kappa(records)
    overall = {
        "n_cases": len(out_cases),
        "n_reviews": len(records),
        "mean_total": round(sum(all_totals) / len(all_totals), 2) if all_totals else None,
        "pass_rate": round(sum(1 for c in out_cases.values() if c["pass"]) / len(out_cases), 3) if out_cases else None,
        "exact_agreement": round(exact / total, 3) if total else None,
        "within1_agreement": round(within1 / total, 3) if total else None,
        "n_paired_cases": sum(1 for c in out_cases.values() if c["n_reviewers"] >= 2),
        "kappa": kap,
    }
    return {"cases": out_cases, "overall": overall}


def _render(summary: dict) -> str:
    o = summary["overall"]
    lines = ["# 内容质量评分汇总", "",
             f"- 案例数：{o['n_cases']}；评分记录：{o['n_reviews']}；双评审案例：{o['n_paired_cases']}",
             f"- 平均总分：{o['mean_total']} / {MAX_TOTAL}；通过率：{o['pass_rate']}",
             f"- 评审间完全一致率：{o['exact_agreement']}；±1 一致率：{o['within1_agreement']}",
             f"- 二次加权 κ：总体={o['kappa']['overall']}"]
    lines += [f"  - {d}：{o['kappa']['by_dimension'][d]}" for d in DIMENSIONS]
    lines += ["", "| 案例 | 评审 | 各评审总分 | 平均总分 | 判定 |", "|---|---|---|---|---|"]
    for cid, c in summary["cases"].items():
        totals = "，".join(f"{k}={v}" for k, v in c["totals"].items())
        lines.append(f"| {cid} | {c['n_reviewers']} | {totals} | {c['mean_total']} | "
                     f"{'通过' if c['pass'] else '不合格'} |")
    lines += ["", "## 维度均值", "",
              "| 案例 | " + " | ".join(DIMENSIONS) + " |",
              "|---|" + "---|" * len(DIMENSIONS)]
    for cid, c in summary["cases"].items():
        lines.append(f"| {cid} | " + " | ".join(str(c["dim_means"][d]) for d in DIMENSIONS) + " |")
    lines += ["", "## 评审间分歧（差值≥2，供第三位专家裁定）", ""]
    any_dis = False
    for cid, c in summary["cases"].items():
        for d in c["disagreements"]:
            any_dis = True
            lines.append(f"- {cid} / {d['dimension']}：{d['scores']}（差 {d['range']}）")
    if not any_dis:
        lines.append("- 无")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    try:
        reviews_path, out_path = _parse_args(argv)
    except ValueError as exc:
        return _usage(str(exc))

    records = _load(reviews_path)
    summary = _summarize(records)
    text = _render(summary)
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"已写出 {out_path}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
