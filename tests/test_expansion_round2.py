"""Offline unit tests for Round-2 expansion scripts, Protobuf decoder, youth hot-list parser, and templates."""
import csv
import gzip
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from common import DATA, ROOT, focus_roster
from expand_bilibili_videos import GROUPS
from harvest_bilibili_history_danmaku import (
    HIST_COV_FIELDS,
    HIST_DM_FIELDS,
    decode_dm_seg_reply,
    parse_so_bytes,
)
from parse_youth_hot_archives import (
    CANDIDATE_FIELDS,
    COVERAGE_FIELDS,
    extract_item_id,
    extract_markdown_section,
    parse_markdown_items,
)

OCEANENGINE_FIELDS = [
    "person_id",
    "name_zh",
    "group",
    "query_keyword",
    "window_start",
    "window_end",
    "captured_date",
    "douyin_composite_index_avg",
    "douyin_search_index_avg",
    "age_18_23_pct",
    "age_24_30_pct",
    "age_31_40_pct",
    "age_41_50_pct",
    "age_50plus_pct",
    "age_18_23_tgi",
    "age_24_30_tgi",
    "top_related_words",
    "source_url",
    "collector",
    "notes",
]


def _encode_varint(n: int) -> bytes:
    if n < 0:
        n &= 0xFFFFFFFFFFFFFFFF
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _encode_field_varint(field_num: int, val: int) -> bytes:
    return _encode_varint((field_num << 3) | 0) + _encode_varint(val)


def _encode_field_bytes(field_num: int, data: bytes) -> bytes:
    return _encode_varint((field_num << 3) | 2) + _encode_varint(len(data)) + data


def _build_danmaku_elem(
    dmid: int,
    progress_ms: int,
    mode: int,
    fontsize: int,
    color: int,
    mid_hash: str,
    content: str,
    ctime: int,
    weight: int = 8,
    pool: int = 0,
    id_str: str = "",
) -> bytes:
    buf = bytearray()
    buf += _encode_field_varint(1, dmid)
    buf += _encode_field_varint(2, progress_ms)
    buf += _encode_field_varint(3, mode)
    buf += _encode_field_varint(4, fontsize)
    buf += _encode_field_varint(5, color)
    buf += _encode_field_bytes(6, mid_hash.encode("utf-8"))
    buf += _encode_field_bytes(7, content.encode("utf-8"))
    buf += _encode_field_varint(8, ctime)
    buf += _encode_field_varint(9, weight)
    buf += _encode_field_varint(11, pool)
    if id_str:
        buf += _encode_field_bytes(12, id_str.encode("utf-8"))
    return bytes(buf)


class TestExpansionRound2(unittest.TestCase):
    def test_protobuf_decoder_strips_midhash_handles_signed_and_malformed(self):
        elem1 = _build_danmaku_elem(
            dmid=123456789012345,
            progress_ms=2359,
            mode=1,
            fontsize=25,
            color=16777215,
            mid_hash="f9305be5",
            content="科比一路走好 RIP",
            ctime=1580083200,
        )
        # Signed negative progress (-1) must decode cleanly to 0.000, not huge unsigned value
        elem2 = _build_danmaku_elem(
            dmid=0,
            progress_ms=-1,
            mode=5,
            fontsize=25,
            color=16777215,
            mid_hash="deadbeef",
            content="=FORMULA_INJECTION",
            ctime=1706227200,
            id_str="987654321098765",
        )
        # Duplicate dmid should be skipped
        elem3 = _build_danmaku_elem(
            dmid=123456789012345,
            progress_ms=2359,
            mode=1,
            fontsize=25,
            color=16777215,
            mid_hash="abcdef12",
            content="duplicate",
            ctime=1580083200,
        )
        reply = (
            _encode_field_bytes(1, elem1)
            + _encode_field_bytes(1, elem2)
            + _encode_field_bytes(1, elem3)
        )
        rows, state = parse_so_bytes(reply, "kobe", "BV1xx411c7mD", "934994900", "2020-01-27")
        self.assertEqual(state, 0)
        self.assertEqual(len(rows), 2)
        self.assertEqual(list(rows[0].keys()), HIST_DM_FIELDS)
        self.assertNotIn("midHash", rows[0])
        self.assertNotIn("user_crc32", rows[0])
        self.assertEqual(rows[0]["dmid"], "123456789012345")
        self.assertEqual(rows[0]["send_date"], "2020-01-27")
        self.assertEqual(rows[0]["play_sec"], "2.359")
        self.assertEqual(rows[1]["dmid"], "987654321098765")
        self.assertEqual(rows[1]["play_sec"], "0.000")
        self.assertEqual(rows[1]["text"], "'=FORMULA_INJECTION")
        for r in rows:
            for v in r.values():
                self.assertNotIn("f9305be5", v)
                self.assertNotIn("deadbeef", v)
                self.assertFalse(v.startswith(("=", "+", "-", "@")))

        # Closed danmaku state = 1
        closed_rows, closed_state = parse_so_bytes(_encode_field_varint(2, 1), "kobe", "BV1xx411c7mD", "1", "2020-01-27")
        self.assertEqual(closed_rows, [])
        self.assertEqual(closed_state, 1)

        # Whitespace-prefixed JSON error (-101)
        with self.assertRaises(RuntimeError):
            decode_dm_seg_reply(b'  \n{"code":-101,"message":"account not logged in"}')

        # Field number 0 and >10-byte varint rejected
        with self.assertRaises(ValueError):
            decode_dm_seg_reply(b"\x00\x01")
        with self.assertRaises(ValueError):
            decode_dm_seg_reply(b"\x80" * 11 + b"\x01")

    def test_youth_hot_archive_parser_nested_brackets_sections_and_zip_fallback(self):
        md_bili_nested = (
            "# 2026-04-01\n\n"
            "共 2 条\n\n"
            "1. [[青年]张国荣逝世23周年纪念](https://b23.tv/BV1SzUaz1EgB?spm_id_from=333)\n"
            "1. [今天天气不错](https://b23.tv/BV1kcUvzuEuW)\n"
        )
        items, reported = parse_markdown_items(md_bili_nested)
        self.assertEqual(reported, "2")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0][1], "[青年]张国荣逝世23周年纪念")
        self.assertEqual(items[0][2], "https://b23.tv/BV1SzUaz1EgB")
        self.assertEqual(
            extract_item_id("kuaishou", "https://www.kuaishou.com/short-video/3x9abcDEF", "t", "2026-04-01"),
            "ks_3x9abcDEF",
        )

        # Multi-chart lonnyzhang423 file: only `## 抖音热榜` should be parsed, ignoring `## 抖音音乐榜`
        md_dy_multi = (
            "# douyin-hot-hub\n\n"
            "## 抖音热榜\n\n"
            "1. [张国荣20周年纪念](https://www.douyin.com/hot/2822347)\n\n"
            "## 抖音音乐榜\n\n"
            "1. [黄家驹海阔天空](https://www.douyin.com/hot/9999999)\n"
        )
        sec = extract_markdown_section(md_dy_multi, "抖音热榜")
        sec_items, _ = parse_markdown_items(sec)
        self.assertEqual(len(sec_items), 1)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            whh = tmp_path / "website-hot-hub"
            dyh = tmp_path / "douyin-hot-hub"
            (whh / "archives" / "bilibili").mkdir(parents=True)
            (whh / "releases").mkdir(parents=True)
            (dyh / "archives").mkdir(parents=True)

            # Empty directory file must NOT mask populated ZIP entry for 2025-02-21
            (whh / "archives" / "bilibili" / "2025-02-21.md").write_text("# 2025-02-21\n", encoding="utf-8")
            (whh / "archives" / "bilibili" / "2026-04-01.md").write_text(md_bili_nested, encoding="utf-8")
            with zipfile.ZipFile(whh / "releases" / "2025.zip", "w") as zf:
                zf.writestr(
                    "archives/bilibili/2025-02-21.md",
                    "# 2025-02-21\n\n共 1 条\n\n1. [纪念方大同《特别的人》](https://b23.tv/BV1SzUaz1EgB)\n",
                )
            # Pre-2023 file in douyin-hot-hub must be filtered out by default 2023-2026 window
            (dyh / "archives" / "2022-04-01.md").write_text(md_dy_multi, encoding="utf-8")
            (dyh / "archives" / "2023-04-01.md").write_text(md_dy_multi, encoding="utf-8")

            out_cand = tmp_path / "youth_hot_candidates.csv"
            out_cov = tmp_path / "youth_hot_coverage.csv"
            res = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "parse_youth_hot_archives.py"),
                    "--website-hot-hub", str(whh),
                    "--douyin-hot-hub", str(dyh),
                    "--out-candidates", str(out_cand),
                    "--out-coverage", str(out_cov),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("scanned 4 headlines", res.stdout)

            with out_cand.open(encoding="utf-8", newline="") as f:
                cands = list(csv.DictReader(f))
            # 2026-04-01 leslie_cheung (bili), 2025-02-21 khalil_fong (bili from zip), 2023-04-01 leslie_cheung (dy main chart)
            self.assertEqual(len(cands), 3)
            self.assertEqual({(c["platform"], c["date"], c["person_id"]) for c in cands}, {
                ("bilibili", "2026-04-01", "leslie_cheung"),
                ("bilibili", "2025-02-21", "khalil_fong"),
                ("douyin", "2023-04-01", "leslie_cheung"),
            })
            self.assertEqual(list(cands[0].keys()), CANDIDATE_FIELDS)

            with out_cov.open(encoding="utf-8", newline="") as f:
                cov = list(csv.DictReader(f))
            self.assertEqual(len(cov), 3)
            self.assertEqual(list(cov[0].keys()), COVERAGE_FIELDS)

    def test_templates_exact_column_widths_and_submitted_round2_deliverables(self):
        tmpl_dir = ROOT / "docs" / "expansion_tasks" / "templates"
        for p in sorted(tmpl_dir.glob("*.csv")):
            with p.open(encoding="utf-8-sig", newline="") as f:
                raw_rows = list(csv.reader(f))
            self.assertGreaterEqual(len(raw_rows), 2, f"Empty template {p}")
            width = len(raw_rows[0])
            for idx, r in enumerate(raw_rows[1:], start=2):
                self.assertEqual(len(r), width, f"{p}:{idx} has {len(r)} cols, expected {width}")

        for name in ("history_targets_A.csv", "history_targets_B.csv"):
            with (tmpl_dir / name).open(encoding="utf-8-sig", newline="") as f:
                self.assertEqual(csv.DictReader(f).fieldnames, ["person_id", "bvid", "cid", "snapshot_dates", "rationale"])

        with (tmpl_dir / "douyin_oceanengine_profile_template.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(csv.DictReader(f).fieldnames, OCEANENGINE_FIELDS)

        roster = focus_roster()
        for grp in ("A", "B", "C"):
            prof_path = DATA / "clean" / f"douyin_oceanengine_profile_{grp}.csv"
            if prof_path.exists():
                with prof_path.open(encoding="utf-8-sig", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, OCEANENGINE_FIELDS)
                    for row in reader:
                        self.assertIn(row["person_id"], GROUPS[grp])
                        self.assertIn(row["person_id"], roster)
                        self.assertEqual(row["group"], grp)
                        self.assertEqual(row["collector"], grp)
                        date.fromisoformat(row["captured_date"])
                        for v in row.values():
                            self.assertFalse(v.startswith(("=", "+", "-", "@")))

        for grp in ("A", "B"):
            h_gz = DATA / "clean" / f"bilibili_history_danmaku_{grp}.csv.gz"
            h_cov = DATA / "clean" / f"bilibili_history_coverage_{grp}.csv"
            if h_gz.exists():
                self.assertTrue(h_cov.exists())
                with h_cov.open(encoding="utf-8", newline="") as f:
                    cov_rows = list(csv.DictReader(f))
                self.assertEqual(list(cov_rows[0].keys()), HIST_COV_FIELDS)
                cov_total = sum(int(r["fetched_danmaku"]) for r in cov_rows if r["fetched_danmaku"])
                gz_total = 0
                with gzip.open(h_gz, "rt", encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, HIST_DM_FIELDS)
                    self.assertNotIn("midHash", reader.fieldnames)
                    for row in reader:
                        gz_total += 1
                        for v in row.values():
                            self.assertFalse(v.startswith(("=", "+", "-", "@")))
                self.assertEqual(gz_total, cov_total)

        yh_cand = DATA / "clean" / "youth_hot_candidates.csv"
        if yh_cand.exists():
            with yh_cand.open(encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                self.assertEqual(reader.fieldnames, CANDIDATE_FIELDS)
                for row in reader:
                    self.assertIn(row["person_id"], roster)
                    self.assertIn(row["platform"], {"douyin", "bilibili", "kuaishou"})
                    date.fromisoformat(row["date"])
                    for v in row.values():
                        self.assertFalse(v.startswith(("=", "+", "-", "@")))


if __name__ == "__main__":
    unittest.main()
