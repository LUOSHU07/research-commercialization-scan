"""校验科研成果转化扫描的 evidence.jsonl 台账。

用法:
    python validate_ledger.py <evidence.jsonl> [--report <report.md>]

退出码:
    0  台账通过全部校验
    1  数据/文件/解析错误（文件不存在、JSON 解析失败、字段或枚举错误、缺失来源等）
    2  用法错误（缺参、多参、未知参数）

只依赖 Python 标准库。空行与纯空白行跳过；UTF-8 BOM 自动去除；
额外字段忽略（前向兼容）并输出警告；非 UTF-8 或无法解析的行记为错误。

校验项与 assets/evidence-ledger.schema.json 保持一致：
    必填字段、枚举、claim_id 格式、comparison 记录必须有 comparison_level、
    可选字段类型、source_url 非空、claim_id 唯一、--report 时报告引用但台账缺失记为错误。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Iterable, Optional

# 必填字段与枚举，须与 assets/evidence-ledger.schema.json 同步。
REQUIRED_FIELDS = ("claim_id", "claim_type", "statement", "source_url", "source_type")
CLAIM_TYPES = {"product_status", "performance", "comparison", "patent", "funding", "inference"}
SOURCE_TYPES = {"paper", "regulator", "patent", "company", "investor", "news", "aggregator"}
DIRECTNESS = {"direct", "indirect"}
CONFIDENCE = {"high", "moderate", "low"}
VERIFICATION_STATUS = {"verified", "partial", "conflicted", "unverified"}
COMPARISON_LEVELS = {"C0", "C1", "C2", "C3"}
RELATIONSHIPS = {
    "direct_competitor",
    "indirect_substitute",
    "in_development",
    "enabler",
    "adjacent_research",
    "excluded",
}
STATUSES = {
    "concept",
    "prototype",
    "in_development",
    "registered",
    "on_market",
    "discontinued",
    "unknown",
}
# 已知字段集合：额外字段忽略并警告（前向兼容）。
KNOWN_FIELDS = set(REQUIRED_FIELDS) | {
    "object_id",
    "relationship",
    "status",
    "source_date",
    "retrieved_at",
    "locator",
    "directness",
    "independent",
    "confidence",
    "verification_status",
    "comparison_level",
    "notes",
}
CLAIM_REF_RE = re.compile(r"\bclaim-[A-Za-z0-9_-]+\b")
CLAIM_ID_RE = re.compile(r"^claim-[A-Za-z0-9_-]+$")


class LedgerError(Exception):
    """台账或输入文件级错误，映射到退出码 1。"""


def _iter_records(path: Path) -> Iterable[tuple[int, dict]]:
    """逐行读取 JSONL，产出 (行号, 对象)；跳过空白行。"""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LedgerError(f"文件不是有效 UTF-8：{path}") from exc
    except OSError as exc:
        raise LedgerError(f"无法读取文件：{path}（{exc}）") from exc

    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise LedgerError(f"第 {lineno} 行 JSON 解析失败：{exc}")
        if not isinstance(obj, dict):
            raise LedgerError(f"第 {lineno} 行不是 JSON 对象")
        yield lineno, obj


def _check_nonempty(obj: dict, field: str, problems: list[str], lineno: int) -> None:
    value = obj.get(field)
    if value is None or not isinstance(value, str) or not value.strip():
        problems.append(f"第 {lineno} 行：必填字段 {field} 缺失、非字符串或为空")


def _check_enum(obj: dict, field: str, allowed: set[str], problems: list[str], lineno: int) -> None:
    if field not in obj:
        return
    value = obj[field]
    if not isinstance(value, str) or value not in allowed:
        problems.append(f"第 {lineno} 行：字段 {field} 取值 {value!r} 不在 {sorted(allowed)}")


def _check_bool(obj: dict, field: str, problems: list[str], lineno: int) -> None:
    if field not in obj or obj[field] is None:
        return
    if not isinstance(obj[field], bool):
        problems.append(f"第 {lineno} 行：字段 {field} 应为布尔值")


def _check_optional_str(obj: dict, field: str, problems: list[str], lineno: int) -> None:
    if field not in obj:
        return
    if not isinstance(obj[field], str):
        problems.append(f"第 {lineno} 行：字段 {field} 应为字符串")


def _check_str_or_null(obj: dict, field: str, problems: list[str], lineno: int) -> None:
    if field not in obj or obj[field] is None:
        return
    if not isinstance(obj[field], str):
        problems.append(f"第 {lineno} 行：字段 {field} 应为字符串或 null")


def _extract_report_refs(report: Path) -> set[str]:
    try:
        text = report.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise LedgerError(f"无法读取报告文件：{report}（{exc}）") from exc
    return set(CLAIM_REF_RE.findall(text))


def validate_ledger(
    path: Path, report: Optional[Path]
) -> tuple[list[str], list[str], set[str], int]:
    """校验台账，返回 (问题, 警告, claim_id 集合, 记录数)。"""
    problems: list[str] = []
    warnings: list[str] = []
    claim_ids: set[str] = set()
    count = 0

    for lineno, obj in _iter_records(path):
        count += 1

        for field in REQUIRED_FIELDS:
            _check_nonempty(obj, field, problems, lineno)

        _check_enum(obj, "claim_type", CLAIM_TYPES, problems, lineno)
        _check_enum(obj, "source_type", SOURCE_TYPES, problems, lineno)
        _check_enum(obj, "directness", DIRECTNESS, problems, lineno)
        _check_enum(obj, "confidence", CONFIDENCE, problems, lineno)
        _check_enum(obj, "verification_status", VERIFICATION_STATUS, problems, lineno)
        _check_enum(obj, "comparison_level", COMPARISON_LEVELS, problems, lineno)
        _check_enum(obj, "relationship", RELATIONSHIPS, problems, lineno)
        _check_enum(obj, "status", STATUSES, problems, lineno)
        _check_bool(obj, "independent", problems, lineno)
        _check_optional_str(obj, "object_id", problems, lineno)
        for _field in ("source_date", "retrieved_at", "locator", "notes"):
            _check_str_or_null(obj, _field, problems, lineno)

        if obj.get("claim_type") == "comparison" and not obj.get("comparison_level"):
            problems.append(f"第 {lineno} 行：comparison 记录缺少 comparison_level（C0–C3）")

        cid = obj.get("claim_id")
        if isinstance(cid, str) and cid.strip():
            if not CLAIM_ID_RE.match(cid):
                problems.append(
                    f"第 {lineno} 行：claim_id {cid!r} 不符合 ^claim-[A-Za-z0-9_-]+$ 格式"
                )
            if cid in claim_ids:
                problems.append(f"第 {lineno} 行：claim_id {cid!r} 重复")
            claim_ids.add(cid)

        for extra in set(obj) - KNOWN_FIELDS:
            warnings.append(f"第 {lineno} 行：未知字段 {extra!r} 被忽略（前向兼容）")

    if count == 0:
        problems.append("台账为空：无证据记录")

    if report is not None:
        report_refs = _extract_report_refs(report)
        for ref in sorted(report_refs - claim_ids):
            problems.append(f"报告引用了台账中不存在的证据 {ref!r}")
        unused = sorted(claim_ids - report_refs)
        if unused:
            warnings.append(f"台账中未被报告引用的证据：{', '.join(unused)}")

    return problems, warnings, claim_ids, count


def _parse_args(argv: list[str]) -> tuple[Path, Optional[Path]]:
    args = argv[1:]
    if not args:
        raise ValueError("缺少台账文件参数")
    ledger = Path(args[0])
    report: Optional[Path] = None
    rest = args[1:]
    if rest:
        if rest[0] != "--report" or len(rest) != 2:
            raise ValueError(f"未知参数：{' '.join(rest)}")
        report = Path(rest[1])
    return ledger, report


def main(argv: list[str]) -> int:
    try:
        ledger, report = _parse_args(argv)
    except ValueError as exc:
        print(
            "用法：python validate_ledger.py <evidence.jsonl> [--report <report.md>]",
            file=sys.stderr,
        )
        print(f"{exc}", file=sys.stderr)
        return 2

    try:
        problems, warnings, _claim_ids, count = validate_ledger(ledger, report)
    except LedgerError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    for w in warnings:
        print(f"警告：{w}", file=sys.stderr)

    if problems:
        for p in problems:
            print(f"错误：{p}", file=sys.stderr)
        print(f"校验失败：共 {len(problems)} 个问题。", file=sys.stderr)
        return 1

    print(f"校验通过：{count} 条证据记录。")
    if warnings:
        print(f"（含 {len(warnings)} 条警告，见上方 stderr。）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
