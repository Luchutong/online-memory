"""R08 TF-IDF + 逻辑回归的内容三分类（致敬/复用/玩梗）与误差诊断。

- 标签为 analysis/B/tables/sample_B.csv 中的独立复标 relabel_class；
- 分组交叉验证：同一人物、近重复作品放在同一折（char 3-gram Jaccard>0.7 合并为近重复簇）；
- 词表只在训练折拟合（Pipeline 内），报告宏平均 F1、各类样本数与混淆矩阵；
- 消融：把姓名与绰号统一替换为占位符后复跑，观察姓名词贡献。
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (classification_report, confusion_matrix, f1_score)
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline

from common import CLASSES, PALETTE, SEED, TAB_DIR, ensure_dirs, name_tokens, read_csv, save_fig, write_csv

N_SPLITS = 5


def _grams(text, n=3):
    text = re.sub(r"\s+", "", text)
    return {text[i:i + n] for i in range(max(0, len(text) - n + 1))}


def group_keys(rows):
    """人物 + 近重复作品簇，作为分组交叉验证的组。"""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    grams = [_grams(r["title"]) for r in rows]
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if rows[i]["person_id"] != rows[j]["person_id"]:
                continue
            a, b = grams[i], grams[j]
            if not a or not b:
                continue
            if len(a & b) / len(a | b) > 0.7:
                union(i, j)
    clusters = {}
    keys = []
    for i, r in enumerate(rows):
        root = find(i)
        cid = clusters.setdefault(root, len(clusters))
        keys.append(f"{r['person_id']}#{cid}")
    return keys


def build_pipeline():
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char", ngram_range=(2, 3), min_df=1,
                                  sublinear_tf=True, max_features=20000)),
        ("lr", LogisticRegression(max_iter=2000, alpha=1.0, class_weight="balanced",
                                  random_state=SEED)),
    ])


def mask_names(title, pid):
    out = title
    for token in sorted(name_tokens(pid), key=len, reverse=True):
        out = re.sub(re.escape(token), "姓名", out, flags=re.IGNORECASE)
    return out


def run_cv(texts, y, groups):
    pipe = build_pipeline()
    cv = GroupKFold(n_splits=N_SPLITS)
    proba = cross_val_predict(pipe, texts, y, groups=groups, cv=cv, method="predict_proba")
    pred = cross_val_predict(pipe, texts, y, groups=groups, cv=cv, method="predict")
    return pred, proba, cv


def build_r08(labelled, year_rows=None):
    rows = [r for r in labelled if r["relabel_class"] in CLASSES]
    texts = [r["title"] for r in rows]
    y = np.array([r["relabel_class"] for r in rows])
    groups = group_keys(rows)

    pred, proba, cv = run_cv(texts, y, groups)
    f1_macro = f1_score(y, pred, average="macro", labels=list(CLASSES))
    acc = float((pred == y).mean())
    report = classification_report(y, pred, labels=list(CLASSES), output_dict=True, zero_division=0)
    cm = confusion_matrix(y, pred, labels=list(CLASSES))

    masked = [mask_names(r["title"], r["person_id"]) for r in rows]
    pred_m, _, _ = run_cv(masked, y, groups)
    f1_masked = f1_score(y, pred_m, average="macro", labels=list(CLASSES))

    # 误判例：取预测置信度最高的错误样本
    classes = list(CLASSES)
    idx = np.arange(len(rows))
    errors = []
    for i in idx:
        if pred[i] != y[i]:
            p = proba[i][classes.index(pred[i])]
            errors.append((float(p), i))
    errors.sort(reverse=True)
    ex_rows = []
    for p, i in errors[:8]:
        ex_rows.append({
            "sample_id": rows[i]["sample_id"], "person_id": rows[i]["person_id"],
            "title": rows[i]["title"], "gold": y[i], "pred": pred[i],
            "confidence": round(p, 3),
        })
    write_csv(TAB_DIR / "R08_examples.csv",
              ["sample_id", "person_id", "title", "gold", "pred", "confidence"], ex_rows)

    per_class = []
    for c in classes:
        m = report[c]
        per_class.append({"class": c, "precision": round(m["precision"], 4),
                          "recall": round(m["recall"], 4), "f1": round(m["f1-score"], 4),
                          "support": int(m["support"])})
    # 混淆矩阵底表并入每类指标，便于 D 引用
    cm_rows = []
    for i, c in enumerate(classes):
        row = {"gold": c}
        for j, c2 in enumerate(classes):
            row[f"pred_{c2}"] = int(cm[i][j])
        cm_rows.append(row)
    write_csv(TAB_DIR / "R08.csv",
              ["class", "precision", "recall", "f1", "support"], per_class)
    write_csv(TAB_DIR / "R08_confusion.csv",
              ["gold", *[f"pred_{c}" for c in classes]], cm_rows)

    fig = plt.figure(figsize=(15.6, 5.0))
    ax = fig.add_subplot(1, 3, 1)
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(classes)), [f"预测 {c}" for c in classes])
    ax.set_yticks(range(len(classes)), [f"实际 {c}" for c in classes])
    for i in range(len(classes)):
        for j in range(len(classes)):
            ax.text(j, i, str(cm[i][j]), ha="center", va="center", fontsize=12,
                    color="white" if cm[i, j] > cm.max() * 0.6 else "#1a202c")
    ax.set_title(f"R08-a 五折分组交叉验证混淆矩阵\n宏平均 F1={f1_macro:.3f}，准确率={acc:.3f}"
                 f"（掩去姓名后 F1={f1_masked:.3f}）", fontsize=10)
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.7)

    ax = fig.add_subplot(1, 3, 2)
    ax.axis("off")
    lines = ["R08-b 置信度最高的误判例", ""]
    for r in ex_rows[:6]:
        lines.append(f"{r['sample_id']} {r['person_id']}")
        lines.append(f"  标题：{r['title'][:30]}")
        lines.append(f"  复标 {r['gold']} → 预测 {r['pred']}（{r['confidence']:.2f}）")
    ax.text(0.01, 0.98, "\n".join(lines), va="top", ha="left", fontsize=8.6)
    ax3 = fig.add_subplot(1, 3, 3)
    if year_rows:
        years = [int(r["year"]) for r in year_rows]
        bottoms = np.zeros(len(years))
        for ci, cls in enumerate(CLASSES):
            vals = np.array([r[f"{cls}_share"] for r in year_rows])
            ax3.bar(years, vals, bottom=bottoms, color=PALETTE[ci * 2], label=cls, width=0.72)
            bottoms += vals
        ax3.set_ylabel("自动预测占比（%）")
        ax3.set_title("R08-c 扩容标题的自动预测分布（按发布年）", fontsize=9)
        ax3.set_xticks([y for y in years if y % 2 == 0 or y == years[-1]])
        ax3.legend(frameon=False, fontsize=7.5, ncol=3, loc="lower center",
                   bbox_to_anchor=(0.5, -0.22))
        plt.setp(ax3.get_xticklabels(), fontsize=8)
    else:
        ax3.text(0.5, 0.5, "未生成扩容预测", ha="center")
        ax3.axis("off")
    save_fig(fig, "R08")

    return {
        "n": len(rows), "classes": {str(k): int(v) for k, v in Counter(y).items()},
        "folds": cv.get_n_splits(),
        "macro_f1": round(float(f1_macro), 4), "accuracy": round(acc, 4),
        "macro_f1_masked": round(float(f1_masked), 4),
        "delta": round(float(f1_macro - f1_masked), 4),
        "per_class": per_class, "cm": cm.tolist(),
    }


def main():
    ensure_dirs()
    print(build_r08(read_csv(TAB_DIR / "sample_B.csv")))


if __name__ == "__main__":
    main()
