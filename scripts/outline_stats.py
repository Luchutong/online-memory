"""复算科技报告提纲中的描述统计。先运行 python3 scripts/check.py --merge。"""
import csv
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def main():
    roster = {r["person_id"]: r for r in rows("data/meta/focus_roster.csv")}
    social = list(rows("scratch/social_accepted.csv"))
    works = [r for r in social if r["item_type"] != "topic"]
    print("三平台总行数、单条作品、话题", len(social), len(works), len(social) - len(works))
    print("平台及是否话题", Counter((r["platform"], r["item_type"] == "topic") for r in social))
    groups = defaultdict(set)
    for r in works:
        groups[r["platform"]].add(r["person_id"])
    print("三平台均有单条作品的人物", sorted(set.intersection(*groups.values())))
    dated = [r for r in works if roster[r["person_id"]]["date_check"] == "matched"]
    after = [r for r in dated if r["publish_date"] > roster[r["person_id"]]["death_date"]]
    print("日期已核、严格逝后、逝后人物数", len(dated), len(after), len({r["person_id"] for r in after}))
    print("张雪峰逝后", Counter(r["memory_dim"] for r in after if r["person_id"] == "zhang_xuefeng"))
    print("科比玩梗与否、标题出现姓名与否", Counter(
        (r["memory_dim"] == "meme", bool(re.search("科比|布莱恩特|Kobe", r["title"], re.I)))
        for r in after if r["person_id"] == "kobe"))
    digital = [r for r in works if r["memory_dim"] == "ai_afterlife"]
    print("AI 相关原标签及其中墨茶条数", len(digital), sum(r["person_id"] == "mocha_official" for r in digital))

    views = defaultdict(dict)
    headlines = defaultdict(Counter)
    totals = Counter()
    for r in rows("scratch/accepted.csv"):
        pid, day = r["person_id"], date.fromisoformat(r["date"])
        if r["metric"] == "views":
            views[pid][day] = int(r["value"])
        elif r["kind"] == "trend" and r["platform"] == "weibo":
            headlines[pid][day] += 1
        totals[r["metric"] or r["kind"]] += 1
    print("各层行数与核心日表交集人数", totals, len(set(roster) & views.keys()))
    for pid in ("kobe", "zhang_xuefeng"):
        death = date.fromisoformat(roster[pid]["death_date"])
        # 只用两个案例共同完整的区间；缺日直接报错。
        series = [views[pid][death + timedelta(days=i)] for i in range(-56, 271)]
        base = median(series[:49])
        moving = [median(series[i + 50:i + 57]) for i in range(271)]
        first = next((i for i in range(7, 258) if max(moving[i:i + 14]) < 2 * base), None)
        print(pid, "基线、末周、倍数、首次持续回落日", base, moving[-1], round(moving[-1] / base, 2), first)

    archive = {date.fromisoformat(r["date"]): int(r["parsed"]) for r in rows("data/meta/coverage.csv")
               if r["platform"] == "weibo" and r["parsed"] == r["reported"] and int(r["parsed"]) > 0}
    for year in (2025, 2026):
        days = [date(year, 6, d) for d in range(1, 31)]
        print(year, "张雪峰六月微博标题日数、归档行数、百科中位数",
              sum(headlines["zhang_xuefeng"][d] for d in days), sum(archive[d] for d in days),
              median(views["zhang_xuefeng"][d] for d in days))

    for pid in ("leslie_cheung", "wong_ka_kui", "anita_mui", "teresa_teng", "jin_yong"):
        death = date.fromisoformat(roster[pid]["death_date"])
        for year in range(2022, 2026):
            center = death.replace(year=year)
            window = [center + timedelta(days=i) for i in (-1, 0, 1)]
            control = [d + timedelta(days=k) for d in window for k in (-28, 28)]
            if not all(d in archive for d in window + control):
                raise ValueError(f"微博归档不完整 {pid} {year}")
            ratio = mean(views[pid][d] for d in window) / mean(views[pid][d] for d in control)
            print(pid, year, "周年浏览倍数、微博窗口与对照标题日数", round(ratio, 2),
                  sum(headlines[pid][d] for d in window), sum(headlines[pid][d] for d in control))


if __name__ == "__main__":
    main()
