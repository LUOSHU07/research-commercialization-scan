"""test_build_gold.py — build_gold 的离线单元测试（OPS 解析器与人工公开号通道）。

运行:
    python test_build_gold.py

只依赖标准库；不联网（OPS 联网环节需 key，不在本测试覆盖）。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_gold as bg  # noqa: E402


def _doc(country="CN", num="116785228", kind="A", title="Hydrogel dressing", applicant="SOME UNIV"):
    d = {
        "@country": country,
        "bibliographic-data": {
            "publication-reference": {"document-id": [
                {"@document-id-type": "docdb", "country": {"$": country},
                 "doc-number": {"$": num}, "kind": {"$": kind}, "date": {"$": "2023-05-23"}}]},
        },
    }
    if title:
        d["bibliographic-data"]["invention-title"] = [{"@lang": "en", "$": title}]
    if applicant:
        d["bibliographic-data"]["parties"] = {
            "applicants": {"applicant": {"applicant-name": {"name": {"$": applicant}}}}}
    return d


def _search(*docs):
    return {"ops:world-patent-data": {"ops:search-result": {
        "exchange-documents": {"exchange-document": list(docs)}}}}


class OpsParserTest(unittest.TestCase):
    def test_parse_single(self) -> None:
        items = bg._parse_ops_search(_search(_doc()))
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it["type"], "patent")
        self.assertEqual(it["key"], "CN116785228A")
        self.assertIn("Hydrogel dressing", it["labels"])
        self.assertIn("SOME UNIV", it["labels"])

    def test_parse_empty(self) -> None:
        self.assertEqual(bg._parse_ops_search({}), [])
        self.assertEqual(bg._parse_ops_search(None), [])
        self.assertEqual(bg._parse_ops_search(_search()), [])

    def test_dedup_same_publication(self) -> None:
        items = bg._parse_ops_search(_search(_doc(), _doc(title="Hydrogel dressing v2")))
        self.assertEqual(len(items), 1)

    def test_skip_doc_without_labels(self) -> None:
        items = bg._parse_ops_search(_search(_doc(title="", applicant="")))
        self.assertEqual(items, [])

    def test_multi_docs(self) -> None:
        items = bg._parse_ops_search(_search(_doc(num="116785228"), _doc(num="119569940", country="CN")))
        self.assertEqual([i["key"] for i in items], ["CN116785228A", "CN119569940A"])


class ManualPatentTest(unittest.TestCase):
    def test_string_and_dict(self) -> None:
        got = bg._manual_patents([
            "CN116785228A",
            {"number": "CN119569940B", "title": "Hydrogel", "assignee": "Beihang Univ"},
            {"key": "US20240000000A1"},
            {"title": "no number"},
            "",
        ])
        self.assertEqual(len(got), 3)
        self.assertEqual(got[0]["key"], "CN116785228A")
        self.assertEqual(got[0]["labels"], ["CN116785228A"])
        self.assertEqual(got[1]["labels"], ["Hydrogel", "Beihang Univ"])
        self.assertEqual(got[2]["key"], "US20240000000A1")
        self.assertTrue(all(g["type"] == "patent" for g in got))

    def test_empty(self) -> None:
        self.assertEqual(bg._manual_patents([]), [])
        self.assertEqual(bg._manual_patents(None), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
