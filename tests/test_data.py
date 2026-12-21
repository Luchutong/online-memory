import sys,unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from common import DATA,LOG_FIELDS,ROOT,SOCIAL_FIELDS,focus_roster,people,read
from check import check_social_log_coverage,validate,validate_sampling_log,validate_social
from queues import owner

class TestData(unittest.TestCase):
    def test_queues(self):
        def key(r):
            return tuple(r[k] for k in ("person_id","platform","date","item_id"))
        expected=Counter(key(r) for r in read(DATA/"clean/trends.csv"))
        actual=Counter()
        for c in "ABCD":
            for r in read(ROOT/f"submissions/{c}/queue.csv"):
                self.assertEqual((owner(r),r["collector"]),(c,c))
                actual[key(r)]+=1
        self.assertTrue(expected and all(n==1 for n in expected.values()))
        self.assertEqual(actual,expected)

    def test_channels(self):
        totals={}
        for file in (DATA/"clean").glob("wiki_*.csv"):
            for r in read(file):
                if r["person_id"] in ("kobe","zhang_xuefeng"):
                    totals[r["person_id"],r["date"]]=int(r["value"])
        parts=Counter()
        counts=Counter()
        for r in read(DATA/"clean/channels.csv"):
            key=r["person_id"],r["date"]
            parts[key]+=int(r["value"])
            counts[key]+=1
        self.assertEqual(dict(parts),totals)
        self.assertEqual(set(counts.values()),{3})

    def test_invalid(self):
        ids=people()
        row=next(read(ROOT/"submissions/B/queue.csv"))
        validate(row,ids,"B")
        for update in [{"date":"2026-02-30"},{"collector":"A"},{"status":"accepted","label":"unrelated"},{"title":"=1+1"},{"source_url":"file:///example"}]:
            with self.assertRaises(ValueError):
                validate({**row,**update},ids,"B")

    def test_baseline_registry_intact(self):
        ids=people()
        extra={r["person_id"] for r in read(DATA/"meta/extra.csv")}
        non_ref={pid for pid in ids if not pid.startswith("ref")}
        self.assertEqual(non_ref,extra)

    def test_focus_roster_and_templates(self):
        baseline=people()
        roster=focus_roster()
        self.assertEqual(len(roster),30)
        owners=Counter()
        for pid,row in roster.items():
            if pid in baseline:
                self.assertEqual(row["death_date"],baseline[pid]["death_date"])
            self.assertIn(row["date_check"],{"matched","review"})
            self.assertIn(row["primary_owner"],{"A","B","C","D"})
            self.assertEqual(set(row["key_platforms"].split("|")),{"bilibili","weibo","douyin"})
            owners[row["primary_owner"]]+=1
        self.assertEqual(set(owners.keys()),{"A","B","C","D"})
        for c in "ABCD":
            with (ROOT/f"submissions/{c}/social_items.csv").open(encoding="utf-8-sig") as f:
                self.assertEqual(f.readline().strip().split(","),SOCIAL_FIELDS)
            with (ROOT/f"submissions/{c}/sampling_log.csv").open(encoding="utf-8-sig") as f:
                self.assertEqual(f.readline().strip().split(","),LOG_FIELDS)

    def test_social_and_log_validation(self):
        roster=focus_roster()
        good_social={
            "person_id":"billy_herrington","platform":"bilibili","item_type":"guichu",
            "item_id":"BV1xx411c7mD","publish_date":"2024-03-02","captured_date":"2026-12-21",
            "query_keyword":"比利海灵顿","title":"示例鬼畜二创","views":"120000","likes":"8500",
            "comments":"620","shares":"410","danmaku_or_favs":"980","memory_dim":"meme",
            "identity_retention":"low","sentiment":"playful",
            "source_url":"https://www.bilibili.com/video/BV1xx411c7mD",
            "status":"accepted","collector":"B","notes":"排序=最多播放",
        }
        self.assertEqual(validate_social(good_social,roster,"B"),("bilibili","BV1xx411c7mD","2026-12-21"))
        good_weibo={
            **good_social,"person_id":"coco_lee","platform":"weibo","item_type":"post",
            "item_id":"5012345678901234","query_keyword":"AI复活李玟","memory_dim":"ai_afterlife",
            "identity_retention":"high","sentiment":"critical",
            "source_url":"https://m.weibo.cn/detail/5012345678901234","collector":"D",
        }
        self.assertEqual(validate_social(good_weibo,roster,"D"),("weibo","5012345678901234","2026-12-21"))
        good_topic={
            **good_weibo,"item_type":"topic","item_id":"topic_ai_fuhuo_liwen",
            "source_url":"https://s.weibo.com/weibo?q=%23AI%E5%A4%8D%E6%B4%BB%E6%9D%8E%E7%8E%9F%23",
        }
        self.assertEqual(validate_social(good_topic,roster,"D"),("weibo","topic_ai_fuhuo_liwen","2026-12-21"))

        for bad in [
            {"platform":"zhwiki"},
            {"person_id":"leslie_cheung"},  # owned by A, not B
            {"person_id":"ref001"},         # not in focus_roster
            {"item_id":"O4xYz1234"},        # invalid bilibili id
            {"platform":"weibo","item_type":"post","item_id":"O4xYz1234"},  # bid rejected; require numeric mid
            {"item_type":"topic","item_id":"AI复活"},  # topic must be topic_<slug>
            {"publish_date":"2026-12-22","captured_date":"2026-12-21"},
            {"views":"-5"},
            {"memory_dim":"unknown"},
            {"identity_retention":"max"},
            {"source_url":"https://example.com?token=secret"},
            {"title":"=SUM(A1:A2)"},
            {"collector":"A"},
        ]:
            with self.assertRaises(ValueError):
                validate_social({**good_social,**bad},roster,"B")

        good_log={
            "log_id":"B_bilibili_001","person_id":"billy_herrington","platform":"bilibili",
            "query_keyword":"比利海灵顿","sort_mode":"最多播放","time_window":"不限",
            "captured_date":"2026-12-21","screened_count":"50","included_count":"15",
            "collector":"B","notes":"",
        }
        self.assertEqual(validate_sampling_log(good_log,roster,"B"),"B_bilibili_001")
        check_social_log_coverage([good_social],[good_log])
        with self.assertRaises(ValueError):
            check_social_log_coverage([good_social],[])
        for bad in [
            {"platform":"zhihu"},
            {"person_id":"leslie_cheung"},
            {"screened_count":"10","included_count":"11"},
            {"person_id":"nobody"},
            {"collector":"C"},
        ]:
            with self.assertRaises(ValueError):
                validate_sampling_log({**good_log,**bad},roster,"B")
