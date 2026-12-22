"""B 站扩容视频与弹幕大样本分析（S02/S03/S06/S08/R07/R08 的扩容口径）。

输入（由 scripts/expand_bilibili_videos.py 与 scripts/harvest_bilibili_danmaku.py 生成，均不含用户 UID）：
- data/clean/bilibili_videos_B.csv
- data/clean/bilibili_expansion_log_B.csv
- data/clean/bilibili_danmaku_B.csv.gz
- data/clean/bilibili_danmaku_summary_B.csv
"""
from __future__ import annotations

import csv
import gzip
from collections import Counter, defaultdict
from pathlib import Path

from common import CLASSES, ROOT, TAB_DIR, read_csv, write_csv

VIDEO_CSV = ROOT / "data/clean/bilibili_videos_B.csv"
LOG_CSV = ROOT / "data/clean/bilibili_expansion_log_B.csv"
DM_GZ = ROOT / "data/clean/bilibili_danmaku_B.csv.gz"
DM_SUM = ROOT / "data/clean/bilibili_danmaku_summary_B.csv"

SYMBOL_TOKENS = {
    "kobe": ("牢大", "曼巴", "孩子", "冰红茶", "抽象", "小曲", "坤坤"),
    "billy_herrington": ("哲学", "森之妖精", "比利王", "兄贵", "弱子", "木吉"),
    "zhao_zhongxiang": ("配音", "春天到了", "动物世界", "声音", "男低音"),
}
IDENTITY_TOKENS = {
    "kobe": ("科比", "布莱恩特", "24号", "24", "8号", "青春", "rip", "一路走好", "致敬", "想念"),
    "billy_herrington": ("比利", "海灵顿", "rip", "一路走好", "青春", "致敬", "想念"),
    "zhao_zhongxiang": ("赵忠祥", "rip", "一路走好", "青春", "致敬", "怀念"),
}
GRIEF_TOKENS = ("安息", "rip", "一路走好", "想念", "怀念", "泪目", "破防", "想你", "纪念", "悼念")
AI_TOKENS = ("ai", "复活", "合成", "侵权", "伦理", "授权", "ai复活", "生成")


def exists():
    return VIDEO_CSV.exists()


def load_expanded():
    return read_csv(VIDEO_CSV) if VIDEO_CSV.exists() else []


def predict_titles(labelled, expanded):
    """用精标样本训练 TF-IDF+LR，并预测扩容标题；返回 (预测行, 指标)。"""
    import numpy as np
    from sklearn.metrics import f1_score
    from sklearn.model_selection import GroupKFold, cross_val_predict

    from classify import build_pipeline, group_keys

    train = [r for r in labelled if r["relabel_class"] in CLASSES]
    texts = [r["title"] for r in train]
    y = np.array([r["relabel_class"] for r in train])
    groups = group_keys(train)
    pipe = build_pipeline()
    pred_cv = cross_val_predict(pipe, texts, y, groups=groups, cv=GroupKFold(n_splits=5),
                                method="predict")
    macro_f1 = float(f1_score(y, pred_cv, average="macro", labels=list(CLASSES)))
    pipe.fit(texts, y)

    if not expanded:
        return [], {"macro_f1": round(macro_f1, 4), "n": 0}
    ex_texts = [r["title"] for r in expanded]
    pred = pipe.predict(ex_texts)
    proba = pipe.predict_proba(ex_texts)
    classes = list(pipe.classes_)
    rows = []
    for r, p, pr in zip(expanded, pred, proba):
        rows.append({
            "person_id": r["person_id"], "bvid": r["bvid"], "publish_date": r["publish_date"],
            "year": (r["publish_date"] or "")[:4], "title": r["title"],
            "pred_class": str(p), "confidence": round(float(max(pr)), 3),
            "discovery_source": r.get("discovery_source", ""),
        })
    return rows, {"macro_f1": round(macro_f1, 4), "n": len(rows),
                  "classes": classes}


def summarise_predictions(pred_rows):
    per_person = defaultdict(Counter)
    per_year = defaultdict(Counter)
    for r in pred_rows:
        per_person[r["person_id"]][r["pred_class"]] += 1
        per_year[r["year"]][r["pred_class"]] += 1
    rows_out = []
    for pid, c in sorted(per_person.items(), key=lambda kv: -sum(kv[1].values())):
        total = sum(c.values())
        row = {"person_id": pid, "total": total}
        for cls in CLASSES:
            row[cls] = c[cls]
            row[f"{cls}_share"] = round(100 * c[cls] / total, 2)
        rows_out.append(row)
    write_csv(TAB_DIR / "R08_expanded.csv",
              ["person_id", "total", *CLASSES, *[f"{c}_share" for c in CLASSES]], rows_out)

    year_rows = []
    for year, c in sorted(per_year.items()):
        total = sum(c.values())
        if int(year or 0) < 2010:
            continue
        row = {"year": year, "total": total}
        for cls in CLASSES:
            row[cls] = c[cls]
            row[f"{cls}_share"] = round(100 * c[cls] / total, 2)
        year_rows.append(row)
    write_csv(TAB_DIR / "R08_expanded_year.csv",
              ["year", "total", *CLASSES, *[f"{c}_share" for c in CLASSES]], year_rows)
    return rows_out, year_rows


def danmaku_yearly():
    """按人物×发送年份统计符号玩梗词与身份/致敬词的条数与占比（只读脱敏后的 gz）。"""
    if not DM_GZ.exists():
        return []
    hits = defaultdict(Counter)
    totals = Counter()
    with gzip.open(DM_GZ, "rt", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            pid = r["person_id"]
            year = (r["send_date"] or "")[:4]
            if not year.isdigit() or int(year) < 2010:
                continue
            totals[(pid, year)] += 1
            text = (r["text"] or "").lower()
            if any(t.lower() in text for t in SYMBOL_TOKENS.get(pid, ())):
                hits[(pid, year)]["symbol"] += 1
            if any(t.lower() in text for t in IDENTITY_TOKENS.get(pid, ())):
                hits[(pid, year)]["identity"] += 1
            if any(t in text for t in GRIEF_TOKENS):
                hits[(pid, year)]["grief"] += 1
            if any(t in text for t in AI_TOKENS):
                hits[(pid, year)]["ai"] += 1
    rows = []
    for (pid, year), total in sorted(totals.items()):
        c = hits[(pid, year)]
        rows.append({
            "person_id": pid, "year": year, "danmaku": total,
            "symbol": c["symbol"], "identity": c["identity"],
            "symbol_share": round(100 * c["symbol"] / total, 3),
            "identity_share": round(100 * c["identity"] / total, 3),
            "grief_share": round(100 * c["grief"] / total, 3),
            "ai_share": round(100 * c["ai"] / total, 3),
        })
    write_csv(TAB_DIR / "R07_danmaku.csv",
              ["person_id", "year", "danmaku", "symbol", "identity", "symbol_share",
               "identity_share", "grief_share", "ai_share"], rows)
    return rows


def source_mix(expanded):
    c = defaultdict(Counter)
    for r in expanded:
        src = (r.get("discovery_source") or "").split("_")[0] or "unknown"
        c[r["person_id"]][src] += 1
    rows = []
    for pid, cnt in c.items():
        row = {"person_id": pid, "total": sum(cnt.values())}
        for k in ("existing", "bfs", "search", "unknown"):
            row[k] = cnt.get(k, 0)
        rows.append(row)
    write_csv(TAB_DIR / "S08_bfs.csv", ["person_id", "total", "existing", "bfs", "search", "unknown"], rows)
    return rows


def danmaku_totals():
    if not DM_SUM.exists():
        return 0
    rows = read_csv(DM_SUM)
    return sum(int(r.get("total_fetched_danmaku") or 0) for r in rows)


def main():
    from common import ensure_dirs
    ensure_dirs()
    expanded = load_expanded()
    print("expanded", len(expanded), "danmaku", danmaku_totals())


if __name__ == "__main__":
    main()
