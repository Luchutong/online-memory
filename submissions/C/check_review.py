"""Validate the C browser review against current tables without network access."""
import csv
from datetime import datetime
import re
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent


def read(name):
    with (BASE / (name + ".csv")).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def check():
    source, audit = read("social_items"), read("source_review")
    assert len(source) == len(audit) == 551
    assert len({r["原页"] for r in audit}) == 551
    for n, (s, a) in enumerate(zip(source, audit), 1):
        assert str(n) == a["序号"], n
        for key, field in zip(
            "item_id platform source_url publish_date title item_type memory_dim identity_retention sentiment".split(),
            "作品编号 平台 原页 主表日期 主表题名或摘要 类型 记忆维度 身份保留 情感".split()
        ):
            assert s[key] == a[field], (n, key)
        d = a["页面日期"]
        assert len(d) == 10 and d == a["主表日期"], n
    pending = [r for r in audit if "待核" in r["复核标记"]]
    assert pending == read("review_pending") and len(pending) == 11
    actions = read("review_actions")
    assert len(actions) == len({a["序号"] for a in actions}) == 156
    assert sum(a["修订前"] != a["修订后"] for a in actions) == 17
    assert sum(bool(a["桌面时间"]) for a in actions) == 95
    cards = {(r["log_id"], r["rank"]): r for r in read("card_evidence")}
    for a in actions:
        n = int(a["序号"])
        r = source[n-1]
        assert r["item_id"] == a["作品编号"] and a["原页"] == r["source_url"], n
        assert a["修订后"] == " / ".join(r[k] for k in ("item_type","memory_dim","identity_retention","sentiment"))
        assert a["依据"] and a["依据"] == audit[n-1]["依据或疑点"]
        if a["桌面时间"]:
            c = cards[re.match(r"(C_\w+_\d+) 第(\d+)位", r["notes"]).groups()]
            ts = datetime.strptime(a["桌面时间"], "%Y-%m-%d %H:%M")
            assert c["public_code"] == a["公开短码"] and r["platform"] == "weibo"
            assert ts.strftime("%H:%M") == c["date_display"][-5:]
            assert ts.date().isoformat() == r["publish_date"]
    pairs, original = read("pair_review"), read("similar_titles")
    assert len(pairs) == len(original) == 9
    for i, (r, s) in enumerate(zip(pairs, original), 1):
        assert r["组号"] == str(i) and r["相似度"] == s["similarity"]
        for side, letter in zip("甲乙", "ab"):
            a = audit[int(r["序号" + side]) - 1]
            assert a["原页"] == r["链接" + side] == s["url_" + letter]
            assert a["页面日期"] == r["原页日期" + side]
            assert str(i) in a["相似对"].split(",")
    excluded = read("date_review")
    counts = Counter(r["作品编号"] for r in excluded)
    assert len(excluded) == len({(r["批次"],r["排名"]) for r in excluded}) == 47
    added = {r["作品编号"] for r in excluded if r["处理"] == "补入候选"}
    assert len(counts) == 43 and len(added) == 34
    assert set(counts).intersection(a["作品编号"] for a in audit) == added
    assert added == {a["作品编号"] for a in audit[517:]}
    assert Counter(r["处理"] for r in excluded) == {"补入候选":34, "重复出现":4, "内容未纳入":8, "超出截止日":1}
    batches = Counter(r["批次"] for r in excluded if r["处理"] == "超出截止日")
    for r in read("douyin_screening"):
        assert batches[r["log_id"]] == int(r["date_conflict_or_after_cutoff"])
    seen = set()
    for r in excluded:
        assert (r["作品编号"] in seen) == (r["处理"] == "重复出现")
        seen.add(r["作品编号"])
        assert counts[r["作品编号"]] == int(r["同编号出现次数"])
        assert (r["原页与卡片日期"] > "2026-12-11") == (r["处理"] == "超出截止日")
    print("OK", len(audit), "rows,", len(pending), "pending,", len(pairs), "pairs,", len(counts), "rescreened IDs")


if __name__ == "__main__":
    check()
