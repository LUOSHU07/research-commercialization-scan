#!/usr/bin/env python3
"""NMPA 医疗器械唯一标识（UDI）数据库 → 本地 SQLite 索引。

官方公开、免密钥下载页：https://udi.nmpa.gov.cn/download.html
  - 全量：UDID_FULL_RELEASE_*.zip（约 331MB / 661 万产品标识）
  - 增量：UDID_{DAY,WEEK,MONTH}_UPDATE_*.zip
RSS 源：https://udi.nmpa.gov.cn/rss/download.html?files={full,daily,weekly,monthly}

用法：
  python udi_index.py build --out udi.sqlite --packs monthly
      下载指定类别官方包，解析 XML，追加进 SQLite（按 UDI-DI + 发布日期去重）。
  python udi_index.py query --index udi.sqlite --term 敷料 [--limit 20]
      产品名称/商品名/描述/注册人 子串匹配，按发布日期倒序输出中国在售器械。

字段（XML 标签 → 含义）：
  cpmctymc 产品名称/通用名称；spmc 商品名称；ggxh 规格型号；cpms 产品描述；
  flbm 器械目录分类代码；zczbhhzbapzbh 注册/备案证号；ylqxzcrbarmc 注册/备案人名称；
  zxxsdycpbs 最小销售单元产品标识（GTIN/UDI-DI）；cpbsfbrq 标识发布日期。
"""
from __future__ import annotations

import argparse
import io
import re
import sqlite3
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

_RSS = "https://udi.nmpa.gov.cn/rss/download.html?files={pack}"
_HDR = {"User-Agent": "Mozilla/5.0 (rcs-udi-index/1.0)"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    udi TEXT NOT NULL,
    name TEXT, trade TEXT, spec TEXT, descr TEXT,
    category TEXT, cert TEXT, registrant TEXT, pubdate TEXT,
    PRIMARY KEY (udi, pubdate)
);
CREATE INDEX IF NOT EXISTS idx_name ON devices(name);
CREATE INDEX IF NOT EXISTS idx_registrant ON devices(registrant);
"""

_FIELDS = {
    "zxxsdycpbs": "udi", "cpmctymc": "name", "spmc": "trade",
    "ggxh": "spec", "cpms": "descr", "flbm": "category",
    "zczbhhzbapzbh": "cert", "ylqxzcrbarmc": "registrant", "cpbsfbrq": "pubdate",
}
_COLS = ["udi", "name", "trade", "spec", "descr", "category", "cert", "registrant", "pubdate"]


def _get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers=_HDR)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _download_urls(pack: str) -> list[str]:
    t = _get(_RSS.format(pack=pack)).decode("utf-8", errors="replace")
    urls = re.findall(r"https?://[^\"<>\s]+?attachment/download\.html\?path=[A-F0-9]+", t)
    seen, out = [], []
    for u in urls:
        if u not in seen:
            seen.append(u)
            out.append(u)
    return out


def _sanitize(data: bytes) -> bytes:
    """官方 XML 偶发非法 token（裸 &、控制字符），清洗后再解析。"""
    data = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", data)
    data = re.sub(rb"&(?!(?:amp|lt|gt|quot|apos);|#\d+;|#x[0-9a-fA-F]+;)", b"&amp;", data)
    return data


def _parse_devices(xml_bytes: bytes):
    """流式解析 <device> 元素，产出 dict 生成器。"""
    it = ET.iterparse(io.BytesIO(_sanitize(xml_bytes)), events=("end",))
    for _ev, elem in it:
        if elem.tag != "device":
            continue
        rec = {v: (elem.findtext(k) or "").strip() for k, v in _FIELDS.items()}
        elem.clear()
        if rec["udi"]:
            yield rec


def _iter_xml(zf: zipfile.ZipFile):
    """递归展开（官方月/周包 = 内层日包.zip + XML）。"""
    for name in zf.namelist():
        low = name.lower()
        if low.endswith(".xml"):
            yield zf.read(name)
        elif low.endswith(".zip"):
            inner = zipfile.ZipFile(io.BytesIO(zf.read(name)))
            yield from _iter_xml(inner)


def build(out: Path, packs: list[str], timeout: int) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(out)
    con.executescript(_SCHEMA)
    total = 0
    for pack in packs:
        urls = _download_urls(pack)
        if not urls:
            print(f"[warn] {pack}：无下载链接", file=sys.stderr)
            continue
        # 只取最新一个文件（全量/月/周/日的第一条即最新）
        url = urls[0]
        print(f"[{pack}] 下载 {url[:100]}...")
        raw = _get(url, timeout)
        print(f"[{pack}] {len(raw)/1e6:.2f} MB，解析 XML...")
        z = zipfile.ZipFile(io.BytesIO(raw))
        n = 0
        batch: list[tuple] = []

        def flush() -> None:
            nonlocal n
            if batch:
                con.executemany(
                    "INSERT OR IGNORE INTO devices VALUES (?,?,?,?,?,?,?,?,?)", batch)
                n += len(batch)
                batch.clear()

        for xml_bytes in _iter_xml(z):
            for rec in _parse_devices(xml_bytes):
                batch.append(tuple(rec[c] for c in _COLS))
                if len(batch) >= 10000:
                    flush()
        flush()
        con.commit()
        total += n
        print(f"[{pack}] 新增 {n} 条（累计 {total}）")
    con.close()
    print(f"索引已写：{out}（共 {total} 条）")
    return 0


def query(index: Path, term: str, limit: int) -> int:
    if not term.strip():
        raise SystemExit("查询词为空")
    if not index.exists():
        raise SystemExit(f"索引不存在：{index}，先运行 build")
    con = sqlite3.connect(index)
    con.row_factory = sqlite3.Row
    like = f"%{term}%"
    rows = con.execute(
        "SELECT * FROM devices WHERE name LIKE ? OR trade LIKE ? OR descr LIKE ? "
        "OR registrant LIKE ? OR cert LIKE ? "
        "ORDER BY pubdate DESC, udi LIMIT ?",
        (like, like, like, like, like, limit)).fetchall()
    con.close()
    for r in rows:
        print(f"- {r['name']} | {r['trade']} | {r['spec']} | {r['registrant']} | 证号 {r['cert']} | {r['pubdate']}")
    print(f"（{len(rows)} 条，命中上限 {limit}）")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="NMPA UDI 数据库本地索引")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="下载官方包并建索引")
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--packs", nargs="+", choices=["full", "monthly", "weekly", "daily"],
                   default=["monthly"], help="full=全量 331MB；monthly/weekly/daily=增量")
    b.add_argument("--timeout", type=int, default=600)
    q = sub.add_parser("query", help="按关键词查中国在售器械")
    q.add_argument("--index", type=Path, required=True)
    q.add_argument("--term", required=True)
    q.add_argument("--limit", type=int, default=20)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        return build(a.out, a.packs, a.timeout)
    return query(a.index, a.term, a.limit)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
