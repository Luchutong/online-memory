"""R01 科比与张雪峰绝对量/相对量、R02 回落阈值敏感性与删失标记，以及 AFT 回归。"""
from __future__ import annotations

from datetime import timedelta

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter, WeibullAFTFitter
from lifelines.statistics import logrank_test

from common import (
    BASE_END, BASE_START, DECAY_START, FOLLOW_END, PALETTE, TAB_DIR,
    baseline_median, death_date, first_decay_day, moving_medians, save_fig,
    screen_cohort, window_days, write_csv,
)


def _series_frame(v, d0, pid, name, core):
    base = baseline_median(v, d0)
    mov = moving_medians(v, d0)
    if base is None or mov is None or base <= 0:
        return None
    rows = []
    for i, val in enumerate(mov):
        rows.append({
            "person_id": pid, "name_zh": name, "core": int(core),
            "day": i, "date": (d0 + timedelta(days=i)).isoformat(),
            "moving_median_views": round(val, 2),
            "baseline_views": round(base, 2),
            "ratio_to_baseline": round(val / base, 4),
            "threshold_2x": round(2 * base, 2),
        })
    return pd.DataFrame(rows), base, mov


def build_r01(people, roster, views):
    frames = []
    meta = {}
    for pid in ("kobe", "zhang_xuefeng"):
        d0 = death_date(people, pid)
        out = _series_frame(views[pid], d0, pid, roster.get(pid, {}).get("name_zh", pid), pid in roster)
        df, base, mov = out
        frames.append(df)
        meta[pid] = {"d0": d0, "base": base, "mov": mov,
                     "name": roster.get(pid, {}).get("name_zh", pid),
                     "decay": first_decay_day(mov, base, 2.0),
                     "last_views": mov[-1], "last_ratio": mov[-1] / base}
    all_df = pd.concat(frames, ignore_index=True)
    all_df.to_csv(TAB_DIR / "R01.csv", index=False, encoding="utf-8-sig")

    fig, axes = plt.subplots(2, 1, figsize=(11, 7.2), sharex=True)
    for ax, col, ylabel, title in zip(
        axes, ["moving_median_views", "ratio_to_baseline"],
        ["七日移动中位数（次/日）", "相对生前基线的倍数"],
        ["A. 绝对访问量", "B. 相对生前增幅（基线 = 第 −56 至 −8 天日浏览中位数）"],
    ):
        for pid, color in zip(("kobe", "zhang_xuefeng"), PALETTE[:2]):
            sub = all_df[all_df["person_id"] == pid]
            ax.plot(sub["day"], sub[col], color=color, lw=2,
                    label=f"{meta[pid]['name']}（基线 {meta[pid]['base']:.0f}）")
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontsize=11, loc="left")
        ax.axvline(0, color="#4a5568", ls=":", lw=1.2)
        ax.axvline(DECAY_START, color="#a0aec0", ls=":", lw=0.9)
    axes[0].axhline(2 * meta["kobe"]["base"], color=PALETTE[0], ls="--", lw=0.9, alpha=0.7)
    axes[0].axhline(2 * meta["zhang_xuefeng"]["base"], color=PALETTE[1], ls="--", lw=0.9, alpha=0.7)
    axes[1].axhline(2.0, color="#c53030", ls="--", lw=1.2, label="2 倍基线阈值")
    axes[0].axvline(meta["kobe"]["decay"], color=PALETTE[0], ls="-.", lw=1.2,
                    label=f"科比回落日 第{meta['kobe']['decay']}天")
    axes[1].annotate("张雪峰：270 天内未达连续 14 天 < 2 倍基线（右删失）",
                     xy=(FOLLOW_END, 2.0), xytext=(110, 180),
                     fontsize=9, color=PALETTE[1],
                     bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=PALETTE[1], alpha=0.9),
                     arrowprops=dict(arrowstyle="->", color=PALETTE[1], lw=1))
    axes[1].set_xlim(BASE_START, FOLLOW_END)
    axes[1].set_xticks(range(-56, 271, 28))
    axes[1].set_xlabel("相对逝世日（天，0 = 逝世日）")
    axes[0].legend(loc="upper right", fontsize=9)
    axes[1].legend(loc="upper right", fontsize=9)
    fig.suptitle("R01 科比与张雪峰的绝对量和相对量曲线", fontsize=14)
    fig.tight_layout()
    save_fig(fig, "R01")
    return meta


def build_decay_and_aft(people, roster, views, r01_meta):
    """36 人回落日、删失标记、阈值/日期敏感性、AFT 回归与 KM 比较。"""
    screen = [r for r in screen_cohort(people, roster, views) if r["eligible"]]
    settings = [
        ("2x", 2.0, 0), ("3x", 3.0, 0), ("5x", 5.0, 0),
        ("2x_shift_m1", 2.0, -1), ("2x_shift_p1", 2.0, +1),
    ]
    records = []
    for r in screen:
        pid = r["person_id"]
        v = views[pid]
        d0 = death_date(people, pid)
        base = baseline_median(v, d0)
        mov = moving_medians(v, d0)
        rec = {
            "person_id": pid, "name_zh": r["name_zh"], "core": int(r["core"]),
            "death_date": r["death_date"], "baseline": round(base, 2),
            "last_week_median": round(mov[-1], 2),
            "last_week_ratio": round(mov[-1] / base, 4),
        }
        for tag, mult, shift in settings:
            d_eff = d0 + timedelta(days=shift)
            days_needed = window_days(d_eff, -6, FOLLOW_END)
            if shift != 0 and not all(d in v for d in days_needed):
                rec[f"decay_{tag}"] = ""
                rec[f"event_{tag}"] = ""
                continue
            b = base if shift == 0 else baseline_median(v, d_eff)
            m = mov if shift == 0 else moving_medians(v, d_eff)
            if b is None or m is None or b <= 0:
                rec[f"decay_{tag}"] = ""
                rec[f"event_{tag}"] = ""
                continue
            day = first_decay_day(m, b, mult)
            rec[f"decay_{tag}"] = FOLLOW_END if day is None else day
            rec[f"event_{tag}"] = 0 if day is None else 1
        # 首周强度（供 AFT 与 C 组核对）
        fw_days = window_days(d0, 0, 6)
        rec["first_week_mean"] = round(sum(v[d] for d in fw_days) / 7, 2)
        rec["first_week_ratio"] = round(rec["first_week_mean"] / base, 4)
        records.append(rec)
    dec = pd.DataFrame(records)
    dec.to_csv(TAB_DIR / "decay_censoring.csv", index=False, encoding="utf-8-sig")

    # AFT 回归：以 2x 基准为准，未达回落按 270 天右删失
    aft_df = dec[["person_id", "core", "baseline", "first_week_ratio", "decay_2x", "event_2x"]].copy()
    aft_df = aft_df.rename(columns={"decay_2x": "T", "event_2x": "E"})
    aft_df["log_baseline"] = np.log(aft_df["baseline"])
    aft_df["first_week_ratio"] = np.clip(aft_df["first_week_ratio"], 0, 50)
    aft_rows = []
    km_all = KaplanMeierFitter().fit(aft_df["T"], aft_df["E"])
    km_summary = {"km_median": float(km_all.median_survival_time_) if np.isfinite(km_all.median_survival_time_) else None,
                  "events": int(aft_df["E"].sum()), "censored": int((1 - aft_df["E"]).sum()), "n": len(aft_df)}
    try:
        aft = WeibullAFTFitter().fit(aft_df, duration_col="T", event_col="E",
                                    formula="log_baseline + core + first_week_ratio")
        summary = aft.summary
        for name, row in summary.iterrows():
            term = name[-1] if isinstance(name, tuple) else name
            if isinstance(name, tuple) and name[0] == "rho_":
                term = "rho_形状参数"
            aft_rows.append({
                "model": "WeibullAFT", "term": term,
                "coef": round(float(row["coef"]), 4),
                "time_ratio_exp_coef": round(float(np.exp(row["coef"])), 4),
                "ci_lower": round(float(np.exp(row["coef lower 95%"])), 4),
                "ci_upper": round(float(np.exp(row["coef upper 95%"])), 4),
                "p_value": round(float(row["p"]), 4),
            })
        aft_summary = aft.summary
        rho = float(aft_summary.loc["rho_", "coef"].iloc[0]) if "rho_" in aft_summary.index else None
        aft_median = float(aft.median_survival_time_)
    except Exception as exc:
        aft_rows.append({"model": "WeibullAFT", "term": f"FAILED:{type(exc).__name__}",
                         "coef": "", "time_ratio_exp_coef": "", "ci_lower": "", "ci_upper": "", "p_value": ""})
        rho, aft_median = None, None

    # 分组 KM 与 log-rank 检验
    core_mask = aft_df["core"] == 1
    km_core = KaplanMeierFitter().fit(aft_df.loc[core_mask, "T"], aft_df.loc[core_mask, "E"])
    km_non = KaplanMeierFitter().fit(aft_df.loc[~core_mask, "T"], aft_df.loc[~core_mask, "E"])
    lr = logrank_test(aft_df.loc[core_mask, "T"], aft_df.loc[~core_mask, "T"],
                      aft_df.loc[core_mask, "E"], aft_df.loc[~core_mask, "E"])
    comp_rows = [
        {"item": "AFT 中位回落时间(天)", "value": round(aft_median, 2) if aft_median else ""},
        {"item": "KM 中位回落时间(天)", "value": round(km_summary["km_median"], 2) if km_summary["km_median"] else "未达到"},
        {"item": "事件数 / 右删失数", "value": f"{km_summary['events']} / {km_summary['censored']}"},
        {"item": "Weibull rho", "value": round(rho, 4) if rho else ""},
        {"item": "核心名单 KM 中位(天)", "value": round(float(km_core.median_survival_time_), 2)
         if np.isfinite(km_core.median_survival_time_) else "未达到"},
        {"item": "非核心 KM 中位(天)", "value": round(float(km_non.median_survival_time_), 2)
         if np.isfinite(km_non.median_survival_time_) else "未达到"},
        {"item": "核心 vs 非核心 log-rank p", "value": round(float(lr.p_value), 4)},
    ]
    write_csv(TAB_DIR / "aft_regression.csv",
              ["model", "term", "coef", "time_ratio_exp_coef", "ci_lower", "ci_upper", "p_value"], aft_rows)
    write_csv(TAB_DIR / "aft_vs_km.csv", ["item", "value"], comp_rows)

    # R02 底表：各设定汇总
    sens_rows = []
    for tag, mult, shift in settings:
        e_col, t_col = f"event_{tag}", f"decay_{tag}"
        sub = dec[dec[e_col] != ""]
        ev = int(pd.to_numeric(sub[e_col]).sum())
        cen = len(sub) - ev
        times = pd.to_numeric(sub[t_col])
        km = KaplanMeierFitter().fit(times, pd.to_numeric(sub[e_col]))
        med = km.median_survival_time_
        sens_rows.append({
            "setting": tag, "multiplier": mult, "date_shift_days": shift,
            "sample_size": len(sub), "events": ev, "censored": cen,
            "event_rate": round(ev / len(sub), 4),
            "km_median_day": round(float(med), 2) if np.isfinite(med) else "未达到",
        })
    write_csv(TAB_DIR / "R02.csv",
              ["setting", "multiplier", "date_shift_days", "sample_size", "events",
               "censored", "event_rate", "km_median_day"], sens_rows)

    # R02 图：左=敏感性与删失，右=AFT vs KM 生存曲线
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 6.4), gridspec_kw={"width_ratios": [1.55, 1]})
    ybase = np.arange(len(dec))
    offsets = np.linspace(-0.32, 0.32, len(settings))
    colors = PALETTE[:len(settings)]
    for (tag, mult, shift), off, col in zip(settings, offsets, colors):
        t = pd.to_numeric(dec[f"decay_{tag}"], errors="coerce").values
        e = pd.to_numeric(dec[f"event_{tag}"], errors="coerce").values
        mask = ~np.isnan(t)
        ax1.scatter(t[mask] + off, ybase[mask] + off, s=18, color=col,
                    marker="o" if np.all(e[mask] == 1) else None,
                    label=f"{tag}（事件 {int(np.nansum(e))} / 删失 {int(mask.sum() - np.nansum(e))}）", alpha=0.85)
        # 删失单独画空心三角
        cen = mask & (e == 0)
        ax1.scatter(t[cen] + off, ybase[cen] + off, s=34, marker="^",
                    facecolors="white", edgecolors=col, linewidths=1.2)
    ax1.axvline(FOLLOW_END, color="#c53030", ls="--", lw=1.2, label="共同随访终点 / 右删失 270")
    ax1.set_yticks(ybase)
    ax1.set_yticklabels([f"{r['name_zh'] or r['person_id']}" + (" ★" if r["core"] else "") for _, r in dec.iterrows()], fontsize=7.5)
    ax1.set_xlabel("首次持续回落日（天；未达者标记在 270 天删失边界）")
    ax1.set_title("A. 阈值与消息日期敏感性（★ 核心名单；空心三角 = 右删失）", fontsize=10)
    ax1.legend(fontsize=7.5, loc="lower right")
    ax1.invert_yaxis()

    grid = np.linspace(0, FOLLOW_END, 271)
    ax2.step(grid, km_all.predict(grid), where="post", color="#2d3748", lw=2, label="KM 非参数生存曲线")
    if aft_median:
        surv = aft.predict_survival_function(aft_df.assign(T=1.0, E=1))
        surv.index = pd.to_numeric(surv.index)
        ax2.plot(grid, np.interp(grid, surv.index.values, surv.iloc[:, 0].values),
                 color="#c53030", lw=2, ls="--", label="Weibull AFT 参数曲线")
    ax2.step(grid, km_core.predict(grid), where="post", color="#2b6cb0", lw=1.3, alpha=0.8, label="KM 核心名单")
    ax2.step(grid, km_non.predict(grid), where="post", color="#2f855a", lw=1.3, alpha=0.8, label="KM 非核心")
    ax2.set_xlim(0, FOLLOW_END)
    ax2.set_ylim(0, 1.02)
    ax2.set_xlabel("逝世后天数")
    ax2.set_ylabel("尚未回落的生存概率")
    ax2.set_title("B. AFT 与非参数生存曲线比较", fontsize=10)
    ax2.legend(fontsize=8)
    fig.suptitle("R02 回落阈值敏感性与删失标记", fontsize=14)
    fig.tight_layout()
    save_fig(fig, "R02")

    return {
        "n": len(dec), "events": km_summary["events"], "censored": km_summary["censored"],
        "aft_median": aft_median, "km_median": km_summary["km_median"],
        "sens": sens_rows, "aft_rows": aft_rows, "logrank_p": float(lr.p_value),
        "r01_meta": r01_meta,
    }
