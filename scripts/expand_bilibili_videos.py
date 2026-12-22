"""Expand Bilibili public video corpus across all 30 focus figures.

Uses only documented public, zero-login Bilibili read-only endpoints:
- https://api.bilibili.com/x/web-interface/view?bvid=...
- https://api.bilibili.com/x/web-interface/archive/related?bvid=...
- https://api.bilibili.com/x/web-interface/wbi/search/type?...

Outputs:
- data/raw/bilibili_videos/expanded_videos.jsonl  (raw JSONL provenance)
- data/clean/bilibili_videos_expanded.csv         (deduplicated clean video table, privacy-safe: no uploader UID)
- data/clean/bilibili_expansion_log.csv           (per-person expansion provenance log)

Supports --people pid1,pid2 and --target N for testing or incremental runs,
and automatically resumes from existing JSONL checkpoints.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROSTER_PATH = ROOT / "data" / "meta" / "focus_roster.csv"
EXISTING_SOCIAL = ROOT / "scratch" / "social_accepted.csv"
RAW_DIR = ROOT / "data" / "raw" / "bilibili_videos"
CLEAN_DIR = ROOT / "data" / "clean"

# 30 focus figures partitioned into 3 disjoint 10-person groups for conflict-free A/B/C parallel execution.
GROUPS: dict[str, list[str]] = {
    "A": [
        "leslie_cheung", "wong_ka_kui", "anita_mui", "teresa_teng",
        "kathy_chow", "ryuichi_sakamoto", "ken_takakura",
        "yao_beina", "alien_huang", "khalil_fong",
    ],
    "B": [
        "kobe", "billy_herrington", "zhao_zhongxiang", "michael_jackson",
        "akira_toriyama", "ng_man_tat", "bruce_lee",
        "coco_lee", "qiao_renliang", "mocha_official",
    ],
    "C": [
        "zhang_xuefeng", "ref038", "yuan_longping", "deng_jiaxian",
        "stephen_hawking", "jin_yong", "qiong_yao", "li_yong",
        "barbie_hsu", "godfrey_gao",
    ],
}

TZ = timezone(timedelta(hours=8))
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
HEADERS = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}

# Strict positive & negative regex patterns on cleaned video titles to prevent false positives.
# Format: person_id -> (positive_regex, negative_regex_or_None, extra_search_keywords)
MATCH_RULES: dict[str, tuple[str, str | None, list[str]]] = {
    "leslie_cheung": (
        r"张国荣|張國榮|leslie\s*cheung|哥哥.{0,8}(演唱会|霸王别姬|风继续吹|倩女幽魂|阿飞正传|春光乍泄|四月一日|愚人节|纪念|告别)",
        None,
        ["张国荣", "张国荣 演唱会", "张国荣 纪念", "张国荣 风继续吹"],
    ),
    "wong_ka_kui": (
        r"黄家驹|黃家駒|家驹|家駒|beyond.{0,12}(海阔天空|光辉岁月|真的爱你|不再犹豫|喜欢你|纪念|墓|演唱会|现场)",
        None,
        ["黄家驹", "黄家驹 海阔天空", "黄家驹 纪念", "Beyond 黄家驹"],
    ),
    "anita_mui": (
        r"梅艳芳|梅艷芳|anita\s*mui|梅姐.{0,8}(演唱会|夕阳之歌|女人花|胭脂扣|纪念|芳华绝代)",
        None,
        ["梅艳芳", "梅艳芳 演唱会", "梅艳芳 夕阳之歌", "梅艳芳 纪念"],
    ),
    "teresa_teng": (
        r"邓丽君|鄧麗君|teresa\s*teng",
        None,
        ["邓丽君", "邓丽君 演唱会", "邓丽君 甜蜜蜜", "邓丽君 虚拟人"],
    ),
    "kathy_chow": (
        r"周海媚",
        None,
        ["周海媚", "周海媚 周芷若", "周海媚 纪念", "周海媚 倚天屠龙记"],
    ),
    "ryuichi_sakamoto": (
        r"坂本龙一|坂本龍一|ryuichi\s*sakamoto",
        None,
        ["坂本龙一", "坂本龙一 圣诞快乐劳伦斯先生", "坂本龙一 末代皇帝", "坂本龙一 纪念"],
    ),
    "ken_takakura": (
        r"高仓健|高倉健|ken\s*takakura",
        None,
        ["高仓健", "高仓健 追捕", "高仓健 千里走单骑", "高仓健 电影"],
    ),
    "kobe": (
        r"科比|牢大|黑曼巴|曼巴精神|mamba\s*out|kobe\s*bryant|孩子们我回来了",
        r"科比[·\s]?梅努|科比[·\s]?怀特|科比[·\s]?布朗|科比[·\s]?巴夫金|梅努",
        ["科比", "牢大", "黑曼巴 科比", "科比 鬼畜", "科比 纪念"],
    ),
    "billy_herrington": (
        r"比利[·\s]?海灵顿|海灵顿|森之妖精|哲学鬼畜|王的陨落|billy\s*herrington",
        None,
        ["比利海灵顿", "森之妖精", "哲学鬼畜 比利", "王的陨落"],
    ),
    "zhao_zhongxiang": (
        r"赵忠祥|趙忠祥",
        None,
        ["赵忠祥", "赵忠祥 动物世界", "赵忠祥 鬼畜", "赵忠祥 AI配音"],
    ),
    "michael_jackson": (
        r"迈克尔[·\s]?杰克逊|邁克爾[·\s]?傑克遜|michael\s*jackson|\bmj\b.{0,12}(太空步|舞蹈|演唱会|鬼畜|纪念|现场|billie|beat\s*it|thriller|smooth)",
        r"迈克尔[·\s]?乔丹|乔丹",
        ["迈克尔杰克逊", "迈克尔杰克逊 演唱会", "迈克尔杰克逊 鬼畜", "迈克尔杰克逊 纪念"],
    ),
    "akira_toriyama": (
        r"鸟山明|鳥山明|akira\s*toriyama",
        None,
        ["鸟山明", "鸟山明 龙珠", "鸟山明 纪念", "鸟山明 阿拉蕾"],
    ),
    "ng_man_tat": (
        r"吴孟达|吳孟達|达叔.{0,10}(周星驰|电影|港片|纪念|去世|配角|重案组|喜剧|演技|悼念)",
        r"达叔传奇|贪玩蓝月|装备回收",
        ["吴孟达", "吴孟达 周星驰", "吴孟达 纪念", "吴孟达 名场面"],
    ),
    "bruce_lee": (
        r"李小龙|李小龍|bruce\s*lee",
        None,
        ["李小龙", "李小龙 截拳道", "李小龙 采访", "李小龙 纪念"],
    ),
    "zhang_xuefeng": (
        r"张雪峰|張雪峰",
        None,
        ["张雪峰", "张雪峰 志愿填报", "张雪峰 考研", "张雪峰 纪念"],
    ),
    "ref038": (
        r"左耳朵耗子|左耳听风|coolshell|酷壳|(?:陈皓|耗子叔).{0,18}(?:酷壳|coolshell|程序员|架构|技术|去世|心梗|纪念|博客|极客|左耳听风|外包|代码|算法|运维|docker|linux|追思|悼念|练级|面试|开发|工程|编程|互联网)|(?:程序员|架构|极客|左耳听风|酷壳|心梗|去世|纪念|悼念|追思).{0,18}(?:陈皓|耗子叔)",
        r"猫大侄|吸引力法则|科学精神篇|如何使用眼睛|微机保护",
        ["左耳朵耗子", "陈皓 酷壳", "左耳听风 耗子叔", "左耳朵耗子 陈皓"],
    ),
    "yuan_longping": (
        r"袁隆平|袁爷爷.{0,10}(水稻|杂交|纪念|去世|禾下|粮食|院士)",
        None,
        ["袁隆平", "袁隆平 纪念", "袁隆平 杂交水稻", "袁爷爷"],
    ),
    "deng_jiaxian": (
        r"邓稼先|鄧稼先",
        None,
        ["邓稼先", "邓稼先 两弹元勋", "邓稼先 奥本海默", "邓稼先 纪念"],
    ),
    "stephen_hawking": (
        r"霍金|stephen\s*hawking",
        r"霍金斯",
        ["霍金", "霍金 时间简史", "霍金 预言", "霍金 纪念"],
    ),
    "jin_yong": (
        r"金庸",
        None,
        ["金庸", "金庸 武侠", "金庸 纪念", "金庸 射雕"],
    ),
    "qiong_yao": (
        r"琼瑶|瓊瑤",
        None,
        ["琼瑶", "琼瑶 还珠格格", "琼瑶 翩然离去", "琼瑶 台词"],
    ),
    "li_yong": (
        r"李咏|李詠",
        r"李咏琪|李咏梅|李咏春|李咏娴|李咏珊|李咏知|李咏薇|李咏志|李咏卟|李咏微|李咏芝|李咏佳|李咏欣|李咏怡",
        ["李咏", "李咏 非常6+1", "李咏 纪念", "李咏 幸运52"],
    ),
    "coco_lee": (
        r"李玟|coco\s*lee|coco.{0,4}李玟",
        r"李玟雨|李玟萱|李玟仪|李玟洁|李玟慧",
        ["李玟", "李玟 演唱会", "AI复活李玟", "李玟 纪念"],
    ),
    "barbie_hsu": (
        r"徐熙媛|大s(?![a-z0-9型弯曲线号])",
        r"大s号|大size|大switch|大steam|大s弯|大s型|大s曲线",
        ["徐熙媛", "大S", "大S 流星花园", "大S 纪念"],
    ),
    "qiao_renliang": (
        r"乔任梁|喬任梁",
        None,
        ["乔任梁", "AI复活乔任梁", "乔任梁 纪念", "乔任梁 歌"],
    ),
    "godfrey_gao": (
        r"高以翔",
        None,
        ["高以翔", "高以翔 王沥川", "AI复活高以翔", "高以翔 纪念"],
    ),
    "yao_beina": (
        r"姚贝娜|姚貝娜",
        None,
        ["姚贝娜", "姚贝娜 红颜劫", "姚贝娜 鱼", "姚贝娜 纪念"],
    ),
    "alien_huang": (
        r"黄鸿升|黃鴻升|小鬼.{0,8}(地球上最浪漫|去世|纪念|滚石|华冈|娱百|黄鸿升)",
        r"小鬼王琳凯|王琳凯",
        ["黄鸿升", "黄鸿升 地球上最浪漫的一首歌", "小鬼 黄鸿升", "黄鸿升 纪念"],
    ),
    "khalil_fong": (
        r"方大同|khalil\s*fong",
        None,
        ["方大同", "方大同 特别的人", "方大同 才二十三", "方大同 纪念"],
    ),
    "mocha_official": (
        r"墨茶official|墨茶.{0,12}(b站|纪念账号|去世|草莓|凉山|up主|数字墓碑|赛博|事件|悼念)|b站纪念账号",
        r"墨茶色|墨茶颜|墨茶绿|水墨茶",
        ["墨茶Official", "墨茶 B站", "B站纪念账号 墨茶", "墨茶 纪念"],
    ),
}

CLEAN_FIELDS = [
    "person_id",
    "name_zh",
    "primary_owner",
    "bvid",
    "cid",
    "publish_date",
    "captured_date",
    "duration_sec",
    "tname",
    "title",
    "views",
    "likes",
    "comments",
    "shares",
    "coins",
    "favorites",
    "danmaku",
    "discovery_source",
    "query_or_seed",
    "source_url",
]


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    s = html.unescape(re.sub(r"<[^>]+>", "", str(text)))
    s = re.sub(r"[\r\n\t]+", " ", s).strip()
    if s.startswith(("=", "+", "-", "@")):
        s = "'" + s
    return s


def matches_person(person_id: str, title: str) -> bool:
    pos, neg, _ = MATCH_RULES[person_id]
    t = title.lower()
    if not re.search(pos, t, flags=re.IGNORECASE):
        return False
    if neg and re.search(neg, t, flags=re.IGNORECASE):
        return False
    return True


def parse_pub_date(ts: int | str | None) -> str:
    try:
        t = int(ts or 0)
        if t <= 0:
            return ""
        return datetime.fromtimestamp(t, TZ).date().isoformat()
    except Exception:
        return ""


def today_shanghai() -> str:
    return datetime.now(TZ).date().isoformat()


def fetch_json(url: str, retries: int = 3, base_backoff: float = 2.0) -> tuple[dict | None, str]:
    last_status = "error"
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.load(resp), "ok"
        except urllib.error.HTTPError as e:
            last_status = f"http_{e.code}"
            if e.code in (412, 429):
                time.sleep(base_backoff * (attempt + 1))
                continue
            if e.code in (500, 502, 503, 504):
                time.sleep(base_backoff * (attempt + 1))
                continue
            return None, last_status
        except Exception:
            last_status = "network_error"
            time.sleep(base_backoff * (attempt + 1))
    return None, last_status


def parse_duration(raw) -> str:
    if isinstance(raw, int):
        return str(max(0, raw))
    if isinstance(raw, str):
        raw = raw.strip()
        if raw.isdigit():
            return raw
        parts = raw.split(":")
        if all(p.isdigit() for p in parts) and len(parts) in (2, 3):
            sec = 0
            for p in parts:
                sec = sec * 60 + int(p)
            return str(sec)
    return ""


def to_int_str(v) -> str:
    if isinstance(v, bool) or v is None:
        return ""
    if isinstance(v, int):
        return str(max(0, v))
    s = str(v).strip()
    return s if s.isdigit() else ""


def record_from_archive_obj(
    pid: str,
    roster_row: dict,
    obj: dict,
    captured_date: str,
    discovery_source: str,
    query_or_seed: str,
) -> dict | None:
    bvid = (obj.get("bvid") or "").strip()
    if not re.match(r"^BV[0-9A-Za-z]{10}$", bvid):
        return None
    title = clean_text(obj.get("title"))
    if not title or not matches_person(pid, title):
        return None
    pub_date = parse_pub_date(obj.get("pubdate"))
    if not pub_date:
        return None
    st = obj.get("stat") or {}
    cid = to_int_str(obj.get("cid"))
    return {
        "person_id": pid,
        "name_zh": roster_row["name_zh"],
        "primary_owner": roster_row["primary_owner"],
        "bvid": bvid,
        "cid": cid,
        "publish_date": pub_date,
        "captured_date": captured_date,
        "duration_sec": parse_duration(obj.get("duration")),
        "tname": clean_text(obj.get("tname") or obj.get("tnamev2")),
        "title": title[:120],
        "views": to_int_str(st.get("view")),
        "likes": to_int_str(st.get("like")),
        "comments": to_int_str(st.get("reply")),
        "shares": to_int_str(st.get("share")),
        "coins": to_int_str(st.get("coin")),
        "favorites": to_int_str(st.get("favorite")),
        "danmaku": to_int_str(st.get("danmaku")),
        "discovery_source": discovery_source,
        "query_or_seed": query_or_seed,
        "source_url": f"https://www.bilibili.com/video/{bvid}",
    }


def record_from_search_obj(
    pid: str,
    roster_row: dict,
    obj: dict,
    captured_date: str,
    query: str,
    order: str,
) -> dict | None:
    bvid = (obj.get("bvid") or "").strip()
    if not re.match(r"^BV[0-9A-Za-z]{10}$", bvid):
        return None
    title = clean_text(obj.get("title"))
    if not title or not matches_person(pid, title):
        return None
    pub_date = parse_pub_date(obj.get("pubdate"))
    if not pub_date:
        return None
    return {
        "person_id": pid,
        "name_zh": roster_row["name_zh"],
        "primary_owner": roster_row["primary_owner"],
        "bvid": bvid,
        "cid": "",
        "publish_date": pub_date,
        "captured_date": captured_date,
        "duration_sec": parse_duration(obj.get("duration")),
        "tname": clean_text(obj.get("typename")),
        "title": title[:120],
        "views": to_int_str(obj.get("play")),
        "likes": to_int_str(obj.get("like")),
        "comments": to_int_str(obj.get("review")),
        "shares": "",
        "coins": "",
        "favorites": to_int_str(obj.get("favorites")),
        "danmaku": to_int_str(obj.get("video_review")),
        "discovery_source": f"search_{order}",
        "query_or_seed": query,
        "source_url": f"https://www.bilibili.com/video/{bvid}",
    }


def load_roster() -> dict[str, dict]:
    with ROSTER_PATH.open(encoding="utf-8-sig", newline="") as f:
        return {r["person_id"]: r for r in csv.DictReader(f)}


def load_existing_seeds() -> dict[str, list[dict]]:
    seeds: dict[str, list[dict]] = {}
    if not EXISTING_SOCIAL.exists():
        return seeds
    with EXISTING_SOCIAL.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["platform"] == "bilibili" and re.match(r"^BV[0-9A-Za-z]{10}$", r["item_id"]):
                seeds.setdefault(r["person_id"], []).append(r)
    for pid, rows in seeds.items():
        rows.sort(
            key=lambda x: (int(x.get("danmaku_or_favs") or 0), int(x.get("views") or 0)),
            reverse=True,
        )
    return seeds


def load_checkpoint(raw_jsonl: Path) -> dict[tuple[str, str], dict]:
    records: dict[tuple[str, str], dict] = {}
    if not raw_jsonl.exists():
        return records
    with raw_jsonl.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if not matches_person(rec["person_id"], rec.get("title", "")):
                    continue
                key = (rec["person_id"], rec["bvid"])
                # Prefer records with cid populated
                if key not in records or (rec.get("cid") and not records[key].get("cid")):
                    records[key] = rec
            except Exception:
                continue
    return records


def append_jsonl(raw_jsonl: Path, recs: list[dict]) -> None:
    if not recs:
        return
    raw_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with raw_jsonl.open("a", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_clean_outputs(
    records: dict[tuple[str, str], dict],
    logs: list[dict],
    clean_csv: Path,
    log_csv: Path,
) -> None:
    # Deduplicate globally by bvid (keep highest views/danmaku or earliest owner assignment;
    # prefer keeping person_id where title matches cleanly)
    by_bvid: dict[str, dict] = {}
    for (_, bvid), rec in sorted(records.items()):
        if not matches_person(rec["person_id"], rec["title"]):
            continue
        if bvid not in by_bvid:
            by_bvid[bvid] = rec
        else:
            # Prefer record with cid and fuller stats
            cur = by_bvid[bvid]
            if (rec.get("cid") and not cur.get("cid")) or (
                int(rec.get("danmaku") or 0) > int(cur.get("danmaku") or 0)
            ):
                by_bvid[bvid] = rec

    rows = sorted(
        by_bvid.values(),
        key=lambda r: (r["person_id"], -int(r.get("danmaku") or 0), -int(r.get("views") or 0), r["bvid"]),
    )
    clean_csv.parent.mkdir(parents=True, exist_ok=True)
    with clean_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CLEAN_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CLEAN_FIELDS})

    if logs:
        log_fields = [
            "person_id",
            "name_zh",
            "captured_date",
            "existing_valid_seeds",
            "bfs_visited_seeds",
            "bfs_screened",
            "search_requests",
            "search_screened",
            "final_unique_videos",
            "videos_with_cid",
            "videos_with_danmaku_gt0",
            "sum_reported_danmaku",
        ]
        with log_csv.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=log_fields)
            w.writeheader()
            for lr in logs:
                w.writerow(lr)


def main() -> None:
    parser = argparse.ArgumentParser(description="Expand Bilibili public video corpus across focus figures.")
    parser.add_argument("--group", choices=["A", "B", "C"], help="Assigned member group (10 figures each, conflict-free output)")
    parser.add_argument("--people", help="Comma-separated person_ids to process (overrides --group)")
    parser.add_argument("--target", type=int, default=200, help="Target unique videos per person (default: 200)")
    parser.add_argument("--max-bfs-seeds", type=int, default=35, help="Max BFS seed videos per person (default: 35)")
    parser.add_argument("--skip-search", action="store_true", help="Skip wbi/search/type supplement")
    parser.add_argument("--hydrate-missing-cid", action="store_true", default=True, help="Resolve cid via view API")
    args = parser.parse_args()

    suffix = f"_{args.group}" if args.group else "_expanded"
    raw_jsonl = RAW_DIR / f"bilibili_videos{suffix}.jsonl"
    clean_csv = CLEAN_DIR / f"bilibili_videos{suffix}.csv"
    log_csv = CLEAN_DIR / f"bilibili_expansion_log{suffix}.csv"

    roster = load_roster()
    existing_seeds = load_existing_seeds()
    records = load_checkpoint(raw_jsonl)
    captured_date = today_shanghai()

    if args.people:
        target_pids = [p.strip() for p in args.people.split(",") if p.strip()]
    elif args.group:
        target_pids = list(GROUPS[args.group])
    else:
        target_pids = list(roster.keys())
    logs: list[dict] = []

    print(
        f"Starting expansion (group={args.group or 'ALL'}) for {len(target_pids)} figures "
        f"| target={args.target}/person | loaded={len(records)} cached",
        flush=True,
    )

    consec_throttle = 0
    throttled_stop = False

    def _track_throttle(status: str) -> bool:
        nonlocal consec_throttle, throttled_stop
        if status in ("http_412", "http_429"):
            consec_throttle += 1
            if consec_throttle >= 3:
                throttled_stop = True
                print(
                    f"Circuit-breaker triggered after {consec_throttle} consecutive rate-limit responses "
                    f"({status}); saving checkpoint and stopping politely.",
                    flush=True,
                )
                return True
        else:
            consec_throttle = 0
        return False

    for idx, pid in enumerate(target_pids, 1):
        if throttled_stop:
            break
        rrow = roster[pid]
        person_bvids = {bvid for (p, bvid) in records if p == pid}
        seed_rows = existing_seeds.get(pid, [])
        valid_seed_bvs = [s["item_id"] for s in seed_rows if matches_person(pid, clean_text(s["title"]))]

        # Ensure valid existing seeds are hydrated via view API so we have cid + full stat (shares/coins/favorites)
        bfs_queue: deque[str] = deque(valid_seed_bvs)
        visited: set[str] = set()
        new_batch: list[dict] = []
        bfs_screened = 0
        search_reqs = 0
        search_screened = 0

        # Hydrate top valid seeds first if not yet in checkpoint with cid
        for bv in valid_seed_bvs:
            if throttled_stop:
                break
            if (pid, bv) in records and records[(pid, bv)].get("cid"):
                continue
            vd, st = fetch_json(f"https://api.bilibili.com/x/web-interface/view?bvid={bv}")
            time.sleep(0.18)
            if _track_throttle(st):
                break
            if vd and vd.get("code") == 0 and vd.get("data"):
                rec = record_from_archive_obj(pid, rrow, vd["data"], captured_date, "existing_seed_view", bv)
                if rec:
                    records[(pid, bv)] = rec
                    person_bvids.add(bv)
                    new_batch.append(rec)

        # Phase 1: BFS via archive/related
        while bfs_queue and len(visited) < args.max_bfs_seeds and len(person_bvids) < args.target and not throttled_stop:
            seed_bv = bfs_queue.popleft()
            if seed_bv in visited:
                continue
            visited.add(seed_bv)
            rd, st = fetch_json(f"https://api.bilibili.com/x/web-interface/archive/related?bvid={seed_bv}")
            time.sleep(0.20)
            if _track_throttle(st):
                break
            if not rd or rd.get("code") != 0:
                continue
            items = rd.get("data") or []
            bfs_screened += len(items)
            # Prioritize high-danmaku/high-view matched items for deeper BFS
            matched_here = []
            for item in items:
                rec = record_from_archive_obj(pid, rrow, item, captured_date, "related_bfs", seed_bv)
                if not rec:
                    continue
                matched_here.append(rec)
                if rec["bvid"] not in person_bvids:
                    records[(pid, rec["bvid"])] = rec
                    person_bvids.add(rec["bvid"])
                    new_batch.append(rec)
            matched_here.sort(key=lambda x: (int(x["danmaku"] or 0), int(x["views"] or 0)), reverse=True)
            for rec in matched_here[:10]:
                if rec["bvid"] not in visited:
                    bfs_queue.append(rec["bvid"])

        # Phase 2: Search supplement if still below target
        if not args.skip_search and len(person_bvids) < args.target and not throttled_stop:
            _, _, kws = MATCH_RULES[pid]
            for kw in kws:
                if len(person_bvids) >= args.target or throttled_stop:
                    break
                for order in ("click", "dm", "totalrank"):
                    if len(person_bvids) >= args.target or throttled_stop:
                        break
                    for page in (1, 2):
                        if len(person_bvids) >= args.target or throttled_stop:
                            break
                        q = urllib.parse.urlencode({
                            "search_type": "video",
                            "keyword": kw,
                            "page": page,
                            "order": order,
                            "page_size": 40,
                        })
                        sd, st = fetch_json("https://api.bilibili.com/x/web-interface/wbi/search/type?" + q, retries=2, base_backoff=4.0)
                        search_reqs += 1
                        time.sleep(1.2)
                        if _track_throttle(st):
                            break
                        if not sd or sd.get("code") != 0:
                            break
                        res = (sd.get("data") or {}).get("result") or []
                        if not res:
                            # Soft throttle or no more pages
                            break
                        search_screened += len(res)
                        added_page = 0
                        for obj in res:
                            rec = record_from_search_obj(pid, rrow, obj, captured_date, kw, order)
                            if rec and rec["bvid"] not in person_bvids:
                                records[(pid, rec["bvid"])] = rec
                                person_bvids.add(rec["bvid"])
                                new_batch.append(rec)
                                added_page += 1
                        if added_page == 0:
                            break

        # Phase 3: Hydrate any search-sourced records missing cid via view API
        if args.hydrate_missing_cid and not throttled_stop:
            missing_cid_bvs = [
                bvid for (p, bvid), r in records.items()
                if p == pid and not r.get("cid")
            ]
            for bv in missing_cid_bvs:
                if throttled_stop:
                    break
                vd, st = fetch_json(f"https://api.bilibili.com/x/web-interface/view?bvid={bv}")
                time.sleep(0.18)
                if _track_throttle(st):
                    break
                if vd and vd.get("code") == 0 and vd.get("data"):
                    old = records[(pid, bv)]
                    rec = record_from_archive_obj(
                        pid, rrow, vd["data"], captured_date,
                        old.get("discovery_source", "search_view"),
                        old.get("query_or_seed", bv),
                    )
                    if rec:
                        records[(pid, bv)] = rec
                        new_batch.append(rec)

        append_jsonl(raw_jsonl, new_batch)

        pid_recs = [r for (p, _), r in records.items() if p == pid]
        with_cid = sum(1 for r in pid_recs if r.get("cid"))
        dm_gt0 = sum(1 for r in pid_recs if int(r.get("danmaku") or 0) > 0)
        dm_sum = sum(int(r.get("danmaku") or 0) for r in pid_recs)
        logs.append({
            "person_id": pid,
            "name_zh": rrow["name_zh"],
            "captured_date": captured_date,
            "existing_valid_seeds": len(valid_seed_bvs),
            "bfs_visited_seeds": len(visited),
            "bfs_screened": bfs_screened,
            "search_requests": search_reqs,
            "search_screened": search_screened,
            "final_unique_videos": len(pid_recs),
            "videos_with_cid": with_cid,
            "videos_with_danmaku_gt0": dm_gt0,
            "sum_reported_danmaku": dm_sum,
        })
        print(
            f"[{idx:02d}/{len(target_pids):02d}] {pid:18s} ({rrow['name_zh']}): "
            f"videos={len(pid_recs):3d} (cid={with_cid:3d}, dm>0={dm_gt0:3d}, sum_dm={dm_sum:,}) "
            f"[bfs={len(visited)}/{bfs_screened}, search={search_reqs}/{search_screened}]",
            flush=True,
        )

    write_clean_outputs(records, logs, clean_csv, log_csv)
    print(f"DONE: wrote {clean_csv} and {log_csv}", flush=True)


if __name__ == "__main__":
    main()
