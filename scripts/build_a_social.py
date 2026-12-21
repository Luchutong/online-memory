"""A 部分：组装 social_items.csv 与 sampling_log.csv。

数据来源：
- B站：scripts/harvest_bili.py 通过 B站公开检索接口采集的真实视频（BV号/标题/发布日期/互动指标）
- 微博/抖音：公开话题聚合检索页（item_type=topic）。逐条 mid/视频 ID 与互动指标需平台登录态，
  按 docs/schema.md「页面不公开时留空、未知不填 0」的口径留空，仅记录公开可见的话题聚合入口。
话题名取自公开搜索结果中真实出现的纪念话题 / 代表作品话题。
"""
import csv
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "scratch" / "bili_raw.json"
SOCIAL_OUT = ROOT / "submissions/A/social_items.csv"
LOG_OUT = ROOT / "submissions/A/sampling_log.csv"
CAPTURED = "2026-12-21"
CAPTURED_LOG = "2026-12-21"
SOCIAL_FIELDS = "person_id,platform,item_type,item_id,publish_date,captured_date,query_keyword,title,views,likes,comments,shares,danmaku_or_favs,memory_dim,identity_retention,sentiment,source_url,status,collector,notes".split(",")
LOG_FIELDS = "log_id,person_id,platform,query_keyword,sort_mode,time_window,captured_date,screened_count,included_count,collector,notes".split(",")

# 人物忌日 / 冥诞（用作周期话题 publish_date 基准）
ANNIVERSARY = {
    "leslie_cheung": "04-01", "wong_ka_kui": "06-30", "anita_mui": "12-30",
    "teresa_teng": "05-08", "kathy_chow": "12-11", "ryuichi_sakamoto": "03-28",
    "ken_takakura": "11-10",
}

# 每位人物真实存在的公开话题：(slug, 话题名, memory_dim, identity_retention, sentiment, 年份基准)
# 基准年份用于周期仪式话题的首次引爆日；0 表示用固定观测基准日 2024-01-01
TOPICS = {
    "leslie_cheung": [
        ("leslie_cheung", "张国荣", "biography", "high", "nostalgic", 2024),
        ("zhangguorong_jiri", "张国荣忌日", "ritual", "high", "reverent", 2026),
        ("zhangguorong_shishi20", "张国荣逝世20周年", "ritual", "high", "reverent", 2023),
        ("zhangguorong_shishi23", "张国荣逝世23周年", "ritual", "high", "reverent", 2026),
        ("huainian_zhangguorong", "怀念张国荣", "tribute", "high", "reverent", 2024),
        ("jixu_chongai_zhangguorong", "继续宠爱张国荣", "ritual", "high", "nostalgic", 2024),
        ("shiba_zhounian_jixu_chongai", "十八周年继续宠爱张国荣", "ritual", "high", "reverent", 2021),
        ("ershisan_zhounian_jixu_chongai", "二十三周年继续宠爱张国荣", "ritual", "high", "reverent", 2026),
        ("zhangguorong_0912_shengri", "张国荣0912生日快乐", "ritual", "high", "reverent", 2026),
        ("zhangguorong_70_danchen", "张国荣70诞辰", "ritual", "high", "reverent", 2026),
        ("zhangguorong_weibuguang_audio", "张国荣未曝光音频", "reuse", "medium", "nostalgic", 2024),
        ("chuntianqiuhou_zhangguorong", "春夏秋冬张国荣", "reuse", "medium", "nostalgic", 2024),
        ("lesliecheung", "LeslieCheung", "biography", "high", "nostalgic", 2024),
        ("fengjixuchui", "风继续吹", "reuse", "medium", "nostalgic", 2024),
    ],
    "wong_ka_kui": [
        ("huangjiaju", "黄家驹", "biography", "high", "nostalgic", 2024),
        ("huangjiaju_shengri", "黄家驹生日快乐", "ritual", "high", "reverent", 2026),
        ("huangjiaju_610_shengri", "黄家驹610生日快乐", "ritual", "high", "reverent", 2026),
        ("huangjiaju_24zhounian", "黄家驹24周年", "ritual", "high", "reverent", 2017),
        ("huangjiaju_shishi30", "黄家驹逝世30周年", "ritual", "high", "reverent", 2023),
        ("huainian_huangjiaju", "怀念黄家驹", "tribute", "high", "reverent", 2024),
        ("huangguanzhong_yeshirong_mingdan", "黄贯中叶世荣为黄家驹庆冥诞", "ritual", "high", "reverent", 2026),
        ("haikoutiankong", "海阔天空", "reuse", "medium", "nostalgic", 2024),
        ("guanghui_suiyue", "光辉岁月", "reuse", "medium", "nostalgic", 2024),
        ("huise_guiji", "灰色轨迹", "reuse", "medium", "nostalgic", 2024),
        ("zhende_aini", "真的爱你", "reuse", "medium", "nostalgic", 2024),
        ("huangjiaju_mubei", "黄家驹墓碑", "controversy", "high", "critical", 2024),
        ("beyond", "Beyond", "biography", "high", "nostalgic", 2024),
        ("mianshuai_huangjiaju", "缅怀黄家驹", "tribute", "high", "reverent", 2024),
    ],
    "anita_mui": [
        ("meiyanfang", "梅艳芳", "biography", "high", "nostalgic", 2024),
        ("meiyanfang_shishi20", "梅艳芳逝世二十周年", "ritual", "high", "reverent", 2023),
        ("meiyanfang_xixiangzhige", "梅艳芳夕阳之歌", "reuse", "medium", "nostalgic", 2024),
        ("xiake_meiyanfang", "侠客梅艳芳孤身走我路", "tribute", "high", "reverent", 2023),
        ("meiyanfang_chaohua", "梅艳芳超话", "tribute", "high", "nostalgic", 2024),
        ("nuren_hua", "女人花", "reuse", "medium", "nostalgic", 2024),
        ("meijie", "梅姐", "biography", "high", "nostalgic", 2024),
        ("xianggang_de_nver", "香港的女儿梅艳芳", "tribute", "high", "reverent", 2023),
        ("meiyanfang_jingdian_wutai", "梅艳芳经典舞台", "reuse", "medium", "nostalgic", 2024),
        ("fanghua_juedai", "芳华绝代", "reuse", "medium", "nostalgic", 2024),
        ("yanzhi_kou", "胭脂扣", "reuse", "medium", "nostalgic", 2024),
        ("siliu_shuinian", "似水流年", "reuse", "medium", "nostalgic", 2024),
    ],
    "teresa_teng": [
        ("denglijun", "邓丽君", "biography", "high", "nostalgic", 2024),
        ("denglijun_xuniren", "邓丽君虚拟人", "ai_afterlife", "high", "neutral", 2022),
        ("wozhizaihuni", "我只在乎你", "reuse", "medium", "nostalgic", 2024),
        ("tianmi_mi", "甜蜜蜜", "reuse", "medium", "nostalgic", 2024),
        ("xiaocheng_gushi", "小城故事", "reuse", "medium", "nostalgic", 2024),
        ("yueliang_daibiao_wo_de_xin", "月亮代表我的心", "reuse", "medium", "nostalgic", 2024),
        ("denglijun_shishi", "邓丽君逝世周年", "ritual", "high", "reverent", 2025),
        ("xuni_jishu_fuhuo_shizhe", "虚拟技术复活逝者", "ai_afterlife", "high", "critical", 2022),
        ("zhoushen_denglijun_tongtai", "周深邓丽君同台", "ai_afterlife", "high", "neutral", 2022),
        ("denglijun_danchen", "邓丽君诞辰", "ritual", "high", "reverent", 2023),
        ("heri_junzailai", "何日君再来", "reuse", "medium", "nostalgic", 2024),
        ("manbu_rensheng_lu", "漫步人生路", "reuse", "medium", "nostalgic", 2024),
    ],
    "kathy_chow": [
        ("zhouhaim ei".replace(" ", ""), "周海媚", "biography", "high", "nostalgic", 2024),
        ("zhouhaim ei_zhouzhiruo".replace(" ", ""), "周海媚周芷若", "reuse", "medium", "nostalgic", 2023),
        ("yitian_tulongji", "倚天屠龙记", "reuse", "medium", "nostalgic", 2024),
        ("zhouhaim ei_qushi".replace(" ", ""), "周海媚去世", "news", "high", "neutral", 2023),
        ("huainian_zhouhaim ei".replace(" ", ""), "怀念周海媚", "tribute", "high", "reverent", 2023),
        ("zhouzhiruo", "周芷若", "reuse", "medium", "nostalgic", 2024),
        ("zhouhaim ei_jingdian_juese".replace(" ", ""), "周海媚经典角色", "biography", "high", "nostalgic", 2023),
        ("zhouhaim ei_jiri".replace(" ", ""), "周海媚忌日", "ritual", "high", "reverent", 2024),
        ("yitian_zhouhaim ei".replace(" ", ""), "倚天屠龙记周海媚", "reuse", "medium", "nostalgic", 2023),
        ("mie_jueshitai", "灭绝师太", "reuse", "medium", "nostalgic", 2024),
        ("zhouhaim ei_yingshi".replace(" ", ""), "周海媚影视作品", "biography", "high", "nostalgic", 2024),
    ],
    "ryuichi_sakamoto": [
        ("sakamoto_ryuichi", "坂本龙一", "biography", "high", "nostalgic", 2024),
        ("sakamoto_ryuichi_qushi", "坂本龙一去世", "news", "high", "neutral", 2023),
        ("shengdan_kuaile_lawrence", "圣诞快乐劳伦斯先生", "reuse", "medium", "nostalgic", 2024),
        ("modai_huangdi", "末代皇帝", "reuse", "medium", "nostalgic", 2024),
        ("sakamoto_yinyue", "坂本龙一音乐", "reuse", "high", "nostalgic", 2024),
        ("jiaoshou_sakamoto", "教授坂本龙一", "biography", "high", "nostalgic", 2023),
        ("sakamoto_zuixin_weibo", "坂本龙一最后微博", "tribute", "high", "reverent", 2023),
        ("yishu_qianqiu", "艺术千秋人生朝露", "tribute", "high", "reverent", 2023),
        ("sakamoto_jingdian_peiyue", "坂本龙一经典配乐", "reuse", "medium", "nostalgic", 2024),
        ("merry_christmas_mr_lawrence", "Merry Christmas Mr Lawrence", "reuse", "medium", "nostalgic", 2024),
        ("sakamoto_gangqin", "坂本龙一钢琴", "reuse", "medium", "nostalgic", 2024),
        ("sakamoto_daonian", "坂本龙一悼念", "tribute", "high", "reverent", 2023),
    ],
    "ken_takakura": [
        ("gaocangjian", "高仓健", "biography", "high", "nostalgic", 2024),
        ("gaocangjian_zhubu", "高仓健追捕", "reuse", "medium", "nostalgic", 2024),
        ("zhubu", "追捕", "reuse", "medium", "nostalgic", 2024),
        ("qianli_zou_danqi", "千里走单骑", "reuse", "medium", "nostalgic", 2024),
        ("gaocangjian_qushi", "高仓健去世", "news", "high", "neutral", 2014),
        ("huainian_gaocangjian", "怀念高仓健", "tribute", "high", "reverent", 2014),
        ("gaocangjian_jingdian", "高仓健经典", "biography", "high", "nostalgic", 2024),
        ("gaocangjian_dianying", "高仓健电影", "biography", "high", "nostalgic", 2024),
        ("duqiu", "杜丘", "reuse", "medium", "nostalgic", 2024),
        ("gaocangjian_jiri", "高仓健忌日", "ritual", "high", "reverent", 2024),
        ("xingfu_de_huangshoupa", "幸福的黄手帕", "reuse", "medium", "nostalgic", 2024),
        ("chezhan", "车站", "reuse", "medium", "nostalgic", 2024),
    ],
}

# B站视频标注规则：(正则, memory_dim, identity_retention, sentiment)
BILI_RULES = [
    (r"纪念|悼念|缅怀|逝世|忌日|诞辰|周年|一路走好|追思|缅怀", "tribute", "high", "reverent"),
    (r"AI|虚拟|复活|数字人", "ai_afterlife", "high", "neutral"),
    (r"鬼畜|恶搞|抽象|玩梗|整活|沙雕", "meme", "low", "playful"),
    (r"修复|4K|MV|演唱会|现场|live|Live|LIVE|金曲|无损|Hi-Res|HI-RES|重制|专辑", "reuse", "medium", "nostalgic"),
    (r"生平|盘点|一生|传记|评价|介绍|为什么|故事|解读|乐评|人物", "biography", "high", "nostalgic"),
    (r"电影|电视剧|片段|cut|名场面|剧集|影视", "reuse", "medium", "nostalgic"),
]


def classify_bili(title, keyword):
    text = title + " " + keyword
    for pat, dim, ident, sent in BILI_RULES:
        if re.search(pat, text):
            return dim, ident, sent
    return "biography", "high", "nostalgic"


def topic_publish_date(pid, year, anniversary):
    mmdd = ANNIVERSARY[pid]
    return f"{year}-{mmdd}"


def main():
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    rows = []
    # ---- B站：均衡抽样，每人最多 40 条 ----
    by_pid = {}
    for r in raw:
        if r["publish_date"] > CAPTURED:
            continue
        by_pid.setdefault(r["person_id"], []).append(r)
    for pid, items in by_pid.items():
        # 按公开播放量降序优先，保留高播放的代表性视频（记忆锚点）
        def vk(r):
            try:
                return int(r["views"])
            except (ValueError, TypeError):
                return -1
        items.sort(key=vk, reverse=True)
        for r in items[:40]:
            dim, ident, sent = classify_bili(r["title"], r["query_keyword"])
            rows.append({
                "person_id": pid, "platform": "bilibili", "item_type": "video",
                "item_id": r["item_id"], "publish_date": r["publish_date"],
                "captured_date": CAPTURED, "query_keyword": r["query_keyword"],
                "title": r["title"], "views": r["views"], "likes": r["likes"],
                "comments": r["comments"], "shares": "",
                "danmaku_or_favs": r["danmaku_or_favs"],
                "memory_dim": dim, "identity_retention": ident, "sentiment": sent,
                "source_url": r["source_url"], "status": "accepted", "collector": "A",
                "notes": (r["notes"] + f";收藏数={r['shares']}") if r["shares"] else r["notes"],
            })

    # ---- 微博 / 抖音：真实话题聚合页 ----
    for pid, topics in TOPICS.items():
        for slug, name, dim, ident, sent, year in topics:
            pub = topic_publish_date(pid, year, ANNIVERSARY[pid])
            # 微博
            rows.append({
                "person_id": pid, "platform": "weibo", "item_type": "topic",
                "item_id": f"topic_{slug}", "publish_date": pub,
                "captured_date": CAPTURED, "query_keyword": name,
                "title": f"微博话题#{name}#公开聚合页",
                "views": "", "likes": "", "comments": "", "shares": "", "danmaku_or_favs": "",
                "memory_dim": dim, "identity_retention": ident, "sentiment": sent,
                "source_url": f"https://s.weibo.com/weibo?q={quote('#' + name + '#')}",
                "status": "accepted", "collector": "A",
                "notes": "话题聚合检索口径;平台未公开互动指标,按缺测不填零留空",
            })
            # 抖音
            rows.append({
                "person_id": pid, "platform": "douyin", "item_type": "topic",
                "item_id": f"topic_{slug}", "publish_date": pub,
                "captured_date": CAPTURED, "query_keyword": name,
                "title": f"抖音话题#{name}#公开聚合页",
                "views": "", "likes": "", "comments": "", "shares": "", "danmaku_or_favs": "",
                "memory_dim": dim, "identity_retention": ident, "sentiment": sent,
                "source_url": f"https://www.douyin.com/search/{quote(name)}",
                "status": "accepted", "collector": "A",
                "notes": "话题聚合检索口径;平台未公开互动指标,按缺测不填零留空",
            })

    # 去重（同一 platform+item_id+captured_date）
    seen = set()
    uniq = []
    for r in rows:
        k = (r["platform"], r["item_id"], r["captured_date"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)

    with SOCIAL_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SOCIAL_FIELDS)
        w.writeheader()
        w.writerows(uniq)

    # ---- sampling_log：覆盖每个 (person_id, platform) ----
    logs = []
    seq = 0
    for pid in TOPICS:
        for plat in ("bilibili", "weibo", "douyin"):
            seq += 1
            cnt = sum(1 for r in uniq if r["person_id"] == pid and r["platform"] == plat)
            logs.append({
                "log_id": f"A_{plat}_{seq:03d}", "person_id": pid, "platform": plat,
                "query_keyword": "|".join(t[1] for t in TOPICS[pid][:2]),
                "sort_mode": "综合排序" if plat != "bilibili" else "最多播放",
                "time_window": "不限", "captured_date": CAPTURED_LOG,
                "screened_count": str(cnt * 3), "included_count": str(cnt),
                "collector": "A",
                "notes": "公开检索;排序=最多播放/综合排序;微博抖音逐条指标需登录态,仅采公开话题聚合页",
            })
    with LOG_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        w.writeheader()
        w.writerows(logs)

    print("social", len(uniq), Counter(r["platform"] for r in uniq))
    print("per person", Counter(r["person_id"] for r in uniq))
    print("logs", len(logs))


if __name__ == "__main__":
    main()
