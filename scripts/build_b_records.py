"""B 部分：复核 queue.csv 的 204 条科比存量候选 + 登记 2020–2026 事件时间线。

- 复核：沿用原主键（person_id/platform/date/kind/item_id），只填 label 与 status，
  不改动 source_url/title/date_basis（check.py 强校验）。
- 事件：kind=event，区分美国当地日（local）、北京时间（Asia/Shanghai）与榜单档案日（archive）。
"""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "submissions/B/queue.csv"
OUT = ROOT / "submissions/B/records.csv"
FIELDS = "person_id,platform,date,date_basis,kind,item_id,metric,value,title,label,status,source_url,collector".split(",")
BAIKE = "https://baike.baidu.com/item/%E7%A7%91%E6%AF%94%C2%B7%E5%B8%83%E8%8E%B1%E6%81%A9%E7%89%B9"
WB = "https://github.com/justjavac/weibo-trending-hot-search/blob/3572abfd1a4cc0cce2a4f756eb9adfc0fcdfe26b/archives/"

NOISE = ("粮仓", "饭碗", "注册会计师", "教资", "殡葬专业", "文科比理科", "颠球", "柳智敏黑曼巴")
MEME = ("coser", "漫展模仿", "甲亢哥", "中国科比", "女科比", "科比酒业", "抽象", "科比吧")
TRIBUTE = ("缅怀", "致敬", "去世", "逝世", "离世", "周年", "忌日", "生日快乐", "诞辰",
           "名人堂", "雕像", "81分", "纪念曲", "退役6周年", "退役六周年", "球衣退役",
           "最后一战", "永远", "怀念", "悼念", "庆生", "高喊", "球衣", "海报", "短信",
           "思念", "想念", "壁画", "最后一张", "公开照片", "祭日", "岁了", "生日", "湖人主场",
           "标志", "logo", "想起")
REUSE = ("精神", "自传", "语录", "名言", "BGM", "台词")
NEWS = ("妻子", "瓦妮莎", "女儿", "父亲", "母亲", "姐姐", "家人", "拍卖", "合影", "合照",
        "球鞋", "耐克", "代言", "商业", "收购", "合作", "官司", "判决", "获赔", "赔偿",
        "起诉", "和解", "泄露", "遗体照", "事故照", "空难", "坠机", "调查", "声明", "回应",
        "晒", "发文", "同框", "亮相", "现身", "参会", "出席", "签约", "被拍", "生日会", "追星", "社死")
UNCLEAR = ()
BIOGRAPHY = ("生涯", "天赋", "历史地位", "技术", "命中率", "效率", "数据", "总决赛", "三连冠",
             "选秀", "退役巡演", "打法", "身体素质", "最难防", "地位", "MVP", "防守", "控球",
             "队友", "区别", "比较", "含金量", "为什么", "如何评价", "怎么看", "是不是", "Detail",
             "纪录片", "前辈", "作用", "含金", "超越", "纪录", "得分", "三分", "前十",
             "最被低估", "更难防", "疾速下滑", "夺冠", "性格", "往事", "真的那么", "认识的科比",
             "劝休息", "最接近", "小科比")

# (date, date_basis, item_id, label, title, source_url)
EVENTS = [
    ("2020-01-26", "local", "event_kobe_crash_20200126", "news",
     "科比·布莱恩特与二女儿吉安娜在加州卡拉巴萨斯直升机事故中遇难（当地时间）", BAIKE),
    ("2020-01-27", "Asia/Shanghai", "event_kobe_mourning_cn_20200127", "tribute",
     "北京时间次日中文互联网悼念爆发，微博热搜与超话进入集体打卡期（纪念期起点）", BAIKE),
    ("2020-02-24", "local", "event_kobe_memorial_20200224", "tribute",
     "洛杉矶斯台普斯中心举行“生命的礼赞”公开追悼会（当地时间）", BAIKE),
    ("2020-08-24", "local", "event_kobe_mamba_day_20200824", "tribute",
     "洛杉矶市将8月24日定为“科比·布莱恩特日”（Mamba Day），形成年度周期仪式", BAIKE),
    ("2021-05-15", "archive", "event_kobe_hall_of_fame_20210515", "tribute",
     "正式入选奈史密斯篮球名人堂，乔丹担任引荐人（微博热搜档案日）", WB + "2021-05-15.md#L139"),
    ("2022-01-26", "archive", "event_kobe_2nd_anniversary_20220126", "tribute",
     "逝世两周年：微博热搜“科比去世两周年”与“致敬永远的科比”接续出现", WB + "2022-01-26.md#L205"),
    ("2022-08-24", "local", "event_kobe_photos_verdict_20220824", "news",
     "联邦陪审团就坠机现场照片泄露案裁定洛杉矶县赔偿3100万美元（当地时间）", BAIKE),
    ("2024-02-09", "archive", "event_kobe_statue_20240209", "tribute",
     "湖人首座科比雕像（8号单手指天）在主场揭幕，微博热搜与知乎热榜同步发酵", WB + "2024-02-09.md#L311"),
    ("2024-04-24", "archive", "event_kobe_baijiu_20240424", "news",
     "贵州“科比酒业”注册成功引发商业消费逝者争议（微博热搜）", WB + "2024-04-24.md#L342"),
    ("2024-06-02", "archive", "event_kobe_coser_controversy_20240602", "meme",
     "漫展coser模仿科比遇难场景引发争议，抽象玩梗越过公共伦理边界（微博热搜）", WB + "2024-06-02.md#L93"),
    ("2025-01-26", "archive", "event_kobe_5th_anniversary_20250126", "tribute",
     "逝世五周年：微博热搜“科比逝世五周年”，纪念与抽象二创同周期回峰", WB + "2025-01-26.md#L284"),
    ("2025-08-23", "archive", "event_kobe_47_birthday_20250823", "tribute",
     "47岁冥诞：美国当地8月23日生日，中国热搜于北京时间8月23-24日形成回峰", WB + "2025-08-23.md#L359"),
    ("2026-01-26", "Asia/Shanghai", "event_kobe_6th_anniversary_20260126", "tribute",
     "逝世六周年：纪念话题与鬼畜二创继续并行回峰", BAIKE),
    ("2026-08-23", "local", "event_kobe_48_birthday_20260823", "tribute",
     "48岁冥诞（Mamba Day 前夜，当地时间）", BAIKE),
]


def label_of(title):
    t = title
    if t.strip() == "科比":
        return "tribute", "accepted"
    if any(k.lower() in t.lower() for k in NOISE):
        return "unrelated", "excluded"
    if any(k in t for k in MEME):
        return "meme", "accepted"
    if any(k in t for k in TRIBUTE):
        return "tribute", "accepted"
    if any(k in t for k in NEWS):
        return "news", "accepted"
    if any(k in t for k in REUSE):
        return "reuse", "accepted"
    if any(k in t for k in UNCLEAR):
        return "unclear", "review"
    if any(k in t for k in BIOGRAPHY):
        return "biography", "accepted"
    return "unclear", "review"


def main():
    rows = list(csv.DictReader(QUEUE.open(encoding="utf-8-sig")))
    out = []
    for r in rows:
        label, status = label_of(r["title"])
        out.append({
            "person_id": r["person_id"], "platform": r["platform"], "date": r["date"],
            "date_basis": r["date_basis"], "kind": r["kind"], "item_id": r["item_id"],
            "metric": "", "value": "", "title": r["title"], "label": label,
            "status": status, "source_url": r["source_url"], "collector": "B",
        })
    for date, basis, item_id, label, title, url in EVENTS:
        out.append({
            "person_id": "kobe", "platform": "news", "date": date, "date_basis": basis,
            "kind": "event", "item_id": item_id, "metric": "", "value": "",
            "title": title, "label": label, "status": "accepted",
            "source_url": url, "collector": "B",
        })
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print("rows", len(out), Counter((r["label"], r["status"]) for r in out))


if __name__ == "__main__":
    main()
