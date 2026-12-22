"""R07 姓名显现与独立身份复标对照，并给出初标—复标的内部一致性（Cohen's κ）。

注意：本文件的一致性不是跨标注者 κ。跨标注者复核清单见 tables/blind_for_C.csv，
待 C 返回 judge_* 列后，用同一函数计算两个人的 κ 并回填 results.csv。
"""
from __future__ import annotations

from collections import Counter, defaultdict

import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import cohen_kappa_score

from common import (
    CLASSES, PALETTE, TAB_DIR, ensure_dirs, name_in_title, nickname_in_title,
    read_csv, save_fig, write_csv,
)


def relabel_identity(row):
    cls = row["relabel_class"]
    named = int(row["name_in_title"]) == 1
    nicked = int(row["nickname_in_title"]) == 1
    if cls == "玩梗":
        return "medium" if named else "low"
    if cls in ("致敬", "复用"):
        return "high" if named else "medium"
    return ""


def build_r07(labelled, yearly=None):
    rows = []
    for r in labelled:
        if r["relabel_class"] not in CLASSES:
            continue
        ri = relabel_identity(r)
        rows.append({
            "sample_id": r["sample_id"], "person_id": r["person_id"],
            "initial_class": r["initial_class"],
            "class": r["relabel_class"], "name_in_title": r["name_in_title"],
            "nickname_in_title": r["nickname_in_title"],
            "initial_identity": r["initial_identity"], "relabel_identity": ri,
            "changed": int(ri != r["initial_identity"]),
        })
    write_csv(TAB_DIR / "R07.csv",
              ["sample_id", "person_id", "initial_class", "class", "name_in_title",
               "nickname_in_title", "initial_identity", "relabel_identity", "changed"], rows)

    # 初标 vs 复标的类别一致性
    gold = [r["initial_class"] for r in rows]
    pred = [r["class"] for r in rows]
    kappa = cohen_kappa_score(gold, pred, labels=list(CLASSES))
    agreement = sum(g == p for g, p in zip(gold, pred)) / len(rows)

    # 科比 30 条锚点：玩梗与非玩梗的姓名显现
    kobe = [r for r in labelled if r["person_id"] == "kobe" and r["platform"] == "bilibili"]
    meme_k = [r for r in kobe if r["item_id"] in _kobe_meme_ids(kobe)]
    other_k = [r for r in kobe if r not in meme_k]

    def rate(group, key="name"):
        if not group:
            return 0, 0
        n = sum(1 for r in group if int(r["name_in_title"] if key == "name" else r["nickname_in_title"]) == 1)
        return n, len(group)

    # 初标身份 × 复标身份的流向
    flow = Counter((r["initial_identity"], r["relabel_identity"]) for r in rows)
    labels = ["high", "medium", "low"]
    matrix = np.array([[flow[(a, b)] for b in labels] for a in labels])

    fig, axes = plt.subplots(2, 2, figsize=(14.2, 9.0))
    ax = axes[0][0]
    groups = ["科比 30 条·玩梗", "科比 30 条·其余", "全样本·玩梗", "全样本·致敬/复用"]
    vals = [rate(meme_k), rate(other_k),
            rate([r for r in rows if r["class"] == "玩梗"]),
            rate([r for r in rows if r["class"] in ("致敬", "复用")])]
    names = [f"{n}/{d}" for n, d in vals]
    pct = [100 * n / d if d else 0 for n, d in vals]
    bars = ax.bar(groups, pct, color=[PALETTE[1], PALETTE[0], PALETTE[1], PALETTE[0]])
    for b, t in zip(bars, names):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, t, ha="center", fontsize=8)
    ax.set_ylim(0, 112)
    ax.set_ylabel("标题直接出现姓名的比例（%）")
    ax.set_title("R07-a 姓名显现率：玩梗 vs 其余")
    plt.setp(ax.get_xticklabels(), rotation=18, ha="right", fontsize=8)

    ax = axes[0][1]
    im = ax.imshow(matrix, cmap="Oranges")
    ax.set_xticks(range(3), [f"复标 {l}" for l in labels])
    ax.set_yticks(range(3), [f"初标 {l}" for l in labels])
    for i in range(3):
        for j in range(3):
            ax.text(j, i, str(matrix[i, j]), ha="center", va="center", fontsize=11,
                    color="white" if matrix[i, j] > matrix.max() * 0.6 else "#1a202c")
    ax.set_title(f"R07-b 身份保留度：初标 → 复标\n一致率 {agreement:.1%}，κ={kappa:.3f}（初标—复标）")
    ax.grid(False)

    ax = axes[1][0]
    x = np.arange(3)
    for i, cls in enumerate(("玩梗", "复用", "致敬")):
        sub = [r for r in rows if r["class"] == cls]
        n_name = sum(int(r["name_in_title"]) for r in sub)
        n_nick = sum(int(r["nickname_in_title"]) and not int(r["name_in_title"]) for r in sub)
        n_none = len(sub) - n_name - n_nick
        ax.bar(x[i], n_name, color=PALETTE[0], label="姓名" if i == 0 else None)
        ax.bar(x[i], n_nick, bottom=n_name, color=PALETTE[3], label="仅绰号/作品" if i == 0 else None)
        ax.bar(x[i], n_none, bottom=n_name + n_nick, color="#cbd5e0", label="均无" if i == 0 else None)
        ax.text(x[i], len(sub) + 0.6, f"n={len(sub)}", ha="center", fontsize=8)
    ax.set_xticks(x, ["玩梗", "复用", "致敬"])
    ax.set_ylabel("条数")
    ax.set_title("R07-c 复标类别内的指代线索构成")
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1][1]
    if yearly:
        persons = ["kobe", "billy_herrington", "zhao_zhongxiang"]
        colors = {persons[0]: PALETTE[0], persons[1]: PALETTE[2], persons[2]: PALETTE[3]}
        for pid in persons:
            sub = [r for r in yearly if r["person_id"] == pid and int(r["danmaku"]) >= 200]
            if not sub:
                continue
            sub.sort(key=lambda r: int(r["year"]))
            years = [int(r["year"]) for r in sub]
            ax.plot(years, [float(r["symbol_share"]) for r in sub], marker="o", ms=3,
                    color=colors[pid], label=f"{pid} 符号玩梗词")
            ax.plot(years, [float(r["identity_share"]) for r in sub], marker="s", ms=3,
                    linestyle="--", color=colors[pid], alpha=0.65, label=f"{pid} 身份/致敬词")
        all_years = sorted({int(r["year"]) for r in yearly if int(r["danmaku"]) >= 200})
        if all_years:
            ax.set_xticks(list(range(2011, 2027, 3)))
            ax.set_xlim(min(all_years) - 0.6, max(all_years) + 0.6)
            ax.set_ylim(0, max(20.5, ax.get_ylim()[1]))
        ax.set_ylabel("弹幕提及占比（%）")
        ax.set_title("R07-d 弹幕年度演化：符号玩梗词 vs 身份/致敬词")
        ax.legend(fontsize=6.4, ncol=3, frameon=False, loc="upper center",
                  bbox_to_anchor=(0.5, -0.12))
        plt.setp(ax.get_xticklabels(), fontsize=8)
    else:
        ax.text(0.5, 0.5, "未生成弹幕数据", ha="center")
        ax.axis("off")
    save_fig(fig, "R07")

    return {
        "n": len(rows), "kappa": round(kappa, 4), "agreement": round(agreement, 4),
        "kobe_meme": rate(meme_k), "kobe_other": rate(other_k),
        "flow": {"|".join(k): v for k, v in flow.items()},
        "changed": sum(r["changed"] for r in rows),
    }


def _kobe_meme_ids(kobe):
    labels = {r["sample_id"]: r["relabel_class"] for r in kobe}
    return {r["item_id"] for r in kobe if labels.get(r["sample_id"]) == "玩梗"}


def main():
    ensure_dirs()
    labelled = read_csv(TAB_DIR / "sample_B.csv")
    print(build_r07(labelled))


if __name__ == "__main__":
    main()
