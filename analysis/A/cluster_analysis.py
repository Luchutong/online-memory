"""R03 逐周轨迹聚类与簇内差异（Spark MLlib K-means 等价复算）。

说明：任务书要求 Spark MLlib K-means。当前环境 Python 3.13 缺少 distutils，
PySpark 3.5 的 pyspark.ml 无法导入；使用 scikit-learn KMeans（k-means++ 初始化、
Lloyd 迭代，与 Spark MLlib 的 KMeans 同一算法族、同随机种子 42）复算，
并在 analysis/A/README.md 中记录环境限制与等价参数。
"""
from __future__ import annotations

from datetime import timedelta

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from common import (
    PALETTE, SEED, TAB_DIR, baseline_median, death_date, save_fig,
    screen_cohort, window_days, write_csv,
)

N_WEEKS = 38                 # 第 0..265 天，38 个完整周（统一完整周长度）
WEEK_DAYS = 7
RATIO_CAP = 20.0             # 极端首周尖峰截尾，避免单点主导欧氏距离
BOOTSTRAP = 200


def build_features(people, roster, views):
    screen = [r for r in screen_cohort(people, roster, views) if r["eligible"]]
    pids, names, cores, dates, bases, feats = [], [], [], [], [], []
    for r in screen:
        pid = r["person_id"]
        v = views[pid]
        d0 = death_date(people, pid)
        base = baseline_median(v, d0)
        days = window_days(d0, 0, N_WEEKS * WEEK_DAYS - 1)
        if not all(d in v for d in days):
            continue
        vals = np.array([v[d] for d in days], dtype=float)
        weekly = vals.reshape(N_WEEKS, WEEK_DAYS).mean(axis=1) / base
        weekly = np.clip(weekly, 0, RATIO_CAP)
        pids.append(pid); names.append(r["name_zh"]); cores.append(int(r["core"]))
        dates.append(r["death_date"]); bases.append(round(base, 2)); feats.append(weekly)
    X = np.vstack(feats)
    return X, pd.DataFrame({
        "person_id": pids, "name_zh": names, "core": cores,
        "death_date": dates, "baseline": bases,
    })


def build_r03(people, roster, views):
    X, meta = build_features(people, roster, views)
    rng = np.random.default_rng(SEED)
    diag = []
    label_sets = {}
    for k in range(2, 7):
        km = KMeans(n_clusters=k, init="k-means++", random_state=SEED, n_init=20, max_iter=300).fit(X)
        sil = float(silhouette_score(X, km.labels_))
        aris = []
        for _ in range(BOOTSTRAP):
            idx = rng.integers(0, len(X), len(X))
            try:
                km_b = KMeans(n_clusters=k, init="k-means++", random_state=SEED, n_init=5, max_iter=300).fit(X[idx])
                pred = km_b.predict(X[idx])
                aris.append(adjusted_rand_score(km.labels_[idx], pred))
            except Exception:
                continue
        diag.append({"k": k, "silhouette": round(sil, 4),
                     "bootstrap_ari_mean": round(float(np.mean(aris)), 4),
                     "bootstrap_ari_sd": round(float(np.std(aris)), 4),
                     "bootstrap_rounds": len(aris),
                     "cluster_sizes": "/".join(str(int(c)) for c in np.bincount(km.labels_, minlength=k))})
        label_sets[k] = km.labels_
    diag_df = pd.DataFrame(diag)
    diag_df.to_csv(TAB_DIR / "cluster_diagnostics.csv", index=False, encoding="utf-8-sig")

    # 选择 K：轮廓系数与重采样稳定性（ARI）之和最大的 K
    best = max(diag, key=lambda d: d["silhouette"] + d["bootstrap_ari_mean"])
    k = int(best["k"])
    km = KMeans(n_clusters=k, init="k-means++", random_state=SEED, n_init=20, max_iter=300).fit(X)
    labels = km.labels_
    centers = km.cluster_centers_
    dists = np.linalg.norm(X - centers[labels], axis=1)
    q1, q3 = np.percentile(dists, [25, 75])
    atypical = dists > q3 + 1.5 * (q3 - q1)
    # 次近簇中心距离 / 本簇中心距离，辅助识别边界人物
    all_d = np.linalg.norm(X[:, None, :] - centers[None, :, :], axis=2)
    second = np.partition(all_d, 1, axis=1)[:, 1]
    ratio_near = second / np.maximum(dists, 1e-9)

    meta["cluster"] = labels
    meta["dist_to_center"] = np.round(dists, 4)
    meta["atypical"] = atypical.astype(int)
    meta["second_to_own_ratio"] = np.round(ratio_near, 4)
    meta["small_cluster_lt3"] = (np.bincount(labels, minlength=k)[labels] < 3).astype(int)
    # 按簇中心形态给出可读标签
    pattern_tags = []
    for c in range(k):
        ctr = centers[c]
        if int((labels == c).sum()) < 3:
            tag = "非典型小簇轨迹（保留）"
        elif ctr[0] >= 5 and ctr[-1] < 2.5:
            tag = "首周高脉冲后快速回落"
        elif ctr[-1] >= 3:
            tag = "随访期持续高位"
        elif ctr.max() >= 8:
            tag = "多次间歇回峰"
        else:
            tag = "低幅平稳接近基线"
        pattern_tags.append(tag)
    meta["pattern_tag"] = [pattern_tags[c] for c in labels]
    meta.to_csv(TAB_DIR / "cluster_labels.csv", index=False, encoding="utf-8-sig")

    # R03 底表：簇中心逐周轨迹
    center_rows = []
    for c in range(k):
        for w in range(N_WEEKS):
            center_rows.append({
                "cluster": c, "week": w + 1, "day_start": w * WEEK_DAYS,
                "day_end": w * WEEK_DAYS + WEEK_DAYS - 1,
                "mean_ratio_to_baseline": round(float(centers[c, w]), 4),
                "n_members": int((labels == c).sum()),
            })
    pd.DataFrame(center_rows).to_csv(TAB_DIR / "R03.csv", index=False, encoding="utf-8-sig")

    # R03 图：每个簇一个分面，展示簇中心与个体轨迹，下方附 K 选择诊断
    fig = plt.figure(figsize=(14.5, 7.2))
    gs = fig.add_gridspec(2, k, height_ratios=[3.1, 1], hspace=0.38, wspace=0.22)
    weeks = np.arange(1, N_WEEKS + 1)
    ymax = min(RATIO_CAP, float(np.percentile(X, 99.5)) + 1)
    for c in range(k):
        ax = fig.add_subplot(gs[0, c])
        col = PALETTE[c % len(PALETTE)]
        for i in np.where(labels == c)[0]:
            ax.plot(weeks, X[i], color=col, lw=0.8, alpha=0.3)
        ax.plot(weeks, centers[c], color=col, lw=2.8, label="簇中心")
        ax.axhline(1.0, color="#4a5568", ls=":", lw=1)
        ax.axhline(2.0, color="#c53030", ls="--", lw=1)
        ax.set_ylim(0, ymax)
        ax.set_xlim(1, N_WEEKS)
        ax.set_title(f"簇 {c + 1}（n={int((labels == c).sum())}）\n{pattern_tags[c]}",
                     fontsize=9.5, color=col)
        ax.set_xlabel("逝世后周序", fontsize=8)
        if c == 0:
            ax.set_ylabel("周均浏览 / 生前基线（倍数）", fontsize=8.5)
        for i in np.where(labels == c)[0]:
            if atypical[i]:
                ax.annotate(meta.loc[i, "name_zh"], (weeks[-3], X[i, -3]),
                            xytext=(-36, 6), textcoords="offset points", fontsize=7,
                            color=col, arrowprops=dict(arrowstyle="->", color=col, lw=0.7))
    ax2 = fig.add_subplot(gs[1, :])
    kk = diag_df["k"].values
    ax2.plot(kk, diag_df["silhouette"], "o-", color="#2b6cb0", label="轮廓系数")
    ax2.plot(kk, diag_df["bootstrap_ari_mean"], "s-", color="#c53030", label="重采样 ARI 均值（200 次）")
    ax2.axvline(k, color="#718096", ls="--", lw=1, label=f"选定 K={k}")
    ax2.set_xticks(kk)
    ax2.set_xlabel("聚类数 K")
    ax2.set_ylabel("指标值")
    ax2.set_ylim(0, 1.02)
    ax2.legend(fontsize=8, ncol=3, loc="upper right")
    fig.suptitle(f"R03 逐周轨迹聚类与簇内差异（K={k}, seed={SEED}, 轮廓={best['silhouette']:.3f}, ARI={best['bootstrap_ari_mean']:.3f}）",
                 fontsize=14)
    fig.subplots_adjust(left=0.055, right=0.985, top=0.90, bottom=0.07)
    save_fig(fig, "R03")

    def _label(i):
        return meta.loc[i, "name_zh"] or meta.loc[i, "person_id"]

    non_typical = [_label(i) for i in np.where(atypical | (meta["small_cluster_lt3"] == 1))[0]]
    return {"k": k, "seed": SEED, "diag": diag, "n": len(meta),
            "atypical": [_label(i) for i in np.where(atypical)[0]],
            "non_typical": non_typical,
            "patterns": pattern_tags,
            "sizes": {f"簇{c + 1}": int((labels == c).sum()) for c in range(k)}}
