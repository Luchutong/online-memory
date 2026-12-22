"""Offline unit & data-hygiene tests for A/B/C Bilibili video & danmaku XML expansion."""
import csv
import gzip
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from common import DATA, focus_roster
from expand_bilibili_videos import CLEAN_FIELDS as VIDEO_FIELDS, GROUPS, MATCH_RULES, matches_person
from harvest_bilibili_danmaku import (
    COV_FIELDS,
    DM_FIELDS,
    SUM_FIELDS,
    parse_xml_file,
    redact_xml_user_hash,
)

BVID_RE = re.compile(r"^BV[0-9A-Za-z]{10}$")


class TestBilibiliExpansionSpecs(unittest.TestCase):
    def test_abc_groups_partition_all_30_focus_figures(self):
        roster = focus_roster()
        self.assertEqual(set(GROUPS.keys()), {"A", "B", "C"})
        seen = set()
        for grp, pids in GROUPS.items():
            self.assertEqual(len(pids), 10, f"Group {grp} should have 10 figures")
            self.assertEqual(len(pids), len(set(pids)), f"Duplicate person_id in group {grp}")
            self.assertFalse(seen & set(pids), f"Overlap in group {grp}")
            seen |= set(pids)
        self.assertEqual(seen, set(roster.keys()), "A/B/C groups must cover all 30 focus figures exactly")
        self.assertEqual(set(MATCH_RULES.keys()), set(roster.keys()))

    def test_disambiguation_rules_prevent_known_false_positives(self):
        positives = [
            ("coco_lee", "【4K修复】李玟《想你的365天》现场版"),
            ("ref038", "左耳朵耗子陈皓谈程序员技术架构成长"),
            ("kobe", "科比·布莱恩特曼巴精神致敬合集"),
            ("kobe", "牢大抽象鬼畜二创"),
            ("barbie_hsu", "大S徐熙媛《流星花园》杉菜经典混剪"),
            ("alien_huang", "小鬼黄鸿升《地球上最浪漫的一首歌》纪念"),
            ("ng_man_tat", "达叔陪着周星驰从星仔变成星爷"),
            ("mocha_official", "B站纪念账号：墨茶Official事件回顾"),
            ("li_yong", "李咏最后一次主持《向幸福出发》"),
        ]
        for pid, title in positives:
            self.assertTrue(matches_person(pid, title), f"Expected match: {pid} <- {title}")

        negatives = [
            ("coco_lee", "神话放送全集 李玟雨 Eric 申彗星"),
            ("ref038", "耗子叔与猫大侄"),
            ("ref038", "【科学精神篇】吸引力法则的核心！(耗子叔)"),
            ("kobe", "曼联中场科比·梅努精彩集锦"),
            ("barbie_hsu", "秋名山大S弯漂移教学"),
            ("barbie_hsu", "大size显瘦穿搭分享"),
            ("alien_huang", "小鬼王琳凯新歌舞台直拍"),
            ("ng_man_tat", "达叔传奇装备回收一秒爆神装"),
            ("mocha_official", "春季显白墨茶色发色推荐"),
            ("li_yong", "歌手李咏琪新专辑发布会"),
            ("li_yong", "李咏知+都暻秀 Small girl MV公开"),
            ("li_yong", "【GNZ48】李咏薇生日公演"),
            ("ref038", "《微机保护原理及算法仿真》（陈皓）第八章算法实现"),
            ("stephen_hawking", "【4k/怪奇物语/高燃混剪】霍金斯小镇从来就不缺英雄！"),
        ]
        for pid, title in negatives:
            self.assertFalse(matches_person(pid, title), f"Expected rejection: {pid} <- {title}")

    def test_danmaku_xml_redaction_and_parsing(self):
        sample_xml = (
            '<?xml version="1.0" encoding="UTF-8"?><i>'
            '<chatid>934994900</chatid>'
            '<d p="2.359,5,25,16777215,1671897350,0,f9305be5,1214722034253313536,10">圣诞快乐，坂本龙一先生</d>'
            "<d p = '5.000,1,25,16777215,1671897355,0,deadbeef,1214722034253313537,10'>=FORMULA_TEST</d>"
            '<d p="5.000,1,25,16777215,1671897355,0,deadbeef,1214722034253313537,10">duplicate_dmid</d>'
            '<d p="6.000,1,25,16777215,1671897356,0,cafebabe,@BAD_DMID,10">malformed_dmid_skipped</d>'
            "</i>"
        )
        redacted = redact_xml_user_hash(sample_xml)
        self.assertNotIn("f9305be5", redacted)
        self.assertNotIn("deadbeef", redacted)
        self.assertNotIn("cafebabe", redacted)
        root = ET.fromstring(redacted)
        for d in root.findall("d"):
            self.assertEqual(d.attrib["p"].split(",")[6], "REDACTED")

        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "BV1oK411q7mp_934994900.xml"
            xml_path.write_text(sample_xml, encoding="utf-8")
            rows = parse_xml_file(xml_path, "ryuichi_sakamoto", "BV1oK411q7mp", "934994900")
        self.assertEqual(len(rows), 2)
        self.assertEqual(list(rows[0].keys()), DM_FIELDS)
        self.assertNotIn("user_crc32", rows[0])
        self.assertEqual(rows[0]["send_date"], "2022-12-24")
        self.assertEqual(rows[1]["text"], "'=FORMULA_TEST")
        for r in rows:
            for v in r.values():
                self.assertFalse(v.startswith(("=", "+", "-", "@")))

        from harvest_bilibili_danmaku import is_valid_danmaku_xml
        self.assertTrue(is_valid_danmaku_xml(sample_xml))
        self.assertFalse(is_valid_danmaku_xml("<error>rate limited</error>"))
        self.assertFalse(is_valid_danmaku_xml("<i></i>"))

    def test_submitted_group_outputs_when_present(self):
        """Automatically validates any A/B/C clean Bilibili outputs once committed."""
        roster = focus_roster()
        for grp in ("A", "B", "C"):
            vid_path = DATA / "clean" / f"bilibili_videos_{grp}.csv"
            if vid_path.exists():
                seen_bvid = set()
                with vid_path.open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, VIDEO_FIELDS)
                    for row in reader:
                        pid = row["person_id"]
                        bvid = row["bvid"]
                        self.assertIn(pid, GROUPS[grp], f"{pid} does not belong to group {grp}")
                        self.assertIn(pid, roster)
                        self.assertRegex(bvid, BVID_RE)
                        self.assertNotIn(bvid, seen_bvid)
                        seen_bvid.add(bvid)
                        pub = date.fromisoformat(row["publish_date"])
                        cap = date.fromisoformat(row["captured_date"])
                        self.assertLessEqual(date(2009, 1, 1), pub)
                        self.assertLessEqual(pub, cap)
                        self.assertTrue(matches_person(pid, row["title"]))
                        for v in row.values():
                            self.assertFalse(v.startswith(("=", "+", "-", "@")))

            cov_path = DATA / "clean" / f"bilibili_danmaku_coverage_{grp}.csv"
            sum_path = DATA / "clean" / f"bilibili_danmaku_summary_{grp}.csv"
            gz_path = DATA / "clean" / f"bilibili_danmaku_{grp}.csv.gz"
            if gz_path.exists():
                self.assertTrue(cov_path.exists() and sum_path.exists())
                cov_total = 0
                with cov_path.open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, COV_FIELDS)
                    for r in reader:
                        if r["fetched_xml_danmaku"]:
                            cov_total += int(r["fetched_xml_danmaku"])
                sum_total = 0
                with sum_path.open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, SUM_FIELDS)
                    for r in reader:
                        sum_total += int(r["total_fetched_danmaku"])
                self.assertEqual(cov_total, sum_total)
                gz_rows = 0
                with gzip.open(gz_path, "rt", encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, DM_FIELDS)
                    self.assertNotIn("user_crc32", reader.fieldnames)
                    for r in reader:
                        gz_rows += 1
                        self.assertRegex(r["bvid"], BVID_RE)
                        for v in r.values():
                            self.assertFalse(v.startswith(("=", "+", "-", "@")))
                self.assertEqual(gz_rows, cov_total)

        sample_dir = DATA / "pilot" / "bilibili_danmaku_xml_sample"
        if sample_dir.exists():
            for p in sample_dir.glob("*.xml"):
                root = ET.fromstring(p.read_text(encoding="utf-8"))
                self.assertEqual(root.tag, "i")
                for d in root.findall("d"):
                    self.assertEqual(d.attrib["p"].split(",")[6], "REDACTED", f"Unredacted hash in {p}")


if __name__ == "__main__":
    unittest.main()
