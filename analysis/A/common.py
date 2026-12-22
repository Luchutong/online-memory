"""A 部分公共数据加载与口径定义。

运行前先在仓库根目录执行 python3 scripts/check.py --merge 生成 scratch/accepted.csv。
所有分析只读取 metric=views 的已通过日记录，不叠加分端和试采数据。
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
A_DIR = Path(__file__).resolve().parent
FIG_DIR = A_DIR / "figures"
TAB_DIR = A_DIR / "tables"

BASE_START = -56          # 生前基线窗口起点
BASE_END = -8             # 生前基线窗口终点（含），共 49 天
FOLLOW_END = 270          # 共同随访终点
DECAY_START = 7           # 回落日最早可判定起点
DECAY_LAST_START = 257    # 最后可判定起始日（257..270 共 14 天）
DECAY_RUN = 14            # 连续低于阈值的天数
MOVING_WINDOW = 7         # 七日移动中位数
ANNIVERSARY_WINDOW = (-1, 0, 1)
ANNIVERSARY_SHIFT = 28    # 整窗平移 ±28 天
ANNIVERSARY_PEOPLE = ("leslie_cheung", "wong_ka_kui", "anita_mui", "teresa_teng", "jin_yong")
ANNIVERSARY_YEARS = (2022, 2023, 2024, 2025)
SEED = 42

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

# 优先使用系统中文字体，避免负号与汉字缺字
for _name in ("Microsoft YaHei", "Noto Sans SC", "SimHei"):
    if any(f.name == _name for f in fm.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [_name, "DejaVu Sans"]
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 130
plt.rcParams["savefig.dpi"] = 160
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.25
plt.rcParams["grid.linewidth"] = 0.7
plt.rcParams["font.size"] = 10

PALETTE = ["#2b6cb0", "#c53030", "#2f855a", "#b7791f", "#6b46c1", "#319795", "#975a16"]


def read_csv(path: Path | str):
    with (ROOT / path if not Path(path).is_absolute() else Path(path)).open(
        encoding="utf-8-sig", newline=""
    ) as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def load_inputs():
    """返回 (people, roster, views, headlines, events, archive_valid)。"""
    people = {r["person_id"]: r for r in read_csv("data/meta/people.csv")}
    roster = {r["person_id"]: r for r in read_csv("data/meta/focus_roster.csv")}
    views: dict[str, dict[date, int]] = defaultdict(dict)
    headlines: dict[str, dict[date, int]] = defaultdict(lambda: defaultdict(int))
    events: list[dict] = []
    for r in read_csv("scratch/accepted.csv"):
        if r["metric"] == "views":
            views[r["person_id"]][date.fromisoformat(r["date"])] = int(r["value"])
        elif r["kind"] == "trend" and r["platform"] == "weibo":
            headlines[r["person_id"]][date.fromisoformat(r["date"])] += 1
        elif r["kind"] == "event":
            events.append(r)
    cov = read_csv("data/meta/coverage.csv")
    archive_valid = {
        date.fromisoformat(r["date"]): int(r["parsed"])
        for r in cov
        if r["platform"] == "weibo" and r["parsed"] == r["reported"] and int(r["parsed"]) > 0
    }
    return people, roster, views, headlines, events, archive_valid


def death_date(people: dict, pid: str) -> date:
    return date.fromisoformat(people[pid]["death_date"])


def window_days(d0: date, start: int, end: int) -> list[date]:
    return [d0 + timedelta(days=i) for i in range(start, end + 1)]


def baseline_median(v: dict[date, int], d0: date) -> float | None:
    days = window_days(d0, BASE_START, BASE_END)
    if not all(d in v for d in days):
        return None
    return float(median(v[d] for d in days))


def moving_medians(v: dict[date, int], d0: date, end: int = FOLLOW_END) -> list[float] | None:
    """返回第 0..end 天的七日移动中位数（与 scripts/outline_stats.py 同口径：以当日结尾的前 7 天）。"""
    days = window_days(d0, -(MOVING_WINDOW - 1), end)
    if not all(d in v for d in days):
        return None
    return [median(v[d0 + timedelta(days=i - k)] for k in range(MOVING_WINDOW))
            for i in range(end + 1)]


def first_decay_day(moving: list[float], base: float, multiplier: float = 2.0) -> int | None:
    """连续 14 天七日移动中位数均低于 multiplier * base 的首日；否则 None（右删失）。"""
    thr = multiplier * base
    for i in range(DECAY_START, DECAY_LAST_START + 1):
        if max(moving[i:i + DECAY_RUN]) < thr:
            return i
    return None


def screen_cohort(people, roster, views):
    """筛选完整观察窗口人群，并给出逐人排除理由。"""
    rows = []
    for pid, v in sorted(views.items()):
        if pid not in people or people[pid]["date_check"] != "matched":
            continue
        d0 = death_date(people, pid)
        pre_days = window_days(d0, BASE_START, BASE_END)
        fol_days = window_days(d0, 0, FOLLOW_END)
        pre_missing = [d for d in pre_days if d not in v]
        fol_missing = [d for d in fol_days if d not in v]
        base = baseline_median(v, d0)
        reasons = []
        if pre_missing:
            reasons.append("生前基线窗口缺日")
        if fol_missing:
            reasons.append("第0–270天随访未满或缺日")
        if base is not None and base <= 0:
            reasons.append("基线中位数为0")
        eligible = not reasons
        rows.append({
            "person_id": pid,
            "name_zh": roster.get(pid, {}).get("name_zh", ""),
            "core": pid in roster,
            "death_date": d0.isoformat(),
            "first_obs": min(v).isoformat(),
            "last_obs": max(v).isoformat(),
            "pre_obs_days": len(pre_days) - len(pre_missing),
            "pre_expected_days": len(pre_days),
            "follow_obs_days": len(fol_days) - len(fol_missing),
            "follow_expected_days": len(fol_days),
            "pre_missing_days": len(pre_missing),
            "follow_missing_days": len(fol_missing),
            "baseline": "" if base is None else round(base, 2),
            "eligible": eligible,
            "exclusion_reason": "；".join(reasons) if reasons else "",
        })
    return rows


def save_fig(fig, name: str):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{name}.png")
    plt.close(fig)
