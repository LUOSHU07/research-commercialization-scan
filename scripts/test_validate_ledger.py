"""test_validate_ledger.py — validate_ledger 的回归测试。

运行:
    python test_validate_ledger.py

只依赖标准库；直接 import 被测模块并调用 main(argv)，不通过子进程。
覆盖合法台账与边界：缺必填字段、无效枚举、缺失来源、comparison 缺等级、
重复 claim_id、空文件、坏 JSON、报告悬空引用、用法错误、文件不存在。
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_ledger as v  # noqa: E402


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


class ValidateLedgerTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _ledger(self, name: str, text: str) -> Path:
        return _write(self.dir / name, text)

    def test_valid_passes(self) -> None:
        ledger = self._ledger(
            "valid.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://example.org/p","source_type":"paper"}\n',
        )
        report = _write(self.dir / "report.md", "见 claim-001。\n")
        self.assertEqual(v.main(["validate_ledger.py", str(ledger), "--report", str(report)]), 0)

    def test_missing_required(self) -> None:
        ledger = self._ledger(
            "m.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_type":"paper"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_invalid_enum(self) -> None:
        ledger = self._ledger(
            "e.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://example.org/p","source_type":"paper","confidence":"foo"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_relationship_valid(self) -> None:
        ledger = self._ledger(
            "rel.jsonl",
            '{"claim_id":"claim-001","claim_type":"product_status","statement":"x",'
            '"source_url":"https://a.example","source_type":"company",'
            '"relationship":"direct_competitor"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 0)

    def test_relationship_invalid_enum(self) -> None:
        ledger = self._ledger(
            "relbad.jsonl",
            '{"claim_id":"claim-001","claim_type":"product_status","statement":"x",'
            '"source_url":"https://a.example","source_type":"company",'
            '"relationship":"competitor"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_status_valid(self) -> None:
        ledger = self._ledger(
            "st.jsonl",
            '{"claim_id":"claim-001","claim_type":"product_status","statement":"x",'
            '"source_url":"https://a.example","source_type":"company",'
            '"status":"on_market"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 0)

    def test_status_invalid_enum(self) -> None:
        ledger = self._ledger(
            "stbad.jsonl",
            '{"claim_id":"claim-001","claim_type":"product_status","statement":"x",'
            '"source_url":"https://a.example","source_type":"company",'
            '"status":"sold"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_null_enum_rejected(self) -> None:
        ledger = self._ledger(
            "nullenum.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://a.example","source_type":"paper","confidence":null}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_missing_source(self) -> None:
        ledger = self._ledger(
            "s.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"","source_type":"paper"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_comparison_missing_level(self) -> None:
        ledger = self._ledger(
            "c.jsonl",
            '{"claim_id":"claim-001","claim_type":"comparison","statement":"x 优于 y",'
            '"source_url":"https://example.org/p","source_type":"paper"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_duplicate_claim_id(self) -> None:
        ledger = self._ledger(
            "d.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://a.example","source_type":"paper"}\n'
            '{"claim_id":"claim-001","claim_type":"patent","statement":"y",'
            '"source_url":"https://b.example","source_type":"patent"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_empty_ledger(self) -> None:
        ledger = self._ledger("empty.jsonl", "")
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_invalid_json(self) -> None:
        ledger = self._ledger("bad.jsonl", "not json {\n")
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_dangling_report_reference(self) -> None:
        ledger = self._ledger(
            "ok.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://example.org/p","source_type":"paper"}\n',
        )
        report = _write(self.dir / "report.md", "见 claim-999。\n")
        self.assertEqual(v.main(["validate_ledger.py", str(ledger), "--report", str(report)]), 1)

    def test_usage_errors(self) -> None:
        self.assertEqual(v.main(["validate_ledger.py"]), 2)
        self.assertEqual(v.main(["validate_ledger.py", "a.jsonl", "extra"]), 2)
        self.assertEqual(v.main(["validate_ledger.py", "a.jsonl", "--report"]), 2)

    def test_file_not_found(self) -> None:
        self.assertEqual(v.main(["validate_ledger.py", str(self.dir / "nope.jsonl")]), 1)

    def test_blank_lines_skipped(self) -> None:
        ledger = self._ledger(
            "blanks.jsonl",
            "\n  \n"
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://a.example","source_type":"paper"}\n'
            "\n",
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 0)

    def test_extra_field_warns_but_passes(self) -> None:
        ledger = self._ledger(
            "extra.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://a.example","source_type":"paper","custom_field":1}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 0)

    def test_non_string_required_field(self) -> None:
        ledger = self._ledger(
            "num.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":123,"source_type":"paper"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_utf8_bom_accepted(self) -> None:
        path = self.dir / "bom.jsonl"
        path.write_bytes(
            b"\xef\xbb\xbf"
            + '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
              '"source_url":"https://a.example","source_type":"paper"}\n'.encode("utf-8")
        )
        self.assertEqual(v.main(["validate_ledger.py", str(path)]), 0)

    def test_non_utf8_rejected(self) -> None:
        path = self.dir / "badenc.jsonl"
        path.write_bytes(b"\xff\xfe\x00\x01")
        self.assertEqual(v.main(["validate_ledger.py", str(path)]), 1)

    def test_invalid_claim_id_format(self) -> None:
        ledger = self._ledger(
            "badid.jsonl",
            '{"claim_id":"foo","claim_type":"performance","statement":"x",'
            '"source_url":"https://a.example","source_type":"paper"}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)

    def test_optional_field_type(self) -> None:
        ledger = self._ledger(
            "badtype.jsonl",
            '{"claim_id":"claim-001","claim_type":"performance","statement":"x",'
            '"source_url":"https://a.example","source_type":"paper","source_date":123}\n',
        )
        self.assertEqual(v.main(["validate_ledger.py", str(ledger)]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
