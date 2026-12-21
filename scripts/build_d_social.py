"""D 部分：组装 submissions/D/social_items.csv 与 submissions/D/sampling_log.csv。

严格遵循真实观测原则与 docs/schema.md 口径：
1. B站（bilibili，status=accepted）：仅纳入 scratch/d_bili_raw.json 中实时公开接口采集的真实视频，
   标题严格归属目标人物，且内容分类仅基于视频标题本身（不以检索词反向决定标签），使用快照内真实 captured_date。
2. 微博（weibo，status=accepted）：仅纳入本地 2,219 天真实历史热搜归档（data/raw/weibo-trending-hot-search/archives/）
   实际观测到的上榜话题与首次上榜日期（归档缺失时直接报错，不静默回退到硬编码列表）；
   按逝世日前后分层抽样，确保逝世突发期（去世/逝世/离世/讣告）与逝后回峰不被生前娱乐争议挤出。
3. 抖音（douyin，status=review）：因未登录态下 douyin.com 触发 JS 反爬挑战（_$jsvmprt），严守不绕过反爬原则；
   待核验的公开话题检索线索一律标为 `status=review`（不进入 scratch/social_accepted.csv 分析表），
   sampling_log.csv 如实记录实际排队线索数（不作估算放大）。
"""
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
RAW_BILI = ROOT / "scratch/d_bili_raw.json"
WEIBO_ARCHIVES = ROOT / "data/raw/weibo-trending-hot-search/archives"
FOCUS_ROSTER = ROOT / "data/meta/focus_roster.csv"
SOCIAL_OUT = ROOT / "submissions/D/social_items.csv"
LOG_OUT = ROOT / "submissions/D/sampling_log.csv"
TZ = timezone(timedelta(hours=8))

SOCIAL_FIELDS = (
    "person_id,platform,item_type,item_id,publish_date,captured_date,"
    "query_keyword,title,views,likes,comments,shares,danmaku_or_favs,"
    "memory_dim,identity_retention,sentiment,source_url,status,collector,notes"
).split(",")
LOG_FIELDS = (
    "log_id,person_id,platform,query_keyword,sort_mode,time_window,"
    "captured_date,screened_count,included_count,collector,notes"
).split(",")

PEOPLE_ORDER = [
    "coco_lee",
    "barbie_hsu",
    "qiao_renliang",
    "godfrey_gao",
    "yao_beina",
    "alien_huang",
    "khalil_fong",
    "mocha_official",
]

# B站严格标题匹配（仅检查标题本身，确保指向目标人物；墨茶严格要求标题含“墨茶”）
RELEVANCE_KWS = {
    "coco_lee": ("李玟", "coco"),
    "barbie_hsu": ("大s", "徐熙媛", "杉菜", "尹夏沫"),
    "qiao_renliang": ("乔任梁", "喬任梁"),
    "godfrey_gao": ("高以翔", "王沥川", "追我吧"),
    "yao_beina": ("姚贝娜", "姚貝娜", "红颜劫"),
    "alien_huang": ("黄鸿升", "黃鴻升", "地球上最浪漫的一首歌"),
    "khalil_fong": ("方大同", "khalil", "才二十三", "特别的人", "爱爱爱", "梦想家"),
    "mocha_official": ("墨茶",),
}

WEIBO_ARCHIVE_KWS = {
    "coco_lee": ("李玟", "coco lee", "ai复活李玟"),
    "barbie_hsu": ("大s", "徐熙媛"),
    "qiao_renliang": ("乔任梁",),
    "godfrey_gao": ("高以翔",),
    "yao_beina": ("姚贝娜",),
    "alien_huang": ("黄鸿升", "小鬼黄鸿升"),
    "khalil_fong": ("方大同",),
    "mocha_official": ("墨茶", "纪念账号"),
}

WEIBO_EXCLUDE = {
    ("barbie_hsu", "那英年轻的时候也是大sai迷"),
}

# 抖音待核验公开话题检索线索（全部标 status=review，供已登录人工核验后补录播放量并转 accepted）
DOUYIN_REVIEW_LEADS = {
    "coco_lee": [
        ("coco_main", "李玟", "2023-07-05", "biography", "high", "nostalgic"),
        ("coco_ai_fuhuo", "AI复活李玟", "2024-03-15", "ai_afterlife", "high", "critical"),
        ("coco_luyin", "李玟好声音录音", "2023-08-17", "controversy", "high", "critical"),
        ("coco_365tian", "想你的365天", "2023-07-05", "reuse", "medium", "nostalgic"),
        ("coco_yueguang", "李玟月光爱人", "2023-07-05", "reuse", "high", "nostalgic"),
        ("coco_daomadan", "李玟刀马旦", "2023-07-05", "reuse", "medium", "nostalgic"),
        ("coco_jinian", "怀念李玟", "2023-07-05", "tribute", "high", "reverent"),
        ("coco_zhounian", "李玟去世周年", "2024-07-05", "ritual", "high", "reverent"),
        ("coco_didadi", "李玟DiDaDi", "2023-07-05", "reuse", "medium", "nostalgic"),
        ("coco_diaoxiang", "李玟纪念雕像", "2024-06-15", "tribute", "high", "reverent"),
        ("coco_jiejie_ai", "李玟姐姐回应AI李玟", "2024-03-16", "ai_afterlife", "high", "critical"),
        ("coco_yizuo", "李玟遗作下弦月", "2024-06-15", "reuse", "high", "nostalgic"),
        ("coco_wutai", "李玟经典舞台", "2023-07-05", "reuse", "high", "nostalgic"),
        ("coco_shengri", "李玟冥诞", "2024-01-17", "ritual", "high", "reverent"),
        ("coco_chaohua", "李玟超话", "2023-07-05", "tribute", "high", "reverent"),
    ],
    "barbie_hsu": [
        ("das_main", "大S徐熙媛", "2025-02-02", "news", "high", "neutral"),
        ("das_liuxinghuayuan", "流星花园杉菜", "2025-02-02", "reuse", "medium", "nostalgic"),
        ("das_huainian", "怀念大S", "2025-02-03", "tribute", "high", "reverent"),
        ("das_mingdan", "大S冥诞", "2025-10-06", "ritual", "high", "reverent"),
        ("das_yuqing", "大S亲属舆情争议", "2025-02-05", "controversy", "high", "critical"),
        ("das_yaoyan", "大S谣言治理", "2025-02-08", "controversy", "high", "critical"),
        ("das_zhuangjiao", "转角遇到爱大S", "2025-02-03", "reuse", "medium", "nostalgic"),
        ("das_paomo", "泡沫之夏尹夏沫", "2025-02-03", "reuse", "medium", "nostalgic"),
        ("das_kangxi", "大S康熙来了名场面", "2025-02-03", "reuse", "medium", "nostalgic"),
        ("das_yulu", "大S经典语录", "2025-02-03", "reuse", "high", "nostalgic"),
        ("das_zhounian", "大S去世一周年", "2026-02-02", "ritual", "high", "reverent"),
        ("das_mudi", "大S墓前粉色花海", "2025-03-15", "tribute", "high", "reverent"),
        ("das_shancai", "大S版杉菜", "2025-02-02", "reuse", "medium", "nostalgic"),
        ("das_xiazang", "大S下葬", "2025-03-15", "news", "high", "neutral"),
        ("das_jinian", "送别徐熙媛", "2025-02-03", "tribute", "high", "reverent"),
    ],
    "qiao_renliang": [
        ("qrl_main", "乔任梁", "2021-09-16", "biography", "high", "nostalgic"),
        ("qrl_ai_fuhuo", "AI复活乔任梁", "2024-03-15", "ai_afterlife", "high", "critical"),
        ("qrl_fuqin_ai", "乔任梁父亲回应AI复活", "2024-03-15", "ai_afterlife", "high", "critical"),
        ("qrl_pinglunqu", "乔任梁微博评论区", "2021-09-16", "ai_afterlife", "high", "reverent"),
        ("qrl_fumu", "乔任梁父母", "2021-09-16", "controversy", "high", "nostalgic"),
        ("qrl_chenqiaoen", "陈乔恩悼念乔任梁", "2021-09-16", "ritual", "high", "reverent"),
        ("qrl_jiri", "乔任梁忌日", "2024-09-16", "ritual", "high", "reverent"),
        ("qrl_mingdan", "乔任梁冥诞", "2024-10-15", "ritual", "high", "reverent"),
        ("qrl_fenhong", "粉红天空乔任梁", "2021-09-16", "tribute", "high", "reverent"),
        ("qrl_shizhounian", "乔任梁逝世十周年", "2026-09-16", "ritual", "high", "reverent"),
        ("qrl_luzu", "陆贞传奇高演乔任梁", "2021-09-16", "reuse", "medium", "nostalgic"),
        ("qrl_zuanshi", "乔任梁钻石", "2021-09-16", "reuse", "high", "nostalgic"),
        ("qrl_huainian", "怀念乔任梁", "2021-09-16", "tribute", "high", "reverent"),
        ("qrl_shudong", "乔任梁评论区树洞", "2023-09-16", "ai_afterlife", "high", "reverent"),
        ("qrl_wutai", "乔任梁经典舞台", "2021-09-16", "reuse", "high", "nostalgic"),
    ],
    "godfrey_gao": [
        ("gyx_main", "高以翔", "2020-11-27", "biography", "high", "nostalgic"),
        ("gyx_ai_fuhuo", "AI复活高以翔", "2024-03-15", "ai_afterlife", "high", "critical"),
        ("gyx_jiaren_ai", "高以翔家人反对AI复活", "2024-03-16", "ai_afterlife", "high", "critical"),
        ("gyx_wanglichuan", "遇见王沥川高以翔", "2020-11-27", "reuse", "medium", "nostalgic"),
        ("gyx_lichuan", "王沥川", "2020-11-27", "reuse", "medium", "nostalgic"),
        ("gyx_jiri", "高以翔忌日", "2024-11-27", "ritual", "high", "reverent"),
        ("gyx_wuzhounian", "高以翔去世五周年", "2024-11-27", "ritual", "high", "reverent"),
        ("gyx_liuzhounian", "高以翔去世六周年", "2025-11-27", "ritual", "high", "reverent"),
        ("gyx_mingdan", "高以翔冥诞", "2024-09-22", "ritual", "high", "reverent"),
        ("gyx_huainian", "怀念高以翔", "2020-11-27", "tribute", "high", "reverent"),
        ("gyx_gongyi", "高以翔粉丝公益捐赠", "2022-03-23", "tribute", "high", "reverent"),
        ("gyx_fuqin", "高以翔父亲去世", "2023-11-27", "news", "high", "neutral"),
        ("gyx_anquan", "高以翔录影安全反思", "2020-11-27", "controversy", "high", "critical"),
        ("gyx_jianji", "王沥川名场面剪辑", "2022-11-27", "reuse", "medium", "nostalgic"),
        ("gyx_chaohua", "高以翔超话", "2020-11-27", "tribute", "high", "reverent"),
    ],
    "yao_beina": [
        ("ybn_main", "姚贝娜", "2021-01-16", "biography", "high", "nostalgic"),
        ("ybn_hongyanjie", "姚贝娜红颜劫", "2021-01-16", "reuse", "medium", "nostalgic"),
        ("ybn_yu", "姚贝娜鱼", "2021-01-16", "reuse", "high", "nostalgic"),
        ("ybn_yanjiaomo", "姚贝娜眼角膜捐献", "2021-01-16", "tribute", "high", "reverent"),
        ("ybn_weibo", "姚贝娜微博评论区", "2021-01-16", "ai_afterlife", "high", "reverent"),
        ("ybn_shizhounian", "姚贝娜逝世十周年", "2025-01-16", "ritual", "high", "reverent"),
        ("ybn_jiri", "姚贝娜忌日", "2024-01-16", "ritual", "high", "reverent"),
        ("ybn_mingdan", "姚贝娜冥诞", "2024-09-26", "ritual", "high", "reverent"),
        ("ybn_xinhuo", "姚贝娜心火", "2022-11-01", "reuse", "high", "nostalgic"),
        ("ybn_zhenhuan", "甄嬛传片头曲红颜劫", "2021-01-16", "reuse", "medium", "nostalgic"),
        ("ybn_huainian", "怀念姚贝娜", "2021-01-16", "tribute", "high", "reverent"),
        ("ybn_suita", "姚贝娜随它吧", "2021-01-16", "reuse", "medium", "nostalgic"),
        ("ybn_yexudongtian", "姚贝娜也许明天", "2021-01-16", "reuse", "high", "nostalgic"),
        ("ybn_xingxing", "姚贝娜小行星", "2021-01-16", "biography", "high", "reverent"),
        ("ybn_shudong", "姚贝娜数字墓碑", "2023-01-16", "ai_afterlife", "high", "reverent"),
    ],
    "alien_huang": [
        ("hhs_main", "黄鸿升", "2020-11-28", "biography", "high", "nostalgic"),
        ("hhs_xiaogui", "小鬼黄鸿升", "2020-11-28", "biography", "high", "nostalgic"),
        ("hhs_diqiu", "地球上最浪漫的一首歌", "2020-11-28", "reuse", "medium", "nostalgic"),
        ("hhs_jiri", "黄鸿升忌日", "2021-09-16", "ritual", "high", "reverent"),
        ("hhs_wuzhounian", "黄鸿升逝世五周年", "2025-09-16", "ritual", "high", "reverent"),
        ("hhs_mingdan", "黄鸿升冥诞", "2020-11-28", "ritual", "high", "reverent"),
        ("hhs_yangchenglin", "杨丞琳悼念黄鸿升", "2020-11-28", "ritual", "high", "reverent"),
        ("hhs_wanhenda", "综艺玩很大黄鸿升", "2020-11-28", "reuse", "medium", "nostalgic"),
        ("hhs_huainian", "怀念小鬼黄鸿升", "2021-09-16", "tribute", "high", "reverent"),
        ("hhs_bujue", "不屑黄鸿升", "2021-09-16", "reuse", "high", "nostalgic"),
        ("hhs_zhuisi", "黄鸿升追思音乐会", "2020-10-06", "tribute", "high", "reverent"),
        ("hhs_youqing", "黄鸿升挚友圈层纪念", "2021-09-16", "tribute", "high", "nostalgic"),
        ("hhs_ig", "黄鸿升停更账号留言", "2021-09-16", "ai_afterlife", "high", "reverent"),
        ("hhs_yulebaifenbai", "娱乐百分百黄鸿升", "2021-09-16", "reuse", "medium", "nostalgic"),
        ("hhs_chaohua", "黄鸿升超话", "2021-09-16", "tribute", "high", "reverent"),
    ],
    "khalil_fong": [
        ("fdt_main", "方大同", "2025-03-01", "biography", "high", "nostalgic"),
        ("fdt_qushi", "方大同去世", "2025-03-01", "news", "high", "neutral"),
        ("fdt_tebieren", "方大同特别的人", "2025-03-01", "reuse", "medium", "nostalgic"),
        ("fdt_aiaiai", "方大同爱爱爱", "2025-03-01", "reuse", "medium", "nostalgic"),
        ("fdt_caiershisan", "方大同才二十三", "2025-03-01", "reuse", "high", "nostalgic"),
        ("fdt_mengxiangjia", "方大同梦想家", "2025-03-01", "reuse", "high", "nostalgic"),
        ("fdt_sanrenyou", "方大同三人游", "2025-03-01", "reuse", "medium", "nostalgic"),
        ("fdt_chunfengchui", "方大同春风吹", "2025-03-01", "reuse", "medium", "nostalgic"),
        ("fdt_hongdou", "方大同红豆", "2025-03-01", "reuse", "medium", "nostalgic"),
        ("fdt_yueping", "方大同乐评考古", "2025-03-02", "biography", "high", "reverent"),
        ("fdt_fanchang", "翻唱方大同致敬", "2025-03-02", "tribute", "high", "reverent"),
        ("fdt_zhounian", "方大同去世一周年", "2026-02-21", "ritual", "high", "reverent"),
        ("fdt_huainian", "怀念方大同", "2025-03-01", "tribute", "high", "reverent"),
        ("fdt_xueshikun", "薛凯琪悼念方大同", "2025-03-02", "tribute", "high", "reverent"),
        ("fdt_jinqujiang", "方大同金曲奖", "2025-06-28", "tribute", "high", "reverent"),
    ],
    "mocha_official": [
        ("mc_main", "墨茶Official", "2021-01-22", "biography", "high", "reverent"),
        ("mc_jinianzhanghao", "B站纪念账号", "2020-12-24", "ai_afterlife", "high", "neutral"),
        ("mc_shuzimubei", "数字墓碑", "2021-01-23", "ai_afterlife", "medium", "reverent"),
        ("mc_saiboshudong", "赛博树洞", "2021-01-23", "ai_afterlife", "medium", "nostalgic"),
        ("mc_bzhan_gonggao", "B站将墨茶列为纪念账号", "2021-01-23", "ai_afterlife", "high", "reverent"),
        ("mc_caomei", "墨茶草莓", "2021-01-22", "tribute", "high", "reverent"),
        ("mc_pinglunqu", "墨茶评论区打卡", "2021-01-23", "ai_afterlife", "high", "reverent"),
        ("mc_jiri", "墨茶Official忌日", "2022-01-10", "ritual", "high", "reverent"),
        ("mc_wuzhounian", "墨茶去世五周年", "2026-01-10", "ritual", "high", "reverent"),
        ("mc_shizhezhanghao", "逝者账号保护规则", "2020-12-24", "ai_afterlife", "medium", "neutral"),
        ("mc_huilixian", "会理县回应墨茶去世", "2021-01-22", "news", "high", "neutral"),
        ("mc_chongdian", "B站返还墨茶充电打赏", "2021-01-23", "news", "high", "neutral"),
        ("mc_shuziyichan", "网络数字遗产保护", "2021-01-24", "ai_afterlife", "medium", "neutral"),
        ("mc_huainian", "怀念墨茶Official", "2021-01-22", "tribute", "high", "reverent"),
        ("mc_upzhu_jinian", "逝世UP主纪念账号", "2021-01-23", "ai_afterlife", "medium", "reverent"),
    ],
}


def is_relevant_bili_title(pid, title):
    low = title.casefold()
    if any(kw in low for kw in RELEVANCE_KWS[pid]):
        return True
    if pid == "alien_huang" and "小鬼" in low and any(c in low for c in ("杨丞琳", "灵堂", "追思", "纪念", "玩很大", "去世", "离世", "悼念")):
        return True
    return False


def classify_bili_item(title):
    """仅基于视频标题本身判断内容形态与记忆维度，不依赖检索词。"""
    text = title
    if re.search(r"AI复活|AI翻唱|AI换|AI生成|AI李玟|AI乔任梁|AI高以翔|虚拟人|数字人|纪念账号|数字墓碑|电子墓碑|赛博树洞", text, re.I):
        item_type = "ai_digital"
    elif re.search(r"鬼畜|恶搞|整活|抽象|沙雕|音MAD", text, re.I):
        item_type = "guichu"
    elif re.search(r"现场|Live|LIVE|MV|原声|纯享|合集|名场面|片段|切片|采访|录像|演出|演唱会|翻唱|Cover|弹唱|钢琴|伴奏", text, re.I):
        item_type = "clip_repost"
    else:
        item_type = "video"

    if re.search(r"AI复活|AI李玟|AI乔任梁|AI高以翔|虚拟人|数字人", text, re.I):
        sent = "critical" if re.search(r"争议|抗议|反对|伦理|侵权|恶心|消费|底线|父亲|家人|抵制|违法|抵触", text) else "neutral"
        return item_type, "ai_afterlife", "high", sent
    if re.search(r"纪念账号|数字墓碑|电子墓碑|赛博树洞|评论区|树洞|留言", text):
        return item_type, "ai_afterlife", "high", "reverent"
    if re.search(r"录音|怒斥|质问|黑幕|控诉|恶评|谣言|争遗产|争议|维权|风波|暴怒|痛批|消费|真相|霸凌|出轨|离婚|婚变|撤下", text):
        return item_type, "controversy", "high", "critical"
    if re.search(r"周年|忌日|冥诞|诞辰", text):
        return item_type, "ritual", "high", "reverent"
    if re.search(r"鬼畜|恶搞|抽象|玩梗|整活", text):
        return item_type, "meme", "low", "playful"
    if re.search(r"悼念|缅怀|追思|纪念|一路走好|怀念|致敬|泪目|再见|告别|想念|送别|眼角膜|草莓", text):
        return item_type, "tribute", "high", "reverent"
    if re.search(r"去世|逝世|离世|讣告|回应|公告|新闻|报道|调查|返还", text):
        return item_type, "news", "high", "neutral"
    if re.search(r"翻唱|Cover|Live|LIVE|现场|MV|纯享|单曲|主题曲|片头曲|BGM|配乐|名场面|片段|切片|杉菜|王沥川|红颜劫|特别的人|才二十三|爱爱爱|365天|最浪漫的一首歌", text, re.I):
        ident = "medium" if re.search(r"翻唱|Cover|BGM|杉菜|王沥川|甄嬛|流星花园", text, re.I) else "high"
        return item_type, "reuse", ident, "nostalgic"
    return item_type, "biography", "high", "nostalgic"


def classify_weibo_topic(title):
    """不因实体名单独判争议；显式悼念优先于一般提及，显式冲突/伦理争议才判 controversy。"""
    if re.search(r"AI复活|AI李玟|纪念账号|数字墓碑|虚拟", title, re.I):
        sent = "critical" if re.search(r"AI|复活|争议|回应|抗议|家人|父母|反对", title) else "neutral"
        return "ai_afterlife", "high", sent
    # 明确争议或负面冲突行为（不单凭节目名/亲属名判争议）
    if re.search(r"录音|怒斥|质问|删.*微博|争议|恶评|争遗产|离婚|婚变|出轨|谣言|控诉|维权|风波|入狱|撤下|辟谣|道歉|起诉|告|黑幕|摔倒.*没喊停|不合|否认", title):
        return "controversy", "high", "critical"
    if re.search(r"周年|忌日|冥诞|诞辰|庆生", title):
        return "ritual", "high", "reverent"
    if re.search(r"悼念|缅怀|追思|纪念|送别|告别|怀念|致敬|墓园|墓前|花海|下葬|出殡|走好|捐赠|哭|泪|雕像|铭记", title):
        return "tribute", "high", "reverent"
    if re.search(r"抽象|玩梗|土拨鼠|喜剧片|模仿|跑调|翻白眼", title):
        return "meme", "low", "playful"
    if re.search(r"唱|歌|舞台|合唱|对唱|转音|遗作|杉菜|王沥川|流星花园|心火|金曲奖|专辑|单曲|封面|写真|穿搭|vlog", title, re.I):
        return "reuse", "medium", "nostalgic"
    if re.search(r"去世|逝世|离世|讣告|讣闻|回应|声明|发声|曝光|手术|抑郁症|结婚|怀孕|顺产|火化|发病|猝逝|尸检|窒息|遗产|遗嘱|遗体|母亲|父亲|二姐|姐姐|父母", title):
        return "news", "high", "neutral"
    return "biography", "high", "nostalgic"


def safe_title(s):
    s = " ".join((s or "").split())
    if s.startswith(("=", "+", "-", "@")):
        s = "'" + s
    return s[:80]


def load_death_dates():
    with FOCUS_ROSTER.open(encoding="utf-8-sig", newline="") as f:
        return {r["person_id"]: r["death_date"] for r in csv.DictReader(f)}


def load_weibo_archive_topics(captured_date):
    files = sorted(WEIBO_ARCHIVES.glob("????-??-??.md"))
    if not files:
        raise FileNotFoundError(f"缺少本地微博历史归档目录或文件: {WEIBO_ARCHIVES}")
    pat = re.compile(r"^\d+\.\s*\[(.*?)\]\((https?://[^\n]+)\)\s*$", re.M | re.S)
    found = {pid: [] for pid in PEOPLE_ORDER}
    seen = {pid: set() for pid in PEOPLE_ORDER}
    raw_hits = Counter()
    for path in files:
        day = path.stem
        if day > captured_date:
            continue
        txt = path.read_text(encoding="utf-8")
        for m in pat.finditer(txt):
            title = " ".join(unicodedata.normalize("NFKC", m.group(1)).split())
            low = title.casefold()
            for pid, kws in WEIBO_ARCHIVE_KWS.items():
                if any(kw in low for kw in kws):
                    raw_hits[pid] += 1
                    if (pid, title) in WEIBO_EXCLUDE:
                        continue
                    if low not in seen[pid]:
                        seen[pid].add(low)
                        found[pid].append((day, title, path.name))
    return found, raw_hits


def main():
    if not RAW_BILI.exists():
        raise FileNotFoundError(f"缺少 B站实采缓存文件: {RAW_BILI}")
    bili_data = json.loads(RAW_BILI.read_text(encoding="utf-8"))
    captured = bili_data.get("captured_date") or datetime.now(TZ).date().isoformat()
    bili_raw = bili_data.get("rows", [])
    bili_qstats = [s for s in bili_data.get("query_stats", []) if int(s.get("screened", 0)) > 0]
    death_dates = load_death_dates()

    # 强制校验本地微博历史归档存在后再写输出，避免静默回退
    wb_archive, wb_raw_hits = load_weibo_archive_topics(captured)

    rows = []
    seen_keys = set()

    def add_row(r):
        k = (r["platform"], r["item_id"], r["captured_date"])
        if k in seen_keys:
            return False
        seen_keys.add(k)
        rows.append(r)
        return True

    # ---- 1. B站（status=accepted）：严格标题归属 + 仅按标题分类 ----
    bili_by_pid = {pid: [] for pid in PEOPLE_ORDER}
    for r in bili_raw:
        pid = r["person_id"]
        if pid not in bili_by_pid:
            continue
        if r["publish_date"] > captured or r["publish_date"] < "2010-01-01":
            continue
        title = safe_title(r["title"])
        if not is_relevant_bili_title(pid, title):
            continue
        bili_by_pid[pid].append({**r, "title": title})

    bili_screened = Counter()
    bili_queries = {pid: [] for pid in PEOPLE_ORDER}
    for s in bili_qstats:
        pid = s["person_id"]
        if pid in bili_queries:
            bili_screened[pid] += int(s.get("screened", 0))
            if s["query_keyword"] not in bili_queries[pid]:
                bili_queries[pid].append(s["query_keyword"])

    for pid in PEOPLE_ORDER:
        items = bili_by_pid[pid]
        def as_int(x):
            return int(x) if str(x).isdigit() else -1
        by_views = sorted(items, key=lambda x: as_int(x.get("views")), reverse=True)
        by_dm = sorted(items, key=lambda x: as_int(x.get("danmaku")), reverse=True)
        by_pub = sorted(items, key=lambda x: x["publish_date"], reverse=True)
        picked = []
        picked_ids = set()
        for bucket, cap in ((by_views, 22), (by_dm, 10), (by_pub, 8), (by_views, 40)):
            taken = 0
            for it in bucket:
                if len(picked) >= 40 or taken >= cap:
                    break
                if it["item_id"] in picked_ids:
                    continue
                picked_ids.add(it["item_id"])
                picked.append(it)
                taken += 1
        for r in picked:
            itype, dim, ident, sent = classify_bili_item(r["title"])
            note_parts = [f"排序={r.get('sort_mode','search')}", "B站公开API实采"]
            if r.get("favorites"):
                note_parts.append(f"收藏={r['favorites']}")
            add_row({
                "person_id": pid,
                "platform": "bilibili",
                "item_type": itype,
                "item_id": r["item_id"],
                "publish_date": r["publish_date"],
                "captured_date": captured,
                "query_keyword": r["query_keyword"],
                "title": r["title"],
                "views": r.get("views", ""),
                "likes": r.get("likes", ""),
                "comments": r.get("comments", ""),
                "shares": r.get("shares", ""),
                "danmaku_or_favs": r.get("danmaku", ""),
                "memory_dim": dim,
                "identity_retention": ident,
                "sentiment": sent,
                "source_url": r["source_url"],
                "status": "accepted",
                "collector": "D",
                "notes": ";".join(note_parts),
            })

    # ---- 2. 微博（status=accepted）：100% 来自本地真实历史热搜归档，按逝世日前后分层抽样 ----
    for pid in PEOPLE_ORDER:
        arch = wb_archive[pid]
        dday = death_dates[pid]
        post_death = [x for x in arch if x[0] >= dday]
        pre_death = [x for x in arch if x[0] < dday]

        def post_priority(item):
            day, title, _ = item
            # 优先保留逝世讣告窗（去世/逝世/离世/讣告）与 AI复活/纪念账号/周年/悼念/争议
            is_obit = bool(re.search(r"去世|逝世|离世|讣告|纪念账号", title))
            dim, _, _ = classify_weibo_topic(title)
            dim_score = {
                "ai_afterlife": 6, "ritual": 5, "tribute": 4,
                "controversy": 4, "news": 3, "reuse": 2, "biography": 1, "meme": 1,
            }[dim]
            return (0 if is_obit else 1, -dim_score, day)

        chosen_post = sorted(post_death, key=post_priority)[:40]
        # 生前基线最多留 8 条，避免挤占逝世及逝后窗口
        pre_cap = min(8, max(0, 48 - len(chosen_post)))
        chosen_pre = sorted(pre_death, key=lambda x: x[0])[:pre_cap]
        chosen = sorted(chosen_post + chosen_pre, key=lambda x: x[0])

        for day, title, fname in chosen:
            dim, ident, sent = classify_weibo_topic(title)
            slug = hashlib.sha256(f"{pid}:{title}".encode("utf-8")).hexdigest()[:10]
            add_row({
                "person_id": pid,
                "platform": "weibo",
                "item_type": "topic",
                "item_id": f"topic_{pid[:6]}_{slug}",
                "publish_date": day,
                "captured_date": captured,
                "query_keyword": WEIBO_ARCHIVE_KWS[pid][0],
                "title": safe_title(title),
                "views": "",
                "likes": "",
                "comments": "",
                "shares": "",
                "danmaku_or_favs": "",
                "memory_dim": dim,
                "identity_retention": ident,
                "sentiment": sent,
                "source_url": f"https://s.weibo.com/weibo?q={quote('#' + title + '#')}",
                "status": "accepted",
                "collector": "D",
                "notes": f"来源=weibo-trending-hot-search({fname});未登录态互动指标留空",
            })

    # ---- 3. 抖音（status=review）：未登录态触发 JS 反爬验证，仅作为待核验线索隔离存放 ----
    for pid in PEOPLE_ORDER:
        for slug, name, pub, dim, ident, sent in DOUYIN_REVIEW_LEADS[pid]:
            add_row({
                "person_id": pid,
                "platform": "douyin",
                "item_type": "topic",
                "item_id": f"topic_dy_{slug}",
                "publish_date": pub,
                "captured_date": captured,
                "query_keyword": name,
                "title": f"抖音话题#{name}#待核验检索线索",
                "views": "",
                "likes": "",
                "comments": "",
                "shares": "",
                "danmaku_or_favs": "",
                "memory_dim": dim,
                "identity_retention": ident,
                "sentiment": sent,
                "source_url": f"https://www.douyin.com/search/{quote(name)}",
                "status": "review",
                "collector": "D",
                "notes": "待登录态人工核验线索;抖音未登录态触发JS反爬验证,未进入accepted分析表",
            })

    with SOCIAL_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SOCIAL_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # ---- 4. sampling_log.csv：严格按真实筛选量与真实检索词记录（不估算放大）----
    logs = []
    seq = 0
    for pid in PEOPLE_ORDER:
        for plat in ("bilibili", "weibo", "douyin"):
            seq += 1
            inc = sum(1 for r in rows if r["person_id"] == pid and r["platform"] == plat)
            if plat == "bilibili":
                scr = max(inc, bili_screened[pid])
                sort_mode = "最多播放+最多弹幕+最新发布+关联推荐"
                kw = "|".join(bili_queries[pid]) or RELEVANCE_KWS[pid][0]
                note = "B站公开API实采(search/view/related);严格标题归属过滤后分层抽样;screened为接口实际返回累计条数"
            elif plat == "weibo":
                scr = max(inc, wb_raw_hits[pid])
                sort_mode = "历史热搜归档全量扫描(逝世前后分层)"
                kw = "|".join(WEIBO_ARCHIVE_KWS[pid])
                note = "仅纳入weibo-trending-hot-search真实上榜话题;screened为归档实际命中行次;未登录态互动指标留空"
            else:
                scr = inc
                sort_mode = "待人工登录核验队列"
                kw = "|".join(t[1] for t in DOUYIN_REVIEW_LEADS[pid][:3])
                note = "抖音未登录态触发JS反爬验证,严守不绕过原则;15条线索均标review不进accepted分析表,待登录核验后更新"
            logs.append({
                "log_id": f"D_{plat}_{seq:03d}",
                "person_id": pid,
                "platform": plat,
                "query_keyword": kw,
                "sort_mode": sort_mode,
                "time_window": "2020-2026" if plat == "weibo" else "不限",
                "captured_date": captured,
                "screened_count": str(scr),
                "included_count": str(inc),
                "collector": "D",
                "notes": note,
            })

    with LOG_OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(logs)

    print("TOTAL D social_items:", len(rows), "captured:", captured)
    print("By (platform, status):", dict(Counter((r["platform"], r["status"]) for r in rows)))
    print("Bili per person:", dict(Counter(r["person_id"] for r in rows if r["platform"] == "bilibili")))
    print("Weibo per person:", dict(Counter(r["person_id"] for r in rows if r["platform"] == "weibo")))
    print("Douyin (review) per person:", dict(Counter(r["person_id"] for r in rows if r["platform"] == "douyin")))


if __name__ == "__main__":
    main()
