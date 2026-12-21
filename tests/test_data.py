import sys,unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from common import DATA,ROOT,read,people
from check import validate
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
