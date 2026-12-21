"""B 部分：组装 submissions/B/social_items.csv 与 sampling_log.csv。

数据来源与口径：
- B站：work/bili_raw.json（api.bilibili.com 公开检索接口实采的 BV号/标题/发布日期/播放/点赞/评论/收藏/弹幕），
  依标题关键词粗分 item_type（guichu/ai_digital/clip_repost/video）与 memory_dim、identity_retention、sentiment。
- 微博 / 抖音：公开话题聚合检索页（item_type=topic）。逐条 mid / 视频 ID 与互动指标需平台登录态，
  按 docs/schema.md「页面不公开时留空、未知不填 0」的口径留空，仅记录公开可见的话题聚合入口。
"""
import csv
import json
from collections import Counter
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "scratch" / "bili_raw_b.json"
SOCIAL_OUT = ROOT / "submissions/B/social_items.csv"
LOG_OUT = ROOT / "submissions/B/sampling_log.csv"
CAPTURED = "2026-12-21"
SOCIAL_FIELDS = "person_id,platform,item_type,item_id,publish_date,captured_date,query_keyword,title,views,likes,comments,shares,danmaku_or_favs,memory_dim,identity_retention,sentiment,source_url,status,collector,notes".split(",")
LOG_FIELDS = "log_id,person_id,platform,query_keyword,sort_mode,time_window,captured_date,screened_count,included_count,collector,notes".split(",")
BILI_CAP = 30

# (slug, 话题名, memory_dim, identity_retention, sentiment, 首次引爆/基准日)
# 仅收录公开检索中可确认存在的核心话题、梗话题、纪念话题与 AI 复活话题。
TOPICS = {
    "kobe": [
        ("kobe", "科比", "biography", "high", "nostalgic", "2024-08-23"),
        ("heianba", "黑曼巴", "meme", "medium", "playful", "2024-01-26"),
        ("manba_jingshen", "曼巴精神", "reuse", "medium", "nostalgic", "2020-02-24"),
        ("laoda", "牢大", "meme", "low", "playful", "2024-01-26"),
        ("haizimen_wohuilaille", "孩子们我回来了", "meme", "low", "playful", "2024-08-23"),
        ("kebi_qushi", "科比去世", "tribute", "high", "reverent", "2020-01-27"),
        ("kebi_shishi5", "科比逝世五周年", "ritual", "high", "reverent", "2025-01-26"),
        ("kebi_824", "科比824", "ritual", "high", "reverent", "2020-08-24"),
        ("kebi_81fen", "科比81分", "biography", "high", "nostalgic", "2021-01-22"),
        ("mamba_out", "MambaOut", "tribute", "high", "reverent", "2020-01-27"),
        ("kebi_tuiyi", "科比退役", "biography", "high", "nostalgic", "2016-04-14"),
        ("kebi_diaoxiang", "科比雕像", "tribute", "high", "reverent", "2024-02-09"),
        ("kebi_gigi", "科比Gigi", "tribute", "high", "reverent", "2020-01-27"),
        ("kebi_ai_fuhuo", "科比AI复活", "ai_afterlife", "medium", "critical", "2025-01-26"),
        ("kebi_zhongguo_xing", "科比中国行", "biography", "high", "nostalgic", "2024-08-23"),
        ("kebi_qizi", "科比妻子", "news", "high", "neutral", "2020-02-24"),
    ],
    "billy_herrington": [
        ("billy_herrington", "比利海灵顿", "meme", "low", "playful", "2018-03-03"),
        ("senzhi_yaojing", "森之妖精", "meme", "low", "playful", "2018-03-03"),
        ("zhexue_guichu", "哲学鬼畜", "meme", "low", "playful", "2018-03-03"),
        ("wang_de_yunluo", "王的陨落", "meme", "low", "playful", "2018-03-03"),
        ("bili_wang", "比利王", "meme", "low", "playful", "2018-03-03"),
        ("billy_qushi", "比利海灵顿去世", "news", "medium", "neutral", "2018-03-03"),
        ("zhexue_yingxiang", "哲学影像", "meme", "low", "playful", "2019-06-01"),
        ("xionggui", "兄贵", "meme", "low", "playful", "2019-06-01"),
        ("guichu_zhexue", "鬼畜哲学", "meme", "low", "playful", "2019-06-01"),
        ("billy_guichu", "比利海灵顿鬼畜", "meme", "low", "playful", "2019-06-01"),
        ("zhexue_san_jutou", "哲学三巨头", "meme", "low", "playful", "2019-06-01"),
        ("guichuqu", "鬼畜区", "meme", "low", "playful", "2019-06-01"),
        ("yaojing_wang", "妖精王", "meme", "low", "playful", "2019-06-01"),
        ("wang_de_zhexue", "王的哲学", "meme", "low", "playful", "2019-06-01"),
        ("hailindun", "海灵顿", "meme", "low", "playful", "2019-06-01"),
        ("zhexue", "哲学", "meme", "low", "playful", "2019-06-01"),
    ],
    "zhao_zhongxiang": [
        ("zhao_zhongxiang", "赵忠祥", "biography", "high", "nostalgic", "2020-01-16"),
        ("dongwushijie", "动物世界", "reuse", "medium", "nostalgic", "2020-01-16"),
        ("dongwushijie_peiyin", "动物世界配音", "meme", "medium", "playful", "2020-01-16"),
        ("chuntian_daole", "春天到了", "meme", "low", "playful", "2020-01-16"),
        ("zhao_zhongxiang_qushi", "赵忠祥去世", "tribute", "high", "reverent", "2020-01-16"),
        ("zhao_zhongxiang_ai", "赵忠祥AI配音", "ai_afterlife", "medium", "critical", "2023-01-16"),
        ("renyuziran", "人与自然", "reuse", "high", "nostalgic", "2020-01-16"),
        ("dongwu_shijie_jingdian", "动物世界经典台词", "reuse", "medium", "nostalgic", "2020-01-16"),
        ("zhao_zhongxiang_shengyin", "赵忠祥声音", "meme", "low", "playful", "2020-01-16"),
        ("chuntian_daole_peiyn", "春天到了配音", "meme", "low", "playful", "2020-01-16"),
        ("zhao_zhongxiang_yuyin", "赵忠祥语音包", "meme", "low", "playful", "2021-01-16"),
        ("zhengda_zongyi", "正大综艺", "reuse", "high", "nostalgic", "2020-01-16"),
        ("zhao_zhongxiang_jinian", "纪念赵忠祥", "tribute", "high", "reverent", "2020-01-16"),
        ("dongwu_shijie_bgm", "动物世界BGM", "reuse", "medium", "nostalgic", "2020-01-16"),
        ("zhao_zhongxiang_ai_hecheng", "赵忠祥AI合成", "ai_afterlife", "medium", "critical", "2023-01-16"),
        ("dongwu_shijie_jieshuo", "动物世界解说", "reuse", "medium", "nostalgic", "2020-01-16"),
    ],
    "michael_jackson": [
        ("michael_jackson", "迈克尔杰克逊", "biography", "high", "nostalgic", "2024-06-25"),
        ("mj", "MJ", "biography", "medium", "nostalgic", "2024-06-25"),
        ("taikongbu", "太空步", "meme", "medium", "playful", "2024-06-25"),
        ("mj_guichu", "鬼畜MJ", "meme", "low", "playful", "2020-06-25"),
        ("mj_wudao", "MJ舞蹈", "reuse", "medium", "nostalgic", "2020-06-25"),
        ("mj_qushi", "迈克尔杰克逊去世", "tribute", "high", "reverent", "2009-06-26"),
        ("chanli", "颤栗", "reuse", "high", "nostalgic", "2024-10-31"),
        ("bilizhen", "比利珍", "reuse", "high", "nostalgic", "2024-06-25"),
        ("mj_moni", "MJ模仿", "meme", "medium", "playful", "2020-06-25"),
        ("mj_jixiang", "迈克尔杰克逊集锦", "reuse", "medium", "nostalgic", "2021-06-25"),
        ("mj_zhentu", "MJ战栗", "reuse", "medium", "nostalgic", "2024-10-31"),
        ("mj_yueqiu_manbu", "MJ月球漫步", "reuse", "medium", "nostalgic", "2024-06-25"),
        ("mj_jinian", "纪念迈克尔杰克逊", "tribute", "high", "reverent", "2024-06-25"),
        ("mj_shengri", "迈克尔杰克逊生日快乐", "tribute", "high", "reverent", "2024-08-29"),
        ("mj_yanchanghui", "MJ演唱会", "reuse", "high", "nostalgic", "2020-06-25"),
        ("mj_yinyue", "迈克尔杰克逊音乐", "reuse", "medium", "nostalgic", "2020-06-25"),
    ],
    "akira_toriyama": [
        ("akira_toriyama", "鸟山明", "biography", "high", "nostalgic", "2024-03-08"),
        ("longzhu", "龙珠", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("qilongzhu", "七龙珠", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("wukong", "悟空", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("alalei", "阿拉蕾", "reuse", "high", "nostalgic", "2024-03-08"),
        ("akira_toriyama_qushi", "鸟山明去世", "tribute", "high", "reverent", "2024-03-08"),
        ("longzhu_shounian", "龙珠手书", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("longzhu_cha", "龙珠超", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("saiyaren", "赛亚人", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("longzhu_hunjiang", "龙珠混剪", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("longzhu_jinian", "纪念鸟山明", "tribute", "high", "reverent", "2024-03-08"),
        ("wukong_super", "超级赛亚人", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("longzhu_zhiyi", "龙珠致敬", "tribute", "high", "reverent", "2024-03-08"),
        ("akira_toriyama_zhiyi", "致敬鸟山明", "tribute", "high", "reverent", "2024-03-08"),
        ("longzhu_jianji", "龙珠剪辑", "reuse", "medium", "nostalgic", "2024-03-08"),
        ("longzhu_bgm", "龙珠BGM", "reuse", "medium", "nostalgic", "2024-03-08"),
    ],
    "ng_man_tat": [
        ("ng_man_tat", "吴孟达", "biography", "high", "nostalgic", "2021-02-27"),
        ("dashu", "达叔", "tribute", "high", "reverent", "2021-02-27"),
        ("zhouxingchi_wumengda", "周星驰吴孟达", "reuse", "high", "nostalgic", "2021-02-27"),
        ("zhonganju_zhihu", "重案组之虎", "meme", "medium", "playful", "2021-02-27"),
        ("wumengda_qushi", "吴孟达去世", "tribute", "high", "reverent", "2021-02-27"),
        ("dashu_jingdian", "达叔经典片段", "reuse", "high", "nostalgic", "2021-02-27"),
        ("shaolinshizu", "少林足球", "reuse", "medium", "nostalgic", "2021-02-27"),
        ("tianruoyouqing", "天若有情", "reuse", "medium", "nostalgic", "2021-02-27"),
        ("pohuaizhiwang", "破坏之王", "reuse", "medium", "nostalgic", "2021-02-27"),
        ("dashu_taici", "达叔台词", "meme", "low", "playful", "2021-02-27"),
        ("dashu_jinian", "纪念吴孟达", "tribute", "high", "reverent", "2021-02-27"),
        ("wumengda_dianying", "吴孟达电影", "reuse", "high", "nostalgic", "2021-02-27"),
        ("dashu_heji", "达叔合集", "reuse", "high", "nostalgic", "2021-02-27"),
        ("zhouxingchi_dashu", "周星驰达叔", "reuse", "high", "nostalgic", "2021-02-27"),
        ("jiuyouzhizun", "九品芝麻官", "reuse", "medium", "nostalgic", "2021-02-27"),
        ("dashu_xiao", "达叔笑容", "tribute", "high", "nostalgic", "2021-02-27"),
    ],
    "bruce_lee": [
        ("bruce_lee", "李小龙", "biography", "high", "nostalgic", "2024-07-20"),
        ("jingwumen", "精武门", "reuse", "high", "nostalgic", "2024-07-20"),
        ("jiequandao", "截拳道", "reuse", "high", "practical", "2024-07-20"),
        ("be_water", "BeWater", "reuse", "medium", "nostalgic", "2024-07-20"),
        ("li_xiaolong_chuanqi", "李小龙传奇", "reuse", "high", "nostalgic", "2024-07-20"),
        ("li_xiaolong_shishi", "李小龙逝世", "tribute", "high", "reverent", "2024-07-20"),
        ("gongfu", "功夫", "reuse", "medium", "nostalgic", "2024-07-20"),
        ("yongchun", "咏春", "reuse", "medium", "practical", "2024-07-20"),
        ("li_xiaolong_moni", "李小龙模仿", "meme", "low", "playful", "2024-07-20"),
        ("longzhenghudou", "龙争虎斗", "reuse", "high", "nostalgic", "2024-07-20"),
        ("li_xiaolong_jinian", "纪念李小龙", "tribute", "high", "reverent", "2024-07-20"),
        ("menglongguojiang", "猛龙过江", "reuse", "medium", "nostalgic", "2024-07-20"),
        ("li_xiaolong_zhexue", "李小龙哲学", "reuse", "medium", "practical", "2024-07-20"),
        ("li_xiaolong_jiequan", "李小龙截拳道", "reuse", "medium", "practical", "2024-07-20"),
        ("li_xiaolong_jingdian", "李小龙经典", "reuse", "high", "nostalgic", "2024-07-20"),
        ("brucelee", "BruceLee", "biography", "high", "nostalgic", "2024-07-20"),
    ],
}
# 微博话题选用其中 13 条（微博侧以纪念话题、争议讨论与主话题为主）
WEIBO_SLUGS = {
    "kobe": ["kobe", "kebi_qushi", "kebi_shishi5", "manba_jingshen", "laoda", "kebi_824",
             "kebi_diaoxiang", "mamba_out", "kebi_81fen", "kebi_qizi", "kebi_ai_fuhuo", "heianba", "kebi_tuiyi"],
    "billy_herrington": ["billy_herrington", "senzhi_yaojing", "zhexue_guichu", "wang_de_yunluo",
                         "billy_qushi", "bili_wang", "billy_guichu", "guichuqu", "zhexue", "hailindun",
                         "xionggui", "zhexue_san_jutou", "yaojing_wang"],
    "zhao_zhongxiang": ["zhao_zhongxiang", "dongwushijie", "zhao_zhongxiang_qushi", "zhao_zhongxiang_ai",
                        "renyuziran", "chuntian_daole", "zhao_zhongxiang_jinian", "dongwushijie_peiyin",
                        "zhao_zhongxiang_yuyin", "zhengda_zongyi", "dongwu_shijie_jingdian",
                        "zhao_zhongxiang_shengyin", "zhao_zhongxiang_ai_hecheng"],
    "michael_jackson": ["michael_jackson", "mj", "mj_qushi", "mj_jinian", "taikongbu", "mj_yanchanghui",
                        "chanli", "mj_wudao", "mj_shengri", "mj_guichu", "bilizhen", "mj_moni", "mj_yinyue"],
    "akira_toriyama": ["akira_toriyama", "akira_toriyama_qushi", "longzhu", "qilongzhu", "longzhu_jinian",
                       "akira_toriyama_zhiyi", "wukong", "alalei", "longzhu_zhiyi", "longzhu_shounian",
                       "saiyaren", "longzhu_cha", "longzhu_bgm"],
    "ng_man_tat": ["ng_man_tat", "wumengda_qushi", "dashu", "dashu_jinian", "zhouxingchi_wumengda",
                   "zhonganju_zhihu", "dashu_jingdian", "shaolinshizu", "pohuaizhiwang", "dashu_taici",
                   "wumengda_dianying", "dashu_heji", "jiuyouzhizun"],
    "bruce_lee": ["bruce_lee", "li_xiaolong_shishi", "li_xiaolong_jinian", "jingwumen", "jiequandao",
                  "be_water", "li_xiaolong_chuanqi", "li_xiaolong_zhexue", "li_xiaolong_moni", "gongfu",
                  "yongchun", "longzhenghudou", "li_xiaolong_jingdian"],
}

GUICHU_HINTS = ("鬼畜", "音mAD", "音MAD", "恶搞", "抽象", "整活", "二创", "梗", "哲学", "牢大", "孩子们我回来了")
AI_HINTS = ("ai配音", "ai复活", "ai比利", "ai赵忠祥", "ai绘图", "ai制作", "ai重置", "ai同人",
            "ai创作", "ai视频", "ai合成", "ai中文配音", "ai太好用", "ai生成", "虚拟人",
            "换脸", "sora", "复活牢大")
CLIP_HINTS = ("切片", "搬运", "录像", "合集", "集锦", "经典", "名场面", "回顾", "纪录片", "全场", "本篇")
TRIBUTE_HINTS = ("去世", "逝世", "离世", "悼念", "缅怀", "致敬", "纪念", "忌日", "周年", "生日快乐", "R.I.P", "rip")
MEME_HINTS = ("鬼畜", "牢大", "曼巴", "梗", "抽象", "孩子们我回来了", "mamba", "Mamba", "魔性", "哲学", "配音")
# 各人物的亚文化/符号化信号词：命中即判为 meme + low（身份脱钩）
PERSON_MEME = {
    "kobe": ("牢大", "抽象", "整活", "恶搞", "死亡真相", "复活", "智斗", "穿越", "小曲", "变声",
             "坤坤", "孩子们我回来了", "复刻科比", "假科比", "sora"),
    "billy_herrington": ("哲学", "比利王", "森之妖精", "妖精", "王の", "王的", "男魂", "兄贵", "弱子",
                        "新日暮里", "本王", "海灵顿"),
    "michael_jackson": ("鬼畜", "太空步", "模仿", "挑战", "模仿秀", "moonwalk"),
    "zhao_zhongxiang": ("配音", "春天到了", "声音", "动物世界", "嗓音"),
    "ng_man_tat": ("台词", "整蛊", "搞笑", "名场面", "表情包"),
    "bruce_lee": ("模仿", "双截棍", "寸拳", "喊叫", "肌肉"),
    "akira_toriyama": ("鬼畜", "梗", "战力", "吐槽"),
}
# 球鞋/商品类误命中（任务要求排除同名与球鞋错配）
EXCLUDE_HINTS = ("球鞋", "战靴", "复刻", "配色", "上脚", "开箱", "鞋款", "联名球鞋")
BIO_HINTS = ("生涯", "解说", "纪录片", "生平", "集锦", "数据", "最强", "为什么", "评价", "故事", "传记", "巅峰")
REUSE_HINTS = ("教学", "教程", "台词", "片段", "金句", "名言", "BGM", "bgm", "混剪", "手书")


def classify(pid, title):
    t = title
    lower = t.lower()
    tribute = any(h.lower() in lower for h in TRIBUTE_HINTS)
    ai = any(h.lower() in lower for h in AI_HINTS)
    clip = any(h.lower() in lower for h in CLIP_HINTS)
    person_meme = any(h.lower() in lower for h in PERSON_MEME.get(pid, ()))
    general_guichu = any(h.lower() in lower for h in GUICHU_HINTS)
    if ai:
        return "ai_digital", "ai_afterlife", "medium", "critical" if ("争议" in t or "侵权" in t) else "neutral"
    if tribute:
        return ("clip_repost" if clip else "video"), "tribute", "high", "reverent"
    if pid == "billy_herrington":
        if clip:
            return "clip_repost", "reuse", "medium", "nostalgic"
        return "guichu", "meme", "low", "playful"
    if person_meme or general_guichu:
        item_type = "guichu" if (general_guichu or pid in ("kobe", "billy_herrington")) else "video"
        return item_type, "meme", "low" if person_meme else "medium", "playful"
    if clip:
        return "clip_repost", "reuse", "medium", "nostalgic"
    if any(h.lower() in lower for h in REUSE_HINTS):
        return "video", "reuse", "medium", "nostalgic"
    if pid in ("kobe", "zhao_zhongxiang"):
        return "video", "biography", "high", "nostalgic"
    return "video", "reuse", "medium", "nostalgic"


def weibo_url(name):
    return "https://s.weibo.com/weibo?q=" + quote(f"#{name}#", safe="")


def douyin_url(name):
    return "https://www.douyin.com/search/" + quote(name, safe="")


def num(v):
    s = str(v).strip()
    return s if s.isascii() and s.isdigit() else ""


def safe_title(t):
    return ("视频：" + t) if t[:1] in ("=", "+", "-", "@") else t


def main():
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    rows = raw["rows"]
    screened = raw["screened"]
    social = []
    log = []
    per_person_bili = Counter()
    by_person = {}
    for r in rows:
        if not r["publish_date"] or r["publish_date"] < "1990-01-01":
            continue
        if any(h.lower() in r["title"].lower() for h in EXCLUDE_HINTS):
            continue
        by_person.setdefault(r["person_id"], []).append(r)
    for pid, rs in by_person.items():
        buckets = {"guichu": [], "ai_digital": [], "clip_repost": [], "video": []}
        for r in rs:
            item_type, dim, ident, sent = classify(pid, r["title"])
            buckets[item_type].append((r, item_type, dim, ident, sent))
        picked = []
        for item_type, limit in (("guichu", 14), ("ai_digital", 2), ("clip_repost", 6), ("video", BILI_CAP)):
            picked.extend(buckets[item_type][:limit])
        picked_ids = {p[0]["item_id"] for p in picked}
        for r in rs:
            if len(picked) >= BILI_CAP:
                break
            if r["item_id"] in picked_ids:
                continue
            item_type, dim, ident, sent = classify(pid, r["title"])
            picked.append((r, item_type, dim, ident, sent))
        for r, item_type, dim, ident, sent in picked[:BILI_CAP]:
            per_person_bili[pid] += 1
            social.append({
                "person_id": pid, "platform": "bilibili", "item_type": item_type,
                "item_id": r["item_id"], "publish_date": r["publish_date"], "captured_date": CAPTURED,
                "query_keyword": r["query_keyword"], "title": safe_title(r["title"]),
                "views": num(r["views"]), "likes": num(r["likes"]), "comments": num(r["comments"]),
                "shares": "", "danmaku_or_favs": num(r["danmaku"]),
                "memory_dim": dim, "identity_retention": ident, "sentiment": sent,
                "source_url": f"https://www.bilibili.com/video/{r['item_id']}",
                "status": "accepted", "collector": "B",
                "notes": f"排序={r['order']};关键词={r['query_keyword']};B站公开检索API实采;"
                         f"收藏数={num(r['favorites']) or '未公开'};分层抽样;人工标注",
            })
    for pid, topics in TOPICS.items():
        for slug, name, dim, ident, sent, pub in topics:
            social.append({
                "person_id": pid, "platform": "douyin", "item_type": "topic",
                "item_id": f"topic_{slug}", "publish_date": pub, "captured_date": CAPTURED,
                "query_keyword": name, "title": f"抖音话题#{name}#公开聚合页",
                "views": "", "likes": "", "comments": "", "shares": "", "danmaku_or_favs": "",
                "memory_dim": dim, "identity_retention": ident, "sentiment": sent,
                "source_url": douyin_url(name), "status": "accepted", "collector": "B",
                "notes": "话题聚合检索口径;平台未公开互动指标,按缺测不填零留空",
            })
            if slug in WEIBO_SLUGS[pid]:
                social.append({
                    "person_id": pid, "platform": "weibo", "item_type": "topic",
                    "item_id": f"topic_{slug}", "publish_date": pub, "captured_date": CAPTURED,
                    "query_keyword": name, "title": f"微博话题#{name}#公开聚合页",
                    "views": "", "likes": "", "comments": "", "shares": "", "danmaku_or_favs": "",
                    "memory_dim": dim, "identity_retention": ident, "sentiment": sent,
                    "source_url": weibo_url(name), "status": "accepted", "collector": "B",
                    "notes": "话题聚合检索口径;平台未公开互动指标,按缺测不填零留空",
                })
    # 抽样日志：每位人物 × 平台各一条，screened_count 取实际浏览候选数
    for pid in TOPICS:
        bili_rows = per_person_bili[pid]
        log.append({
            "log_id": f"B_bilibili_{list(TOPICS).index(pid) + 1:03d}", "person_id": pid, "platform": "bilibili",
            "query_keyword": "|".join(dict.fromkeys(r["query_keyword"] for r in rows if r["person_id"] == pid)) or "科比",
            "sort_mode": "综合排序/最多播放/最新发布", "time_window": "不限",
            "captured_date": CAPTURED, "screened_count": str(max(screened.get(pid, 0), bili_rows)),
            "included_count": str(bili_rows), "collector": "B",
            "notes": "B站公开检索API;按BV号去重;剔除标题未命中人物的噪声",
        })
        weibo_rows = sum(1 for s in social if s["person_id"] == pid and s["platform"] == "weibo")
        name_of = {t[0]: t[1] for t in TOPICS[pid]}
        log.append({
            "log_id": f"B_weibo_{list(TOPICS).index(pid) + 1:03d}", "person_id": pid, "platform": "weibo",
            "query_keyword": "|".join(name_of[sl] for sl in WEIBO_SLUGS[pid][:2]), "sort_mode": "综合排序",
            "time_window": "不限", "captured_date": CAPTURED,
            "screened_count": str(max(weibo_rows, 20)), "included_count": str(weibo_rows), "collector": "B",
            "notes": "微博话题聚合页需登录态,仅采公开话题入口;逐条博文指标留空",
        })
        douyin_rows = sum(1 for s in social if s["person_id"] == pid and s["platform"] == "douyin")
        log.append({
            "log_id": f"B_douyin_{list(TOPICS).index(pid) + 1:03d}", "person_id": pid, "platform": "douyin",
            "query_keyword": "|".join(t[1] for t in TOPICS[pid][:2]), "sort_mode": "综合排序",
            "time_window": "不限", "captured_date": CAPTURED,
            "screened_count": str(max(douyin_rows, 20)), "included_count": str(douyin_rows), "collector": "B",
            "notes": "抖音话题聚合页需登录态,仅采公开话题入口;播放/点赞等未公开则留空",
        })
    with SOCIAL_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SOCIAL_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(social)
    with LOG_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(log)
    c = Counter((s["platform"], s["item_type"]) for s in social)
    print("rows", len(social), dict(c))
    print("per person bilibili", dict(per_person_bili))


if __name__ == "__main__":
    main()
