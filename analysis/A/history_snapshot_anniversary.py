# -*- coding: utf-8 -*-
"""历史弹幕快照（Protobuf，跨年定点）周年/忌日回峰对照。

口径：每个快照是「截止到 snapshot_date 的最近 N 条弹幕」（N=1000/5000），
因此周年窗取 [snapshot_date-1, snapshot_date]（2 天，紧贴快照截止日），
对照窗取 [snapshot_date-28, snapshot_date-2]（27 天）。仅当快照最早发送日
早于对照窗起点时，认为对照窗未被 N 条上限截断，保留该快照计算日均倍数；
否则记 truncated_baseline，不计算倍数（避免低估基线导致高估回峰）。

产出：analysis/A/tables/history_snapshot_anniversary.csv
"""
from __future__ import annotations

import csv
import datetime
import gzip
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COV = ROOT / "data/clean/bilibili_history_coverage_A.csv"
DANMAKU = ROOT / "data/clean/bilibili_history_danmaku_A.csv.gz"
OUT = Path(__file__).resolve().parent / "tables/history_snapshot_anniversary.csv"

ANN_DAYS = 2
BASE_DAYS = 27


def main() -> None:
    cov = list(csv.DictReader(COV.open(encoding="utf-8-sig", newline="")))
    by_snap: dict[tuple[str, str], list[str]] = defaultdict(list)
    with gzip.open(DANMAKU, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by_snap[(r["bvid"], r["snapshot_date"])].append(r["send_date"])

    rows = []
    for c in cov:
        key = (c["bvid"], c["snapshot_date"])
        dates = by_snap.get(key, [])
        if not dates:
            continue
        d0 = datetime.date.fromisoformat(c["snapshot_date"])
        ann_start = d0 - datetime.timedelta(days=ANN_DAYS - 1)
        base_end = d0 - datetime.timedelta(days=ANN_DAYS)
        base_start = base_end - datetime.timedelta(days=BASE_DAYS - 1)
        ann = sum(1 for x in dates if ann_start.isoformat() <= x <= d0.isoformat())
        base = sum(1 for x in dates if base_start.isoformat() <= x <= base_end.isoformat())
        truncated = min(dates) > base_start.isoformat()
        ann_daily = round(ann / ANN_DAYS, 2)
        base_daily = "" if truncated or base == 0 else round(base / BASE_DAYS, 2)
        ratio = "" if (truncated or base == 0) else round(ann_daily / base_daily, 2)
        rows.append({
            "person_id": c["person_id"],
            "bvid": c["bvid"],
            "cid": c["cid"],
            "snapshot_date": c["snapshot_date"],
            "min_send_date": min(dates),
            "max_send_date": max(dates),
            "snapshot_rows": len(dates),
            "anniversary_2d_danmaku": ann,
            "baseline_27d_danmaku": base,
            "anniversary_daily": ann_daily,
            "baseline_daily": base_daily,
            "anniversary_ratio": ratio,
            "status": "truncated_baseline" if truncated else ("zero_baseline" if base == 0 else "ok"),
            "rationale": c["rationale"],
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    ok = [r for r in rows if r["status"] == "ok"]
    print(f"WROTE {OUT}: {len(rows)} snapshots, {len(ok)} valid ratios")
    for r in ok:
        print(f"  {r['person_id']} {r['snapshot_date']} ratio={r['anniversary_ratio']} "
              f"(ann {r['anniversary_daily']}/d vs base {r['baseline_daily']}/d)")


if __name__ == "__main__":
    main()
