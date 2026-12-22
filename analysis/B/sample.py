"""复标样本构建、盲审清单与 S08 抽样关键词/排序方式分布。

抽样规则（seed=42，可复现）：
1. 科比 30 条 B 站作品全取（论点四的锚点样本）；
2. 比利·海灵顿、赵忠祥、吴孟达各全取 30 条，保证玩梗/复用两类不只来自一个人物；
3. 知识复用样本：张雪峰、左耳朵耗子（陈皓）按人物×平台分层随机各抽 15 条；
4. 致敬类样本：从 A、D 两位成员的致敬/周期条目中分层随机抽 20 条，缓解类别不平衡。
盲审清单另从上述样本按 40% 抽 60 条，隐藏原标签与检索词后交给 C。
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict

import matplotlib.pyplot as plt
import numpy as np

from common import (
    CLASSES, PALETTE, PLATFORM_ZH, B_DIR, SEED, TAB_DIR, ensure_dirs,
    initial_class, load_social, name_in_title, nickname_in_title, save_fig, write_csv,
)

# 科比 30 条按标题人工复标：玩梗=guichu 与抽象整活，复用=比赛/纪录片/混剪，致敬=明确缅怀，未知=现实新闻或无法判定
KOBE_OVERRIDE = {
    "BV14cUazkEf3": "玩梗",   # 科比吃大鸡棒疗愈（抽象整活）
    "BV1L61Jz2ESi": "玩梗",   # 奔跑吧牢大 一周年合集
    "BV1zmUWzME8R": "未知",   # 咖啡店现实风波，非记忆内容
    "BV1YRmSzvEqy": "复用", "BV1ujCCzYEUa": "复用", "BV1PFUtzoE5Q": "复用",
    "BV1dE411M7n1": "复用", "BV14Un16fEq6": "复用", "BV1JPUZziErY": "复用",
    "BV13RCXzbETh": "复用", "BV1erULzgEP9": "复用", "BV1e3mfzdE8p": "复用",
    "BV1ayULzME9K": "复用",
    "BV1TxmSzxEt6": "致敬",   # 赛场致敬混剪
}
MEME_HINTS = ("鬼畜", "整活", "抽象", "恶搞", "配音", "牢大", "哲学", "梗", "搞笑", "魔性", "生草")
REUSE_HINTS = ("教程", "教学", "解说", "纪录片", "混剪", "合集", "片段", "切片", "集锦",
               "回顾", "复盘", "讲解", "台词", "手书", "课程", "测评", "完整版", "名场面")
TRIBUTE_HINTS = ("致敬", "缅怀", "悼念", "纪念", "周年", "生日快乐", "忌日", "逝世", "去世",
                 "怀念", "追思", "追忆", "一路走好", "离世")


def relabel(row):
    """独立复标：以内容形态与标题语义为准，不读取 query_keyword 与 item_type 之外的初标字段。"""
    title = row["title"]
    if row["person_id"] == "kobe" and row["platform"] == "bilibili":
        if row["item_id"] in KOBE_OVERRIDE:
            return KOBE_OVERRIDE[row["item_id"]]
        if row["item_id"] in ("BV1A8sqzRE6i", "BV1K5EZ69Efs"):
            return ""
    if row["item_type"] == "ai_digital":
        return ""
    if any(h in title for h in TRIBUTE_HINTS):
        return "致敬"
    if row["item_type"] == "guichu":
        return "玩梗"
    if row["item_type"] == "clip_repost":
        return "复用"
    if any(h in title for h in MEME_HINTS):
        return "玩梗"
    if any(h in title for h in REUSE_HINTS):
        return "复用"
    if row["item_type"] in ("video", "post", "clip_repost"):
        return "复用"
    return ""


def build_sample(items):
    rng = random.Random(SEED)
    sample = []
    for pid in ("kobe", "billy_herrington", "zhao_zhongxiang", "ng_man_tat"):
        sample.extend([r for r in items if r["person_id"] == pid])
    for pid in ("zhang_xuefeng", "ref038"):
        pool = [r for r in items if r["person_id"] == pid and r["memory_dim"] in ("reuse", "tribute")]
        by_platform = defaultdict(list)
        for r in pool:
            by_platform[r["platform"]].append(r)
        picked = []
        per = 5
        for plat in sorted(by_platform):
            group = by_platform[plat][:]
            rng.shuffle(group)
            picked.extend(group[:per])
        sample.extend(picked[:15])
    pool = [r for r in items if r["collector"] in ("A", "D") and r["memory_dim"] in ("tribute", "ritual")]
    rng.shuffle(pool)
    sample.extend(pool[:20])
    seen, rows = set(), []
    for r in sample:
        key = (r["platform"], r["item_id"])
        if key in seen:
            continue
        seen.add(key)
        rows.append(r)
    return rows


def annotate(sample):
    labelled = []
    for i, r in enumerate(sample, 1):
        rel = relabel(r)
        labelled.append({
            "sample_id": f"B{i:03d}", "person_id": r["person_id"], "platform": r["platform"],
            "item_type": r["item_type"], "item_id": r["item_id"], "title": r["title"],
            "initial_class": initial_class(r),
            "initial_identity": r["identity_retention"],
            "relabel_class": rel,
            "name_in_title": int(name_in_title(r["person_id"], r["title"])),
            "nickname_in_title": int(nickname_in_title(r["person_id"], r["title"])),
            "source_url": r["source_url"],
        })
    return labelled


def build_s08(logs, source_rows=None):
    b_logs = [r for r in logs if r.get("collector") == "B"]
    if b_logs:
        logs = b_logs
    kw = Counter()
    sort_platform = defaultdict(Counter)
    for r in logs:
        for k in r["query_keyword"].split("|"):
            k = k.strip()
            if k:
                kw[k] += 1
        raw_mode = r.get("sort_mode", "").strip() or "未记录"
        modes = [m.strip() for m in raw_mode.split("/") if m.strip()] or ["未记录"]
        for mode in modes:
            sort_platform[r["platform"]][mode] += 1
    top = kw.most_common(15)
    rows = [{"rank": i, "query_keyword": k, "log_count": n} for i, (k, n) in enumerate(top, 1)]
    write_csv(TAB_DIR / "S08.csv", ["rank", "query_keyword", "log_count"], rows)

    fig, axes = plt.subplots(1, 3, figsize=(17.4, 5.4), gridspec_kw={"width_ratios": [1.2, 1, 1]})
    ax = axes[0]
    names = [k for k, _ in top][::-1]
    vals = [n for _, n in top][::-1]
    ax.barh(names, vals, color=PALETTE[0])
    ax.set_xlabel("出现该检索词的采样日志条数")
    ax.set_title("S08-a B 组采样检索词频次（Top 15）")
    for y, v in enumerate(vals):
        ax.text(v + 0.15, y, str(v), va="center", fontsize=8)

    ax = axes[1]
    platforms = ["bilibili", "weibo", "douyin"]
    modes = ["综合排序", "最多播放", "最新发布", "未记录"]
    bottoms = [0] * len(platforms)
    for mi, mode in enumerate(modes):
        vals = [sort_platform[p][mode] for p in platforms]
        if not any(vals):
            continue
        ax.bar([PLATFORM_ZH[p] for p in platforms], vals, bottom=bottoms,
               color=PALETTE[mi % len(PALETTE)], label=mode)
        bottoms = [b + v for b, v in zip(bottoms, vals)]
    ax.set_ylabel("采样日志条数")
    ax.set_title("S08-b B 组排序方式分布（按平台）")
    ax.legend(fontsize=8, frameon=False)

    ax = axes[2]
    if source_rows:
        pids = [r["person_id"] for r in source_rows]
        bottoms = np.zeros(len(pids))
        for key, color, label in (("existing", PALETTE[0], "精标已有"),
                                  ("bfs", PALETTE[2], "相关推荐 BFS"),
                                  ("search", PALETTE[3], "站内检索")):
            vals = np.array([r.get(key, 0) for r in source_rows])
            ax.bar(pids, vals, bottom=bottoms, color=color, label=label)
            bottoms += vals
        ax.set_ylabel("扩容视频数")
        ax.set_title("S08-c 扩容来源构成（按人物）")
        ax.legend(fontsize=8, frameon=False)
        plt.setp(ax.get_xticklabels(), rotation=40, ha="right", fontsize=7)
    else:
        ax.text(0.5, 0.5, "未生成扩容数据", ha="center")
        ax.axis("off")
    save_fig(fig, "S08")
    return {"keywords": len(kw), "top": top[:5], "logs": len(logs)}


def main():
    ensure_dirs()
    items, topics, roster, logs = load_social()
    sample = build_sample(items)
    labelled = annotate(sample)
    fields = ["sample_id", "person_id", "platform", "item_type", "item_id", "title",
              "initial_class", "initial_identity", "relabel_class", "name_in_title",
              "nickname_in_title", "source_url"]
    write_csv(TAB_DIR / "sample_B.csv", fields, labelled)

    usable = [r for r in labelled if r["relabel_class"] in CLASSES]
    rng = random.Random(SEED)
    blind = rng.sample(usable, min(60, len(usable)))
    blind_rows = [{
        "sample_id": r["sample_id"], "platform": r["platform"], "item_id": r["item_id"],
        "title": r["title"], "judge_class": "", "judge_name_visible": "",
        "judge_identity": "", "coder": "", "note": "",
    } for r in sorted(blind, key=lambda x: x["sample_id"])]
    write_csv(TAB_DIR / "blind_for_C.csv",
              ["sample_id", "platform", "item_id", "title", "judge_class",
               "judge_name_visible", "judge_identity", "coder", "note"], blind_rows)

    s08 = build_s08(logs)
    print("sample", len(labelled), "usable", len(usable),
          Counter(r["relabel_class"] for r in labelled),
          "blind", len(blind_rows), "S08", s08["keywords"])


if __name__ == "__main__":
    main()
