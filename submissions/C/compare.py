"""Run from repository root. Compare source-specific windows without imputing missing days."""
from pathlib import Path
from collections import defaultdict
from statistics import median
from calendar import monthrange
import csv

base = Path(__file__).resolve().parent
def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)

def save(name, rows):
    with (base/name).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

q = list(read(base/"queue.csv"))
rows = list(read(base/"records.csv"))
trends = [r for r in rows if r["kind"]=="trend"]
key = lambda r: tuple(v for k,v in r.items() if k not in ("label","status"))
assert len(q)==len(trends)==len(set(map(key,q)))==386 and set(map(key,q))==set(map(key,trends))
cov = {r["date"]:r for r in read("data/meta/coverage.csv") if r["platform"]=="weibo"}
people = [r["person_id"] for r in read("data/meta/focus_roster.csv") if r["primary_owner"]=="C"]
season, wiki = [], []
for year in (2025,2026):
    series=defaultdict(dict)
    for r in read(f"data/clean/wiki_{year}.csv"):
        p,d=r["person_id"],r["date"]
        if p in people and r["status"]=="accepted" and r["metric"]=="views" and d[5:7] in ("05","06","07"):
            assert d not in series[p]
            series[p][d]=int(r["value"])
    for month in (5,6,7):
        prefix=f"{year}-{month:02}"
        expected=monthrange(year,month)[1]
        days=[r for d,r in cov.items() if d.startswith(prefix)]
        valid=[r for r in days if r["parsed"]==r["reported"] and int(r["parsed"])>0]
        denom=sum(int(r["parsed"]) for r in valid)
        hits=[r for r in trends if r["platform"]=="weibo" and r["date"].startswith(prefix)]
        accepted=[r for r in hits if r["status"]=="accepted"]
        assert all(cov[r["date"]] in valid for r in hits)
        season.append(dict(month=prefix,calendar_days=expected,valid_days=len(valid),archive_entries=denom,
            candidates=len(hits),accepted=len(accepted),review=sum(r["status"]=="review" for r in hits),
            hit_days=len({r["date"] for r in accepted}),distinct_titles=len({r["item_id"] for r in accepted}),
            per_10000=round(10000*len(accepted)/denom,3) if denom else ""))
        for p in people:
            values={d:v for d,v in series[p].items() if d.startswith(prefix)}
            full=len(values)==expected
            wiki.append(dict(person_id=p,month_utc=prefix,observed_days=len(values),calendar_days=expected,
                median_daily=median(values.values()) if full else "",total=sum(values.values()) if full else "",
                peak_day=min(d for d,v in values.items() if v==max(values.values())) if full else "",
                peak_views=max(values.values()) if full else ""))
save("season_weibo.csv",season)
save("season_wiki.csv",wiki)
