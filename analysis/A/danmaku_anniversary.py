"""弹幕时间戳周年/长尾对照：旧视频在发布多年后仍收到的年度/忌日弹幕回峰。

利用 data/clean/bilibili_danmaku_A.csv.gz 的 send_date，与百科周年浏览量倍数
（R04）并列对照。口径：
- "旧视频" = 发布日至少早于周年中心 2 年的视频，体现长尾而非新视频热度；
- 周年窗 = 中心日 ±1 天（3 天），对照窗 = 整窗平移 ±28 天（6 天）；
- 弹幕周年倍数 = 周年窗日均弹幕 / 对照窗日均弹幕；
- 实时弹幕池仅含公开可见弹幕（非全量历史），2026 年数据截至采集日，故单列标注。

产出底表 tables/danmaku_anniversary_windows.csv、danmaku_anniversary_summary.csv，
并由 anniversary_analysis 升级 R04 图（百科 + 弹幕双面板）。
"""
from __future__ import annotations

import gzip
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from common import ROOT, TAB_DIR, write_csv

# 周年中心日：忌日周年 + 坂本龙一圣诞节（代表作《Merry Christmas Mr. Lawrence》）
ANNIV: dict[str, tuple[int, int, str]] = {
    "leslie_cheung": (4, 1, "忌日周年"),
    "wong_ka_kui": (6, 30, "忌日周年"),
    "anita_mui": (12, 30, "忌日周年"),
    "teresa_teng": (5, 8, "忌日周年"),
    "ryuichi_sakamoto": (12, 25, "圣诞作品回峰"),
    "khalil_fong": (2, 21, "忌日周年"),
}
YEARS = (2022, 2023, 2024, 2025, 2026)
OLD_VIDEO_DAYS = 730          # 视频发布至少早于周年 2 年
WEEK = (-1, 0, 1)
SHIFT = 28

DM_GZ = ROOT / "data" / "clean" / "bilibili_danmaku_A.csv.gz"
COV_CSV = ROOT / "data" / "clean" / "bilibili_danmaku_coverage_A.csv"


def _load():
    """返回 (视频发布日, person->[ (send_date, bvid) ])。"""
    pub: dict[tuple[str, str], date] = {}
    with COV_CSV.open(encoding="utf-8-sig", newline="") as f:
        for r in __import__("csv").DictReader(f):
            pub[(r["person_id"], r["bvid"])] = date.fromisoformat(r["publish_date"])
    send: dict[str, list[tuple[date, str]]] = defaultdict(list)
    with gzip.open(DM_GZ, "rt", encoding="utf-8", newline="") as f:
        for r in __import__("csv").DictReader(f):
            send[r["person_id"]].append((date.fromisoformat(r["send_date"]), r["bvid"]))
    return pub, send


def build_danmaku_anniversary():
    """产出逐窗与逐人汇总底表，返回供 R04 使用的 DataFrame。"""
    pub, send = _load()
    rows = []
    for pid, (m, d, kind) in ANNIV.items():
        items = send.get(pid, [])
        for year in YEARS:
            try:
                center = date(year, m, d)
            except ValueError:
                continue
            obs_days = {center + timedelta(days=k) for k in WEEK}
            ctrl_days = {center + timedelta(days=s + k)
                         for s in (-SHIFT, SHIFT) for k in WEEK}
            # 只统计旧视频在窗口内的弹幕
            obs = ctrl = 0
            videos_obs: set[str] = set()
            for sd, bvid in items:
                pd_date = pub.get((pid, bvid))
                if pd_date is None or (center - pd_date).days < OLD_VIDEO_DAYS:
                    continue
                if sd in obs_days:
                    obs += 1
                    videos_obs.add(bvid)
                elif sd in ctrl_days:
                    ctrl += 1
            if obs == 0 and ctrl == 0:
                continue
            ratio = (obs / len(obs_days)) / (ctrl / len(ctrl_days)) if ctrl > 0 else ""
            rows.append({
                "person_id": pid,
                "anniversary_type": kind,
                "year": year,
                "center_date": center.isoformat(),
                "obs_danmaku_3d": obs,
                "ctrl_danmaku_6d": ctrl,
                "danmaku_ratio": round(ratio, 4) if ratio != "" else "",
                "old_videos_in_obs": len(videos_obs),
                "note": "实时弹幕池截断；2026 截至采集日" if year == 2026 else "实时弹幕池截断，非全量历史",
            })
    df = pd.DataFrame(rows)
    if df.empty:
        write_csv(TAB_DIR / "danmaku_anniversary_windows.csv", [], [])
        write_csv(TAB_DIR / "danmaku_anniversary_summary.csv", [], [])
        return df

    cols = ["person_id", "anniversary_type", "year", "center_date", "obs_danmaku_3d",
            "ctrl_danmaku_6d", "danmaku_ratio", "old_videos_in_obs", "note"]
    write_csv(TAB_DIR / "danmaku_anniversary_windows.csv", cols, df.to_dict("records"))

    summary = []
    for pid in ANNIV:
        s = df[df["person_id"] == pid]
        if s.empty:
            continue
        valid = s[s["danmaku_ratio"] != ""]
        summary.append({
            "person_id": pid,
            "anniversary_type": ANNIV[pid][2],
            "years_covered": len(s),
            "mean_danmaku_ratio": round(float(valid["danmaku_ratio"].mean()), 3) if len(valid) else "",
            "max_danmaku_ratio": round(float(valid["danmaku_ratio"].max()), 3) if len(valid) else "",
            "years_above_2x": int((valid["danmaku_ratio"] >= 2).sum()),
            "total_obs_danmaku": int(s["obs_danmaku_3d"].sum()),
        })
    write_csv(TAB_DIR / "danmaku_anniversary_summary.csv",
              ["person_id", "anniversary_type", "years_covered", "mean_danmaku_ratio",
               "max_danmaku_ratio", "years_above_2x", "total_obs_danmaku"], summary)
    return df


if __name__ == "__main__":
    out = build_danmaku_anniversary()
    print(out.to_string(index=False))
