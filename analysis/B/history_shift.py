"""历史弹幕快照的跨年语义拐点（任务二）。

输入（由 scripts/harvest_bilibili_history_danmaku.py --parse-only 生成，均不含用户 UID）：
- data/clean/bilibili_history_danmaku_B.csv.gz
- data/clean/bilibili_history_coverage_B.csv
- docs/expansion_tasks/history_targets_B.csv

口径：每条视频按离世/周年节点取多次快照，每次快照返回该日之前最近的一段弹幕
（受分片上限约束，约 300–1,000 条），因此比较的是“各节点近端话语”而非全量累计。
词表沿用 large_scale.py 的身份/致敬、哀悼、AI 词，并为本组新增人物补充符号词。
"""
from __future__ import annotations

import csv
import gzip
from collections import Counter, defaultdict
from pathlib import Path

from common import FIG_DIR, ROOT, TAB_DIR, plt, save_fig, write_csv
from large_scale import AI_TOKENS, GRIEF_TOKENS, IDENTITY_TOKENS, SYMBOL_TOKENS

HIST_GZ = ROOT / "data/clean/bilibili_history_danmaku_B.csv.gz"
COVERAGE = ROOT / "data/clean/bilibili_history_coverage_B.csv"

# 本组历史弹幕涉及的李玟、墨茶在 large_scale.py 的通用词表里没有条目，这里补齐。
EXTRA_SYMBOL = {
    "coco_lee": ("滴答滴", "365天", "月光爱人", "刀马旦", "想你的365天"),
    "mocha_official": ("草莓", "泡面", "冬至"),
}
EXTRA_IDENTITY = {
    "coco_lee": ("李玟", "coco", "玟", "天后", "国际歌"),
    "mocha_official": ("墨茶", "茶哥", "墨茶official"),
}
PERSON_ZH = {
    "kobe": "科比", "billy_herrington": "比利·海灵顿",
    "coco_lee": "李玟", "mocha_official": "墨茶",
}
SERIES = (("identity_only", "本名/作品记忆词", "#2b6cb0"),
          ("grief", "哀悼词", "#2f855a"),
          ("symbol", "符号玩梗词", "#c53030"),
          ("ai", "AI 伦理词", "#b7791f"))


def symbols(pid):
    return tuple(SYMBOL_TOKENS.get(pid, ())) + EXTRA_SYMBOL.get(pid, ())


def identities(pid):
    return tuple(IDENTITY_TOKENS.get(pid, ())) + EXTRA_IDENTITY.get(pid, ())


def load_history():
    if not HIST_GZ.exists():
        return []
    rows = []
    with gzip.open(HIST_GZ, "rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r["text"] = (r.get("text") or "").lower()
            rows.append(r)
    return rows


def aggregate(rows):
    totals = Counter()
    hits = defaultdict(Counter)
    for r in rows:
        key = (r["person_id"], r["snapshot_date"])
        totals[key] += 1
        text = r["text"]
        if any(t.lower() in text for t in symbols(r["person_id"])):
            hits[key]["symbol"] += 1
        idents = identities(r["person_id"])
        if any(t.lower() in text for t in idents):
            hits[key]["identity"] += 1
        # 身份词表里的 rip/一路走好/致敬/想念 与哀悼词重叠，单独再算一条“去掉哀悼词的本名/作品记忆词”
        pure = tuple(t for t in idents if t.lower() not in GRIEF_TOKENS)
        if pure and any(t.lower() in text for t in pure):
            hits[key]["identity_only"] += 1
        if any(t in text for t in GRIEF_TOKENS):
            hits[key]["grief"] += 1
        if any(t in text for t in AI_TOKENS):
            hits[key]["ai"] += 1
    out = []
    for key in sorted(totals):
        n = totals[key]
        c = hits[key]
        row = {"person_id": key[0], "snapshot_date": key[1], "danmaku": n}
        for k in ("identity", "identity_only", "grief", "symbol", "ai"):
            row[k] = c[k]
            row[f"{k}_share"] = round(100 * c[k] / n, 2)
        out.append(row)
    return out


def emergent_terms(rows, per_snapshot=4):
    """各人物在最后一次快照里明显增多、最早快照里几乎没有的符号词，作为拐点佐证。"""
    order = sorted({r["snapshot_date"] for r in rows})
    first, last = defaultdict(Counter), defaultdict(Counter)
    for r in rows:
        if r["snapshot_date"] == order[0]:
            bucket = first
        elif r["snapshot_date"] == order[-1]:
            bucket = last
        else:
            continue
        for t in symbols(r["person_id"]):
            if t.lower() in r["text"]:
                bucket[r["person_id"]][t] += 1
    out = {}
    for pid, cnt in last.items():
        base = first.get(pid, Counter())
        new = [(t, c) for t, c in cnt.most_common() if c >= 3 and c > base.get(t, 0) * 2]
        out[pid] = [t for t, _ in new[:per_snapshot]]
    return out


def build_r11():
    from common import ensure_dirs
    ensure_dirs()
    rows = load_history()
    if not rows:
        return {"n": 0, "snapshots": 0, "people": 0, "rows": [], "shifts": []}

    per = aggregate(rows)
    write_csv(TAB_DIR / "R11_history.csv",
              ["person_id", "snapshot_date", "danmaku", "identity", "identity_only", "grief",
               "symbol", "ai", "identity_share", "identity_only_share", "grief_share",
               "symbol_share", "ai_share"], per)

    shifts = []
    for pid in sorted({r["person_id"] for r in per}):
        seq = [r for r in per if r["person_id"] == pid]
        seq.sort(key=lambda r: r["snapshot_date"])
        first, last = seq[0], seq[-1]
        peak = max(seq, key=lambda r: r["symbol_share"])
        shifts.append({
            "person_id": pid, "snapshots": len(seq), "danmaku": sum(r["danmaku"] for r in seq),
            "first_date": first["snapshot_date"], "last_date": last["snapshot_date"],
            "identity_share_first": first["identity_share"], "identity_share_last": last["identity_share"],
            "identity_only_share_first": first["identity_only_share"],
            "identity_only_share_last": last["identity_only_share"],
            "grief_share_first": first["grief_share"], "grief_share_last": last["grief_share"],
            "symbol_share_first": first["symbol_share"], "symbol_share_last": last["symbol_share"],
            "symbol_peak_date": peak["snapshot_date"], "symbol_peak_share": peak["symbol_share"],
            "delta_symbol": round(last["symbol_share"] - first["symbol_share"], 2),
            "delta_grief": round(last["grief_share"] - first["grief_share"], 2),
        })
    write_csv(TAB_DIR / "R11_shift.csv", list(shifts[0].keys()), shifts)

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 7.2))
    for ax, pid in zip(axes.ravel(), sorted({r["person_id"] for r in per})):
        seq = sorted([r for r in per if r["person_id"] == pid], key=lambda r: r["snapshot_date"])
        x = list(range(len(seq)))
        labels = [r["snapshot_date"][2:7] for r in seq]
        for key, zh, color in SERIES:
            ax.plot(x, [r[f"{key}_share"] for r in seq], marker="o", ms=4, lw=1.7,
                    color=color, label=zh)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=0, fontsize=8)
        ax.set_title(f"{PERSON_ZH.get(pid, pid)}（快照 {len(seq)} 次，弹幕 "
                     f"{sum(r['danmaku'] for r in seq):,} 条）", fontsize=10)
        ax.set_ylabel("占该快照弹幕的比例（%）", fontsize=9)
        ax.set_ylim(bottom=0)
    handles, labels_ = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels_, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.suptitle("历史弹幕跨年语义拐点：各周年快照内身份/哀悼/玩梗词占比", fontsize=12)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    save_fig(fig, "R11")

    return {"n": len(rows), "snapshots": len({r["snapshot_date"] for r in per}),
            "people": len({r["person_id"] for r in per}), "rows": per, "shifts": shifts,
            "emergent": emergent_terms(rows)}


if __name__ == "__main__":
    import json
    res = build_r11()
    print(json.dumps({k: v for k, v in res.items() if k != "rows"},
                     ensure_ascii=False, indent=1, default=str))
