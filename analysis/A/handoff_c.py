"""给 C 核对首周特征，并独立复跑 C 的留出评估（岭回归 / 随机森林 / 中位数基线）。"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import (
    SEED, TAB_DIR, baseline_median, death_date, screen_cohort, window_days,
)


def build_first_week_handoff(people, roster, views):
    """按 C 的三窗口口径（−56..−8、0..6、31..90）生成逐人首周特征核对表。"""
    screen = {r["person_id"]: r for r in screen_cohort(people, roster, views)}
    rows = []
    for pid, v in sorted(views.items()):
        if pid not in people or people[pid]["date_check"] != "matched":
            continue
        d0 = death_date(people, pid)
        pre = window_days(d0, -56, -8)
        fw = window_days(d0, 0, 6)
        tgt = window_days(d0, 31, 90)
        if not all(d in v for d in pre + fw + tgt):
            continue
        pre_vals = np.array([v[d] for d in pre], dtype=float)
        fw_vals = np.array([v[d] for d in fw], dtype=float)
        tgt_vals = np.array([v[d] for d in tgt], dtype=float)
        base = float(np.median(pre_vals))
        rows.append({
            "person_id": pid,
            "name_zh": roster.get(pid, {}).get("name_zh", ""),
            "core": int(pid in roster),
            "death_date": d0.isoformat(),
            "baseline": round(base, 2),
            "pre_mean": round(float(pre_vals.mean()), 2),
            "pre_sd": round(float(pre_vals.std(ddof=1)), 2),
            "pre_last14_mean": round(float(pre_vals[-14:].mean()), 2),
            "first_week_mean": round(float(fw_vals.mean()), 2),
            "first_week_max": round(float(fw_vals.max()), 2),
            "first_week_ratio": "" if base == 0 else round(float(fw_vals.mean() / base), 4),
            "target_31_90_mean": round(float(tgt_vals.mean()), 2),
            "a_full_window": int(pid in screen and screen[pid]["eligible"]),
        })
    df = pd.DataFrame(rows)
    df.to_csv(TAB_DIR / "first_week_handoff_C.csv", index=False, encoding="utf-8-sig")
    return df


def rerun_holdout_c(df: pd.DataFrame):
    """固定留出划分，复跑 C 的留出评估；预处理与调参限于训练折。"""
    feats = ["baseline", "pre_mean", "pre_sd", "pre_last14_mean",
             "first_week_mean", "first_week_max"]
    X = df[feats].values.astype(float)
    y = df["target_31_90_mean"].values.astype(float)
    rng = np.random.default_rng(SEED)
    perm = rng.permutation(len(df))
    n_test = max(1, round(len(df) * 0.25))
    test_idx = np.sort(perm[:n_test])
    train_idx = np.sort(perm[n_test:])
    X_tr, y_tr = X[train_idx], y[train_idx]
    X_te, y_te = X[test_idx], y[test_idx]

    models = {
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=10.0, random_state=SEED)),
        "random_forest": RandomForestRegressor(n_estimators=300, random_state=SEED, n_jobs=1),
    }
    preds = {}
    for name, mdl in models.items():
        mdl.fit(X_tr, y_tr)
        preds[name] = mdl.predict(X_te)
    med = float(np.median(y_tr))
    preds["train_median"] = np.full_like(y_te, med)

    out = df.iloc[test_idx][["person_id", "name_zh", "core", "death_date", "baseline",
                             "first_week_mean", "target_31_90_mean"]].copy().reset_index(drop=True)
    for name, p in preds.items():
        out[f"pred_{name}"] = np.round(p, 2)
        out[f"abs_error_{name}"] = np.round(np.abs(p - y_te), 2)
    out["split"] = "holdout"
    out.to_csv(TAB_DIR / "holdout_rerun_C.csv", index=False, encoding="utf-8-sig")

    summary = [{"model": name, "holdout_n": len(y_te),
                "MAE": round(float(mean_absolute_error(y_te, p)), 2),
                "train_median_baseline": round(med, 2)}
               for name, p in preds.items()]
    pd.DataFrame(summary).to_csv(TAB_DIR / "holdout_summary_C.csv", index=False, encoding="utf-8-sig")
    return {"holdout_n": len(y_te), "eligible_n": len(df), "summary": summary}
