"""S02 覆盖矩阵、S03 单条作品与话题入口构成、S06 八类记忆标签分布。"""
from __future__ import annotations

from collections import Counter, defaultdict

import matplotlib.pyplot as plt
import numpy as np

from common import (
    DIM_ZH, PALETTE, PLATFORM_ZH, TAB_DIR, ensure_dirs, load_social, save_fig, write_csv,
)

PLATFORMS = ("bilibili", "weibo", "douyin")
DIMS = ("tribute", "biography", "reuse", "meme", "ritual", "ai_afterlife", "controversy", "news")


def build_s02(items, roster):
    order = list(roster)
    counts = {(p, plat): 0 for p in order for plat in PLATFORMS}
    for r in items:
        key = (r["person_id"], r["platform"])
        if key in counts:
            counts[key] += 1
    rows = []
    for pid in order:
        row = {"person_id": pid, "name_zh": roster[pid]["name_zh"]}
        for plat in PLATFORMS:
            row[plat] = counts[(pid, plat)]
        row["total"] = sum(row[p] for p in PLATFORMS)
        rows.append(row)
    write_csv(TAB_DIR / "S02.csv", ["person_id", "name_zh", *PLATFORMS, "total"], rows)

    matrix = np.array([[counts[(pid, plat)] for plat in PLATFORMS] for pid in order])
    fig, ax = plt.subplots(figsize=(6.4, 11.2))
    im = ax.imshow(matrix, cmap="Blues", aspect="auto")
    ax.set_xticks(range(3), [PLATFORM_ZH[p] for p in PLATFORMS])
    ax.set_yticks(range(len(order)), [roster[p]["name_zh"] for p in order], fontsize=8)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix[i, j]
            ax.text(j, i, str(v), ha="center", va="center", fontsize=7,
                    color="white" if v > matrix.max() * 0.6 else "#1a202c")
    ax.set_title("S02 30 位核心人物 × 三平台单条内容数\n（不含 589 条话题入口）", fontsize=11)
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.35, label="单条内容数")
    save_fig(fig, "S02")
    return {"people": len(order), "cells": int((matrix > 0).sum()), "total": int(matrix.sum())}


def build_s03(items, topics, roster):
    per = defaultdict(lambda: {"items": 0, "topics": 0})
    for r in items:
        per[r["person_id"]]["items"] += 1
    for r in topics:
        per[r["person_id"]]["topics"] += 1
    rows = []
    for pid, c in sorted(per.items(), key=lambda kv: -(kv[1]["items"] + kv[1]["topics"])):
        rows.append({"person_id": pid, "items": c["items"], "topics": c["topics"],
                     "total": c["items"] + c["topics"]})
    write_csv(TAB_DIR / "S03.csv", ["person_id", "items", "topics", "total"], rows)

    plat_items = Counter(r["platform"] for r in items)
    plat_topics = Counter(r["platform"] for r in topics)
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.2), gridspec_kw={"width_ratios": [0.62, 1.38]})
    ax = axes[0]
    x = [PLATFORM_ZH[p] for p in PLATFORMS]
    iv = [plat_items[p] for p in PLATFORMS]
    tv = [plat_topics[p] for p in PLATFORMS]
    ax.bar(x, iv, color=PALETTE[0], label="单条作品/帖子")
    ax.bar(x, tv, bottom=iv, color="#cbd5e0", label="话题入口")
    for i, (a, b) in enumerate(zip(iv, tv)):
        ax.text(i, a + b + 6, f"{a}+{b}", ha="center", fontsize=9)
    ax.set_ylabel("条数（合计 1,932）")
    ax.set_ylim(0, max(a + b for a, b in zip(iv, tv)) * 1.18)
    ax.set_title("S03-a 平台 × 条目类型")
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1]
    labels = [roster.get(r["person_id"], {}).get("name_zh", r["person_id"]) for r in rows]
    items_v = [r["items"] for r in rows]
    topics_v = [r["topics"] for r in rows]
    y = np.arange(len(labels))
    ax.barh(y, items_v, color=PALETTE[0], label="单条作品/帖子")
    ax.barh(y, topics_v, left=items_v, color="#cbd5e0", label="话题入口")
    ax.set_yticks(y, labels, fontsize=7)
    ax.invert_yaxis()
    ax.set_xlabel("条数")
    ax.set_title("S03-b 逐人构成（按合计排序）")
    ax.legend(frameon=False, fontsize=8)
    save_fig(fig, "S03")
    return {"items": len(items), "topics": len(topics)}


def build_s06(items):
    counts = defaultdict(Counter)
    for r in items:
        counts[r["memory_dim"]][r["platform"]] += 1
    rows = []
    total = sum(sum(c.values()) for c in counts.values())
    for dim in DIMS:
        row = {"memory_dim": dim, "label": DIM_ZH[dim], "total": sum(counts[dim].values()),
               "share": round(100 * sum(counts[dim].values()) / total, 2) if total else 0}
        for plat in PLATFORMS:
            row[plat] = counts[dim][plat]
        rows.append(row)
    write_csv(TAB_DIR / "S06.csv", ["memory_dim", "label", *PLATFORMS, "total", "share"], rows)

    fig, ax = plt.subplots(figsize=(9.6, 5.2))
    x = [DIM_ZH[d] for d in DIMS]
    bottoms = np.zeros(len(DIMS))
    for pi, plat in enumerate(PLATFORMS):
        vals = np.array([counts[d][plat] for d in DIMS])
        ax.bar(x, vals, bottom=bottoms, color=PALETTE[pi % len(PALETTE)], label=PLATFORM_ZH[plat])
        bottoms += vals
    for i, v in enumerate(bottoms):
        ax.text(i, v + 6, str(int(v)), ha="center", fontsize=9)
    ax.set_ylabel("单条内容数")
    ax.set_title("S06 八类记忆标签的样本分布（1,343 条单条内容）")
    ax.legend(frameon=False, fontsize=8)
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
    save_fig(fig, "S06")
    return {DIM_ZH[d]: int(sum(counts[d].values())) for d in DIMS}


def main():
    ensure_dirs()
    items, topics, roster, _ = load_social()
    print("S02", build_s02(items, roster))
    print("S03", build_s03(items, topics))
    print("S06", build_s06(items))


if __name__ == "__main__":
    main()
