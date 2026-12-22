"""R04 周年与平移对照逐年倍数、R05 周年和安慰剂日期的差异。"""
from __future__ import annotations

from datetime import date, timedelta

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from common import (
    ANNIVERSARY_PEOPLE, ANNIVERSARY_SHIFT, ANNIVERSARY_WINDOW, ANNIVERSARY_YEARS,
    PALETTE, TAB_DIR, death_date, save_fig, write_csv,
)
from coverage_plots import build_s09  # noqa: F401  (仅复用口径，不重复调用)


def _window_metrics(v, headlines, archive_valid, events_by_person, center: date, pid: str):
    obs = [center + timedelta(days=k) for k in ANNIVERSARY_WINDOW]
    ctrl = [d + timedelta(days=s) for d in obs for s in (-ANNIVERSARY_SHIFT, ANNIVERSARY_SHIFT)]
    all_days = obs + ctrl
    if not all(d in v for d in all_days):
        return None
    ratio = float(np.mean([v[d] for d in obs]) / max(np.mean([v[d] for d in ctrl]), 1e-9))
    obs_head = sum(headlines[pid][d] for d in obs)
    ctrl_head = sum(headlines[pid][d] for d in ctrl)
    obs_valid = sum(d in archive_valid for d in obs)
    ctrl_valid = sum(d in archive_valid for d in ctrl)
    ev_hits = [e["title"] for e in events_by_person.get(pid, [])
               if date.fromisoformat(e["date"]) in obs]
    return {
        "obs_mean_views": round(float(np.mean([v[d] for d in obs])), 2),
        "ctrl_mean_views": round(float(np.mean([v[d] for d in ctrl])), 2),
        "anniversary_ratio": round(ratio, 4),
        "obs_weibo_headline_days": obs_head,
        "ctrl_weibo_headline_days": ctrl_head,
        "obs_archive_valid_days": obs_valid,
        "ctrl_archive_valid_days": ctrl_valid,
        "archive_gap": int(obs_valid < 3 or ctrl_valid < 6),
        "events_in_window": "；".join(ev_hits),
    }


def build_anniversary(people, roster, views, headlines, events, archive_valid, danmaku=None):
    events_by_person: dict[str, list[dict]] = {}
    for e in events:
        events_by_person.setdefault(e["person_id"], []).append(e)

    ann_rows, pla_rows = [], []
    for pid in ANNIVERSARY_PEOPLE:
        d0 = death_date(people, pid)
        name = roster.get(pid, {}).get("name_zh", pid)
        for year in ANNIVERSARY_YEARS:
            center = d0.replace(year=year)
            m = _window_metrics(views[pid], headlines, archive_valid, events_by_person, center, pid)
            if m is None:
                continue
            ann_rows.append({
                "person_id": pid, "name_zh": name, "year": year,
                "anniversary_date": center.isoformat(),
                "obs_window": ",".join((center + timedelta(days=k)).isoformat() for k in ANNIVERSARY_WINDOW),
                "ctrl_days_offset": "±28",
                **m,
            })
            # 安慰剂：距周年 ±60/120/180/240 天，避开周年窗及其 ±28 天对照
            for delta in (-240, -180, -120, -60, 60, 120, 180, 240):
                pcenter = center + timedelta(days=delta)
                pm = _window_metrics(views[pid], headlines, archive_valid, events_by_person, pcenter, pid)
                if pm is None:
                    continue
                pla_rows.append({
                    "person_id": pid, "name_zh": name, "year": year,
                    "placebo_date": pcenter.isoformat(), "offset_from_anniversary_days": delta,
                    **pm,
                })
    ann = pd.DataFrame(ann_rows)
    pla = pd.DataFrame(pla_rows)
    write_csv(TAB_DIR / "anniversary_windows.csv", list(ann.columns), ann.to_dict("records"))
    write_csv(TAB_DIR / "placebo_windows.csv", list(pla.columns), pla.to_dict("records"))

    # 逐人逐年：周年倍数与安慰剂中位数之差
    cmp_rows = []
    for _, r in ann.iterrows():
        sub = pla[(pla["person_id"] == r["person_id"]) & (pla["year"] == r["year"])]
        cmp_rows.append({
            "person_id": r["person_id"], "name_zh": r["name_zh"], "year": r["year"],
            "anniversary_ratio": r["anniversary_ratio"],
            "placebo_median_ratio": round(float(sub["anniversary_ratio"].median()), 4) if len(sub) else "",
            "placebo_n": len(sub),
            "diff": round(float(r["anniversary_ratio"] - sub["anniversary_ratio"].median()), 4) if len(sub) else "",
            "archive_gap": int(r["archive_gap"]),
            "obs_weibo_headline_days": r["obs_weibo_headline_days"],
            "events_in_window": r["events_in_window"],
        })
    cmp = pd.DataFrame(cmp_rows)
    cmp.to_csv(TAB_DIR / "R05.csv", index=False, encoding="utf-8-sig")
    ann.to_csv(TAB_DIR / "R04.csv", index=False, encoding="utf-8-sig")

    valid_diff = cmp["diff"].dropna()
    try:
        wilcox_p = float(wilcoxon(valid_diff).pvalue)
    except Exception:
        wilcox_p = None

    per_person = []
    for pid in ANNIVERSARY_PEOPLE:
        s = cmp[cmp["person_id"] == pid]
        p = pla[pla["person_id"] == pid]
        per_person.append({
            "person_id": pid, "name_zh": roster.get(pid, {}).get("name_zh", pid),
            "anniversary_mean": round(float(s["anniversary_ratio"].mean()), 3),
            "placebo_mean": round(float(p["anniversary_ratio"].mean()), 3),
            "mean_diff": round(float(s["anniversary_ratio"].mean() - p["anniversary_ratio"].mean()), 3),
            "years_above_2x": int((s["anniversary_ratio"] >= 2).sum()),
            "weibo_headline_days": int(s["obs_weibo_headline_days"].sum()),
        })
    pd.DataFrame(per_person).to_csv(TAB_DIR / "anniversary_person_summary.csv", index=False, encoding="utf-8-sig")

    # R04 图：双面板——上=百科周年倍数，下=弹幕周年倍数（旧视频长尾回峰）
    has_dm = danmaku is not None and not danmaku.empty
    fig, axes = plt.subplots(2, 1, figsize=(11, 9.2), sharex=True)
    ax = axes[0]
    x = np.arange(len(ANNIVERSARY_YEARS))
    w = 0.15
    for i, pid in enumerate(ANNIVERSARY_PEOPLE):
        sub = ann[ann["person_id"] == pid].set_index("year")
        vals = [sub.loc[yr, "anniversary_ratio"] if yr in sub.index else np.nan for yr in ANNIVERSARY_YEARS]
        ax.bar(x + (i - 2) * w, vals, width=w, color=PALETTE[i % len(PALETTE)],
               label=roster.get(pid, {}).get("name_zh", pid))
        for xi, val in zip(x + (i - 2) * w, vals):
            if np.isfinite(val):
                ax.text(xi, val + 0.25, f"{val:.1f}", ha="center", fontsize=7)
    ax.axhline(1, color="#4a5568", ls="--", lw=1)
    ax.set_ylabel("百科：周年窗 / 对照窗\n日均浏览（倍数）")
    ax.set_title("A. 百科日表周年倍数（逝世月日 ±1 天 vs 平移 ±28 天）", fontsize=11)
    ax.legend(ncol=5, fontsize=8)

    ax2 = axes[1]
    if has_dm:
        dm_pids = list(dict.fromkeys(danmaku["person_id"]))
        w2 = 0.7 / max(len(dm_pids), 1)
        for i, pid in enumerate(dm_pids):
            sub = danmaku[danmaku["person_id"] == pid].set_index("year")
            vals = []
            for yr in ANNIVERSARY_YEARS:
                v = sub.loc[yr, "danmaku_ratio"] if yr in sub.index else np.nan
                vals.append(float(v) if v != "" and pd.notna(v) else np.nan)
            color = PALETTE[i % len(PALETTE)]
            ax2.bar(x + (i - (len(dm_pids) - 1) / 2) * w2, vals, width=w2,
                    color=color, alpha=0.85, label=roster.get(pid, {}).get("name_zh", pid))
        ax2.axhline(1, color="#4a5568", ls="--", lw=1)
        ax2.set_ylabel("弹幕：周年窗 / 对照窗\n日均弹幕（倍数）")
        ax2.set_title("B. B 站旧视频弹幕周年回峰（发布≥2 年；实时弹幕池截断，非全量历史）", fontsize=11)
        ax2.legend(ncol=6, fontsize=7.5)
    else:
        ax2.text(0.5, 0.5, "弹幕数据未生成（先运行 harvester）", ha="center", va="center",
                 transform=ax2.transAxes, fontsize=11, color="#718096")
        ax2.set_title("B. B 站旧视频弹幕周年回峰（缺失）", fontsize=11)
    ax2.set_xticks(x, [str(y) for y in ANNIVERSARY_YEARS])
    ax2.set_xlabel("年份（周年为逝世月日/作品纪念日；2026 年数据截至采集日）")
    fig.suptitle("R04 周年与平移对照的逐年倍数（百科 + B 站弹幕并列）", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    save_fig(fig, "R04")

    # R05 图：周年 vs 安慰剂分布 + 逐人差值
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [1.15, 1]})
    ax1.boxplot([ann["anniversary_ratio"].values, pla["anniversary_ratio"].values],
                tick_labels=["周年窗口（n=20）", f"安慰剂窗口（n={len(pla)}）"],
                widths=0.5, patch_artist=True, showfliers=False,
                boxprops=dict(facecolor="#bee3f8"), medianprops=dict(color="#c53030", lw=2))
    ax1.scatter(np.ones(len(ann)) + np.random.default_rng(42).uniform(-0.08, 0.08, len(ann)),
                ann["anniversary_ratio"], s=18, color="#2b6cb0", alpha=0.7)
    ax1.scatter(np.ones(len(pla)) * 2 + np.random.default_rng(43).uniform(-0.08, 0.08, len(pla)),
                pla["anniversary_ratio"], s=10, color="#718096", alpha=0.35)
    ax1.axhline(1, color="#4a5568", ls="--", lw=1)
    ax1.set_ylabel("观察窗 / 对照窗日均浏览倍数")
    ax1.set_title("A. 周年与安慰剂倍数分布", fontsize=10)

    xp = np.arange(len(per_person))
    diffs = [r["mean_diff"] for r in per_person]
    cols = ["#c53030" if d > 0 else "#2f855a" for d in diffs]
    ax2.bar(xp, diffs, color=cols, width=0.6)
    ax2.axhline(0, color="#4a5568", lw=1)
    ax2.set_xticks(xp, [r["name_zh"] for r in per_person], rotation=20, ha="right")
    ax2.set_ylabel("周年均值 − 安慰剂均值（倍数）")
    ax2.set_title(f"B. 逐人周年净效应（Wilcoxon p={wilcox_p:.4f}）" if wilcox_p is not None else "B. 逐人周年净效应", fontsize=10)
    fig.suptitle("R05 周年和安慰剂日期的差异", fontsize=14)
    fig.tight_layout()
    save_fig(fig, "R05")

    return {
        "anniversary_windows": len(ann), "placebo_windows": len(pla),
        "wilcoxon_p": wilcox_p, "per_person": per_person,
        "archive_gaps": int(ann["archive_gap"].sum()),
    }
