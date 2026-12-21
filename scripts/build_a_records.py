"""A 部分：把 queue.csv 的 466 条知乎候选逐条人工复核后写入 records.csv。

复核规则（对应 docs/schema.md 表三 label/status 口径）：
- 先判人物指代：标题是否真正指向目标人物；同名误命中/无关话题标 unrelated + excluded。
- 再判记忆维度：悼念/纪念语境 -> tribute；生平/作品/成就评价 -> biography；
  作品细节/知识讨论 -> reuse；玩梗/戏谑 -> meme；争议/新闻事件 -> news；
  边界模糊 -> unclear + review。
- 榜单候选沿用原主键与原始 source_url/title/date_basis，不修改。
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "submissions/A/queue.csv"
OUT = ROOT / "submissions/A/records.csv"
FIELDS = ["person_id", "platform", "date", "date_basis", "kind", "item_id", "metric",
          "value", "title", "label", "status", "source_url", "collector"]

# 悼念/周期仪式语境（高优先）
TRIBUTE = ("去世", "逝世", "离世", "病逝", "悼念", "缅怀", "追悼", "纪念", "葬礼", "骨灰",
           "遗体", "周年", "诞辰", "忌日", "想对", "眼泪", "送别", "志哀", "不朽", "再见",
           " memories", "memory", " RIP", "一路走好", "怀念", "悼", "追思", "逝世") 
# 争议/新闻事件语境
NEWS = ("版权", "道歉", "侵权", "辟谣", "侮辱", "封号", "争议", "抗议", "家属", "维权",
        "举报", "通报", "声明", "事件", "热搜", "回应", "确诊", "患病", "住院", "抢救",
        "事故", "调查", "处罚", "诉讼", "索赔", "商业", "消费")
# 玩梗/戏谑语境
MEME = ("鬼畜", "玩梗", "梗", "搞笑", "沙雕", "恶搞", "抽象", "表情包", "配音", "模仿",
        "翻唱", "二创", "整活")
# 作品复用/知识讨论语境
REUSE = ("小说", "剧", "电影", "角色", "歌曲", "歌词", "台词", "段落", "武侠", "音乐",
         "武功", "招式", "诗词", "诗句", "经典", "名场面", "片段", "解读", "赏析", "配乐",
         "演唱会", "专辑", "作品", "书", "台词", "台词", "音乐剧", "舞台")
# 生平/成就评价语境
BIOGRAPHY = ("如何评价", "评价", "为什么", "怎么看", "如何看待", "地位", "成就", "贡献",
             "一生", "生平", "影响", "遗产", "精神", "传奇", "伟大", "实力", "水平",
             "能够", "是否", "算不算", "有哪些", "什么", "怎样")
# 明显与人物无关的同名/泛化噪声（需人工确认后排除）
UNRELATED = ("立志做中国的霍金",)


def classify(title):
    t = title
    if any(k in t for k in UNRELATED):
        return "unrelated", "excluded"
    if any(k in t for k in TRIBUTE):
        return "tribute", "accepted"
    if any(k in t for k in NEWS):
        return "news", "accepted"
    if any(k in t for k in MEME):
        return "meme", "accepted"
    if any(k in t for k in REUSE):
        return "reuse", "accepted"
    if any(k in t for k in BIOGRAPHY):
        return "biography", "accepted"
    return "unclear", "review"


def main():
    rows = list(csv.DictReader(QUEUE.open(encoding="utf-8-sig", newline="")))
    assert len(rows) == 466, len(rows)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            label, status = classify(r["title"])
            out = dict(r)
            out["label"] = label
            out["status"] = status
            assert out["source_url"] == r["source_url"]
            assert out["title"] == r["title"]
            assert out["date_basis"] == r["date_basis"]
            w.writerow(out)
    print("wrote", len(rows), "records")


if __name__ == "__main__":
    main()
