"""S02 覆盖矩阵、S03 单条作品与话题入口构成、S06 八类记忆标签分布（含扩容大样本对照）。

精标口径来自 scratch/social_accepted.csv；扩容口径来自 data/clean/bilibili_videos_B.csv。
"""
from __future__ import annotations

from collections import Counter, defaultdict

import matplotlib.pyplot as plt
import numpy as np

from common import (
    DIM_ZH, PALETTE, PLATFORM_ZH, TAB_DIR, ensure_dirs, load_social, save_fig, write_csv,
)

PLATFORMS = ("bilibili", "weibo", "douyin")
DIMS = ("tribute", "biography", "reuse", "meme", "ritual", "ai_afterlife", "controversy", "news")
COLS = ("bilibili_curated", "bilibili_expanded", "weibo", "douyin")
COL_ZH = {"bilibili_curated": "B站精标", "bilibili_expanded": "B站扩容新增",
          "weibo": "微博", "douyin": "抖音"}


def build_s02(items, roster, expanded=None):
    order = list(roster)
    counts = {(p, c): 0 for p in order for c in COLS}
    for r in items:
        if r["platform"] in ("bilibili", "weibo", "douyin"):
            key = (r["person_id"], "bilibili_curated" if r["platform"] == "bilibili" else r["platform"])
            if key in counts:
                counts[key] += 1
    curated_bv = {r["item_id"] for r in items if r["platform"] == "bilibili"}
    for r in expanded or []:
        key = (r["person_id"], "bilibili_expanded")
        if key in counts and r["bvid"] not in curated_bv:
            counts[key] += 1

    rows = []
    for pid in order:
        row = {"person_id": pid, "name_zh": roster[pid]["name_zh"]}
        for c in COLS:
            row[c] = counts[(pid, c)]
        row["total"] = sum(row[c] for c in COLS)
        rows.append(row)
    write_csv(TAB_DIR / "S02.csv", ["person_id", "name_zh", *COLS, "total"], rows)

    matrix = np.array([[counts[(pid, c)] for c in COLS] for pid in order])
    fig, ax = plt.subplots(figsize=(7.6, 11.4))
    im = ax.imshow(matrix, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(COLS)), [COL_ZH[c] for c in COLS])
    ax.set_yticks(range(len(order)), [roster[p]["name_zh"] for p in order], fontsize=8)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix[i, j]
            ax.text(j, i, str(v), ha="center", va="center", fontsize=6.5,
                    color="white" if v > matrix.max() * 0.6 else "#1a202c")
    ax.set_title("S02 30 位核心人物 × 平台单条内容数\n（右三列为精标；B站扩容新增单列）", fontsize=10.5)
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.32, label="单条内容数")
    save_fig(fig, "S02")
    return {"people": len(order), "cells": int((matrix > 0).sum()),
            "curated": int(matrix[:, 0].sum()), "expanded": int(matrix[:, 1].sum()),
            "total": int(matrix.sum())}


def build_s03(items, topics, roster, expanded=None, danmaku_total=0):
    per = defaultdict(lambda: {"items": 0, "topics": 0, "expanded": 0})
    for r in items:
        per[r["person_id"]]["items"] += 1
    for r in topics:
        per[r["person_id"]]["topics"] += 1
    curated_bv = {r["item_id"] for r in items if r["platform"] == "bilibili"}
    for r in expanded or []:
        if r["bvid"] not in curated_bv:
            per[r["person_id"]]["expanded"] += 1
    rows = []
    for pid, c in sorted(per.items(), key=lambda kv: -(kv[1]["items"] + kv[1]["topics"] + kv[1]["expanded"])):
        rows.append({"person_id": pid, **c, "total": c["items"] + c["topics"] + c["expanded"]})
    write_csv(TAB_DIR / "S03.csv", ["person_id", "items", "topics", "expanded", "total"], rows)

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 6.4), gridspec_kw={"width_ratios": [0.6, 1.4]})
    ax = axes[0]
    x = ["单条精标", "话题入口", "B站扩容视频"]
    vals = [len(items), len(topics), int(sum(r["expanded"] for r in rows))]
    bars = ax.bar(x, vals, color=[PALETTE[0], "#cbd5e0", PALETTE[2]])
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + max(vals) * 0.02, f"{v}", ha="center", fontsize=9)
    ax.set_ylim(0, max(vals) * 1.2)
    ax.set_ylabel("条数")
    ax.set_title("S03-a 三类数据体量" + (f"\n弹幕样本 {danmaku_total:,} 条" if danmaku_total else ""))
    plt.setp(ax.get_xticklabels(), fontsize=8)

    ax = axes[1]
    labels = [roster.get(r["person_id"], {}).get("name_zh", r["person_id"]) for r in rows]
    y = np.arange(len(labels))
    a = np.array([r["items"] for r in rows])
    b = np.array([r["topics"] for r in rows])
    c = np.array([r["expanded"] for r in rows])
    ax.barh(y, a, color=PALETTE[0], label="单条精标")
    ax.barh(y, b, left=a, color="#cbd5e0", label="话题入口")
    ax.barh(y, c, left=a + b, color=PALETTE[2], label="B站扩容视频")
    ax.set_yticks(y, labels, fontsize=7)
    ax.invert_yaxis()
    ax.set_xlabel("条数")
    ax.set_title("S03-b 逐人构成（按合计排序）")
    ax.legend(frameon=False, fontsize=8)
    save_fig(fig, "S03")
    return {"items": len(items), "topics": len(topics),
            "expanded": int(sum(r["expanded"] for r in rows)), "danmaku": danmaku_total}


def build_s06(items, year_rows=None):
    counts = defaultdict(Counter)
    for r in items:
        counts[r["memory_dim"]][r["platform"]] += 1
    total = sum(sum(c.values()) for c in counts.values())
    rows = []
    for dim in DIMS:
        row = {"memory_dim": dim, "label": DIM_ZH[dim], "total": sum(counts[dim].values()),
               "share": round(100 * sum(counts[dim].values()) / total, 2) if total else 0}
        for plat in PLATFORMS:
            row[plat] = counts[dim][plat]
        rows.append(row)
    write_csv(TAB_DIR / "S06.csv", ["memory_dim", "label", *PLATFORMS, "total", "share"], rows)

    fig, axes = plt.subplots(1, 2, figsize=(13.4, 5.2), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axes[0]
    x = [DIM_ZH[d] for d in DIMS]
    bottoms = np.zeros(len(DIMS))
    for pi, plat in enumerate(PLATFORMS):
        vals = np.array([counts[d][plat] for d in DIMS])
        ax.bar(x, vals, bottom=bottoms, color=PALETTE[pi % len(PALETTE)], label=PLATFORM_ZH[plat])
        bottoms += vals
    for i, v in enumerate(bottoms):
        ax.text(i, v + 6, str(int(v)), ha="center", fontsize=9)
    ax.set_ylabel("单条内容数")
    ax.set_title("S06-a 八类记忆标签的精标分布（1,343 条）")
    ax.legend(frameon=False, fontsize=8)
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")

    ax = axes[1]
    years = [int(r["year"]) for r in (year_rows or [])]
    if years:
        bottoms = np.zeros(len(years))
        for ci, cls in enumerate(("致敬", "复用", "玩梗")):
            vals = np.array([r[f"{cls}_share"] for r in year_rows])
            ax.bar(years, vals, bottom=bottoms, color=PALETTE[ci * 2], label=cls, width=0.72)
            bottoms += vals
        ax.set_xticks([y for y in years if y % 2 == 0 or y == years[-1]])
        plt.setp(ax.get_xticklabels(), fontsize=8)
        ax.set_ylabel("自动预测占比（%）")
        ax.set_title("S06-b 扩容视频标题的自动预测分布（按发布年）")
        ax.legend(frameon=False, fontsize=7.5, ncol=3, loc="lower center",
                  bbox_to_anchor=(0.5, -0.22))
    else:
        ax.text(0.5, 0.5, "未生成扩容预测", ha="center")
    save_fig(fig, "S06")
    return {DIM_ZH[d]: int(sum(counts[d].values())) for d in DIMS}


def main():
    ensure_dirs()
    items, topics, roster, _ = load_social()
    print("S02", build_s02(items, roster))
    print("S03", build_s03(items, topics, roster))
    print("S06", build_s06(items))


if __name__ == "__main__":
    main()
