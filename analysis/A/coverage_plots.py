"""S09 榜单归档有效日期日历、S10 人物日表可用前史和随访长度。"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta

import matplotlib.pyplot as plt
import numpy as np

from common import (
    PALETTE, TAB_DIR, read_csv, save_fig, screen_cohort, write_csv, load_inputs,
)


def build_s09(archive_valid: dict[date, int]):
    """按日绘制微博归档有效日期日历，并单列知乎归档边界。"""
    cov = read_csv("data/meta/coverage.csv")
    weibo = {date.fromisoformat(r["date"]): r for r in cov if r["platform"] == "weibo"}
    zhihu = {date.fromisoformat(r["date"]): r for r in cov if r["platform"] == "zhihu"}
    rows = []
    for d in sorted(set(weibo) | set(zhihu) | set(archive_valid)):
        w = weibo.get(d)
        z = zhihu.get(d)
        w_valid = d in archive_valid
        z_valid = bool(z and z["parsed"] == z["reported"] and int(z["parsed"]) > 0)
        rows.append({
            "date": d.isoformat(),
            "weibo_reported": "" if not w else int(w["reported"]),
            "weibo_parsed": "" if not w else int(w["parsed"]),
            "weibo_valid": int(w_valid),
            "zhihu_reported": "" if not z else int(z["reported"]),
            "zhihu_parsed": "" if not z else int(z["parsed"]),
            "zhihu_valid": int(z_valid),
        })
    write_csv(TAB_DIR / "S09.csv",
              ["date", "weibo_reported", "weibo_parsed", "weibo_valid",
               "zhihu_reported", "zhihu_parsed", "zhihu_valid"], rows)

    # 年 × 月网格：每月按日着色（有效/缺档/无归档）
    years = sorted({d.year for d in weibo})
    months = range(1, 13)
    fig, axes = plt.subplots(len(years), 1, figsize=(13, 1.55 * len(years) + 1.2), squeeze=False)
    cmap = plt.matplotlib.colors.ListedColormap(["#e2e8f0", "#f6ad55", "#2b6cb0"])
    for yi, yr in enumerate(years):
        ax = axes[yi][0]
        grid = np.full((12, 31), -1, dtype=float)
        for m in months:
            for day in range(1, 32):
                try:
                    d = date(yr, m, day)
                except ValueError:
                    continue
                if d in weibo:
                    grid[m - 1, day - 1] = 1 if d in archive_valid else 0
                else:
                    grid[m - 1, day - 1] = -1
        masked = np.ma.masked_where(grid < 0, grid)
        ax.imshow(masked, cmap=cmap, vmin=0, vmax=1, aspect="auto")
        ax.set_yticks(list(months), [f"{m}月" for m in months], fontsize=9)
        ax.set_xticks(range(31), [str(d) for d in range(1, 32)], fontsize=8)
        ax.set_title(f"{yr} 年微博热搜归档（parsed = reported 且 > 0 记为有效）", fontsize=10, loc="left")
        ax.grid(False)
    from matplotlib.patches import Patch
    handles = [Patch(facecolor="#2b6cb0", label="有效归档日"),
               Patch(facecolor="#f6ad55", label="归档存在但解析不等/为0"),
               Patch(facecolor="#e2e8f0", label="无归档（未观测）")]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02))
    fig.suptitle("S09 榜单归档有效日期日历", fontsize=14, y=1.045)
    fig.tight_layout()
    save_fig(fig, "S09")

    valid_days = sorted(archive_valid)
    zh_valid = [d for d, r in zhihu.items() if r["parsed"] == r["reported"] and int(r["parsed"]) > 0]
    return {
        "valid_days": len(valid_days),
        "valid_range": f"{valid_days[0]} 至 {valid_days[-1]}" if valid_days else "",
        "zhihu_last_valid": max(zh_valid).isoformat() if zh_valid else "",
        "weibo_total_files": len(weibo),
    }


def build_s10(people, roster, views):
    screen = screen_cohort(people, roster, views)
    write_csv(TAB_DIR / "S10.csv",
              ["person_id", "name_zh", "core", "death_date", "first_obs", "last_obs",
               "pre_obs_days", "pre_expected_days", "follow_obs_days", "follow_expected_days",
               "pre_missing_days", "follow_missing_days", "baseline", "eligible", "exclusion_reason"],
              screen)
    screen.sort(key=lambda r: r["death_date"])
    inc = [r for r in screen if r["eligible"]]
    exc = [r for r in screen if not r["eligible"]]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 9.2), gridspec_kw={"width_ratios": [1.35, 1]})
    y1 = np.arange(len(inc))
    ax1.barh(y1, [r["pre_obs_days"] for r in inc], color="#2b6cb0", height=0.78, label="生前基线可用日数（需 49）")
    ax1.barh(y1, [r["follow_obs_days"] for r in inc],
             left=[r["pre_obs_days"] for r in inc], color="#2f855a", height=0.78,
             label="随访可用日数（需 271）")
    ax1.axvline(49, color="#c53030", ls="--", lw=1)
    ax1.axvline(49 + 271, color="#c53030", ls="--", lw=1)
    ax1.set_yticks(y1)
    ax1.set_yticklabels([f"{r['name_zh'] or r['person_id']}" + (" ★" if r["core"] else "")
                         for r in inc], fontsize=8)
    ax1.set_xlabel("可用观测日数（生前 49 天 + 随访 271 天）")
    ax1.set_title(f"A. 入选 {len(inc)} 人（★ 核心名单 {sum(r['core'] for r in inc)} 人）", fontsize=10)
    ax1.legend(loc="lower right", fontsize=8)
    ax1.invert_yaxis()

    y2 = np.arange(len(exc))
    reason_color = {"生前基线窗口缺日；第0–270天随访未满或缺日": "#a0aec0",
                    "第0–270天随访未满或缺日；基线中位数为0": "#f6ad55",
                    "生前基线窗口缺日": "#90cdf4",
                    "第0–270天随访未满或缺日": "#cbd5e0"}
    cols = [reason_color.get(r["exclusion_reason"], "#e2e8f0") for r in exc]
    ax2.barh(y2, [r["pre_obs_days"] for r in exc], color=cols, height=0.78)
    ax2.barh(y2, [r["follow_obs_days"] for r in exc],
             left=[r["pre_obs_days"] for r in exc], color=cols, height=0.78, alpha=0.6)
    ax2.axvline(49, color="#c53030", ls="--", lw=1)
    ax2.axvline(49 + 271, color="#c53030", ls="--", lw=1)
    ax2.set_yticks(y2)
    ax2.set_yticklabels([r["death_date"][:4] for r in exc], fontsize=6.5)
    ax2.set_xlabel("可用观测日数（生前 49 天 + 随访 271 天）")
    ax2.set_title(f"B. 排除 {len(exc)} 人（按逝世年份排列，颜色=排除理由）", fontsize=10)
    ax2.invert_yaxis()
    from matplotlib.patches import Patch
    ax2.legend(handles=[Patch(facecolor=c, label=k.replace("；", " + ")) for k, c in reason_color.items()],
               fontsize=6.8, loc="lower right")
    fig.suptitle("S10 人物日表可用前史和随访长度", fontsize=14)
    fig.tight_layout()
    save_fig(fig, "S10")

    cnt = Counter(r["exclusion_reason"] or "入选" for r in screen)
    return {
        "total_screened": len(screen),
        "eligible": len(inc),
        "core_eligible": sum(1 for r in screen if r["eligible"] and r["core"]),
        "reason_counts": dict(cnt),
    }
