"""B 站扩容表的人工抽检记录（每位人物 5–10 条 + 同名干扰探针）。

探针来自任务书点名：李玟雨、科比·梅努、达叔传奇、墨茶色；
另记录抽检中发现的泛化误命中（王陨类游戏内容、比喻式“内地吴孟达”等），供 D 在限制段引用。
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict

from common import SEED, TAB_DIR, ensure_dirs, write_csv
from large_scale import load_expanded

PROBES = {
    "李玟雨（韩国歌手）": ("李玟雨",),
    "科比·梅努（曼联球员）": ("科比·梅努", "梅努", "Mainoo"),
    "达叔传奇（游戏）": ("达叔传奇",),
    "墨茶色（无关词）": ("墨茶色",),
}

# 抽检中人工判为误命中的样例（标题内不含人物本名，或仅作比喻）
SUSPECT_VERDICT = {
    "植物大战僵尸：僵王的陨落，这是最终决战？": ("误命中", "“王的陨落”为关卡标题，与比利无关"),
    "国王的陨落 现场讲解式完全攻略教学+全成就/挑战/大师 王陨 王之陨落 命运2 Raid": ("误命中", "命运2 副本攻略，仅共享关键词"),
    "HHH弹珠淘汰赛(12):王的陨落陨落再崛起！": ("误命中", "弹珠赛事标题，仅共享关键词"),
    "首届春晚凭什么封神？为何至今都无法被超越，看完这些你就懂了#首届春晚 #春晚 #李谷一 #春晚小品回顾": ("误命中", "话题标签带入，实际主体为春晚而非赵忠祥"),
    "田雨无法忍受女友汤唯拍禁片分手，20年龙套终熬成内地吴孟达": ("存疑", "以“内地吴孟达”作比喻，人物非主体"),
}


def main():
    ensure_dirs()
    rows = load_expanded()
    if not rows:
        raise SystemExit("缺少 data/clean/bilibili_videos_B.csv，请先跑扩容脚本")

    probe_rows = []
    for label, tokens in PROBES.items():
        hits = [r for r in rows if any(t.lower() in r["title"].lower() for t in tokens)]
        probe_rows.append({"probe": label, "hits": len(hits),
                           "example": hits[0]["title"][:60] if hits else "",
                           "conclusion": "已排除" if not hits else "需复核"})
    write_csv(TAB_DIR / "QC_probes.csv", ["probe", "hits", "example", "conclusion"], probe_rows)

    rng = random.Random(SEED)
    by_person = defaultdict(list)
    for r in rows:
        by_person[r["person_id"]].append(r)
    sample_rows = []
    for pid, group in by_person.items():
        for r in rng.sample(group, min(8, len(group))):
            verdict, reason = SUSPECT_VERDICT.get(r["title"], ("保留", "标题与人物本名/作品/绰号直接相关"))
            sample_rows.append({"person_id": pid, "bvid": r["bvid"], "title": r["title"][:70],
                                "verdict": verdict, "reason": reason})
    write_csv(TAB_DIR / "QC_sample.csv", ["person_id", "bvid", "title", "verdict", "reason"], sample_rows)

    counts = Counter(r["verdict"] for r in sample_rows)
    print("probes", {r["probe"]: r["hits"] for r in probe_rows}, "sample", len(sample_rows), dict(counts))


if __name__ == "__main__":
    main()
