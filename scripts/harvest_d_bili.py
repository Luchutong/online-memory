"""D 部分：调用 B站公开检索及详情/关联接口采集 8 位负责人物的真实视频指标。

只读取公开接口字段，不触碰登录态、Cookie 或普通用户隐私信息。
支持：
- 默认全量运行：按关键词调用 `wbi/search/type` 采集 8 位人物公开视频；
- `--resume`：仅补采现有 scratch/d_bili_raw.json 中样本不足的人物；
- `--expand-related <person_id> <bvid>...`：基于已核实公开种子 BV，调用
  `x/web-interface/view` 与 `x/web-interface/archive/related` 扩展关联视频（含 shares 指标）。
输出写入 scratch/d_bili_raw.json 并持久化真实采集日 `captured_date`（Asia/Shanghai）。
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scratch" / "d_bili_raw.json"
OUT.parent.mkdir(exist_ok=True)

PEOPLE = {
    "coco_lee": ["李玟", "AI复活李玟", "李玟录音", "李玟 想你的365天", "李玟 纪念"],
    "barbie_hsu": ["徐熙媛 大S", "大S 流星花园 杉菜", "大S 悼念 怀念", "大S 汪小菲 争议"],
    "qiao_renliang": ["乔任梁", "AI复活乔任梁", "乔任梁 悼念 纪念", "乔任梁 父母"],
    "godfrey_gao": ["高以翔", "AI复活高以翔", "高以翔 王沥川", "高以翔 悼念"],
    "yao_beina": ["姚贝娜", "姚贝娜 红颜劫", "姚贝娜 眼角膜 纪念", "姚贝娜 鱼"],
    "alien_huang": ["黄鸿升", "黄鸿升 地球上最浪漫的一首歌", "小鬼 黄鸿升 纪念"],
    "khalil_fong": ["方大同", "方大同 特别的人", "方大同 乐评 翻唱", "方大同 才二十三 梦想家"],
    "mocha_official": ["墨茶Official", "B站纪念账号 墨茶", "数字墓碑 纪念账号"],
}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
HEADERS = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}
TZ = timezone(timedelta(hours=8))
ORDERS = ("click", "dm", "totalrank", "pubdate")


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def search(keyword, page, order):
    q = urllib.parse.urlencode({
        "search_type": "video",
        "keyword": keyword,
        "page": page,
        "order": order,
        "page_size": 20,
    })
    data = fetch_json("https://api.bilibili.com/x/web-interface/wbi/search/type?" + q)
    if data.get("code") != 0:
        raise RuntimeError(f"search code={data.get('code')} keyword={keyword}")
    return data.get("data", {})


def clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def parse_pub(ts):
    return datetime.fromtimestamp(ts, TZ).date().isoformat()


def today_shanghai():
    return datetime.now(TZ).date().isoformat()


def expand_related(pid, seed_bvids, match_terms, rows, query_stats, seen, limit=45):
    queue = list(dict.fromkeys(seed_bvids))
    visited = set()
    added = 0
    screened = 0
    while queue and added < limit and len(visited) < 12:
        bv = queue.pop(0)
        if bv in visited:
            continue
        visited.add(bv)
        vdata = fetch_json(f"https://api.bilibili.com/x/web-interface/view?bvid={bv}")
        if vdata.get("code") == 0 and vdata.get("data"):
            info = vdata["data"]
            title = clean(info.get("title"))
            screened += 1
            if any(k in title.lower() for k in match_terms) and bv not in seen:
                st = info.get("stat") or {}
                seen.add(bv)
                added += 1
                rows.append({
                    "person_id": pid,
                    "item_id": bv,
                    "publish_date": parse_pub(info.get("pubdate", 0)),
                    "query_keyword": match_terms[0],
                    "sort_mode": "related",
                    "title": title[:80],
                    "views": str(st.get("view", "")) if isinstance(st.get("view"), int) else "",
                    "likes": str(st.get("like", "")) if isinstance(st.get("like"), int) else "",
                    "comments": str(st.get("reply", "")) if isinstance(st.get("reply"), int) else "",
                    "shares": str(st.get("share", "")) if isinstance(st.get("share"), int) else "",
                    "favorites": str(st.get("favorite", "")) if isinstance(st.get("favorite"), int) else "",
                    "danmaku": str(st.get("danmaku", "")) if isinstance(st.get("danmaku"), int) else "",
                    "tag": "",
                    "source_url": f"https://www.bilibili.com/video/{bv}",
                })
        rdata = fetch_json(f"https://api.bilibili.com/x/web-interface/archive/related?bvid={bv}")
        for item in rdata.get("data") or []:
            rbv = (item.get("bvid") or "").strip()
            rtitle = clean(item.get("title"))
            screened += 1
            if not rbv or not rtitle:
                continue
            if any(k in rtitle.lower() for k in match_terms):
                if rbv not in visited:
                    queue.append(rbv)
                if rbv not in seen:
                    st = item.get("stat") or {}
                    seen.add(rbv)
                    added += 1
                    rows.append({
                        "person_id": pid,
                        "item_id": rbv,
                        "publish_date": parse_pub(item.get("pubdate", 0)),
                        "query_keyword": match_terms[0],
                        "sort_mode": "related",
                        "title": rtitle[:80],
                        "views": str(st.get("view", "")) if isinstance(st.get("view"), int) else "",
                        "likes": str(st.get("like", "")) if isinstance(st.get("like"), int) else "",
                        "comments": str(st.get("reply", "")) if isinstance(st.get("reply"), int) else "",
                        "shares": str(st.get("share", "")) if isinstance(st.get("share"), int) else "",
                        "favorites": str(st.get("favorite", "")) if isinstance(st.get("favorite"), int) else "",
                        "danmaku": str(st.get("danmaku", "")) if isinstance(st.get("danmaku"), int) else "",
                        "tag": "",
                        "source_url": f"https://www.bilibili.com/video/{rbv}",
                    })
        time.sleep(0.5)
    query_stats.append({
        "person_id": pid,
        "query_keyword": match_terms[0],
        "sort_mode": "related_bfs",
        "num_results": screened,
        "screened": screened,
        "new_unique": added,
    })


def main():
    captured_date = today_shanghai()
    if "--expand-related" in sys.argv:
        idx = sys.argv.index("--expand-related")
        pid = sys.argv[idx + 1]
        seeds = sys.argv[idx + 2:]
        existing = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"rows": [], "query_stats": []}
        rows = existing.get("rows", [])
        query_stats = existing.get("query_stats", [])
        seen = {r["item_id"] for r in rows}
        expand_related(pid, seeds, [PEOPLE[pid][0].lower()], rows, query_stats, seen)
        OUT.write_text(
            json.dumps({"captured_date": captured_date, "rows": rows, "query_stats": query_stats}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        print("EXPANDED", pid, Counter(r["person_id"] for r in rows))
        return

    resume = "--resume" in sys.argv
    if resume and OUT.exists():
        existing = json.loads(OUT.read_text(encoding="utf-8"))
        rows = existing.get("rows", [])
        query_stats = [s for s in existing.get("query_stats", []) if s.get("screened", 0) > 0]
        seen = {r["item_id"] for r in rows}
        per_person = Counter(r["person_id"] for r in rows)
        targets = [pid for pid in PEOPLE if per_person[pid] < 45]
        orders = ("click", "totalrank", "pubdate")
    else:
        rows = []
        query_stats = []
        seen = set()
        targets = list(PEOPLE.keys())
        orders = ORDERS

    for pid in targets:
        for kw in PEOPLE[pid]:
            for order in orders:
                payload = None
                for attempt in range(3):
                    try:
                        p = search(kw, 1, order)
                    except Exception as e:
                        print("ERR", pid, kw, order, e, flush=True)
                        time.sleep(5)
                        continue
                    if p.get("result"):
                        payload = p
                        break
                    time.sleep(8 * (attempt + 1))
                if not payload:
                    continue
                result = payload.get("result") or []
                added = 0
                for v in result:
                    bvid = (v.get("bvid") or "").strip()
                    if not bvid or bvid in seen:
                        continue
                    title = clean(v.get("title"))
                    if not title:
                        continue
                    seen.add(bvid)
                    added += 1
                    rows.append({
                        "person_id": pid,
                        "item_id": bvid,
                        "publish_date": parse_pub(v.get("pubdate", 0)),
                        "query_keyword": kw,
                        "sort_mode": order,
                        "title": title[:80],
                        "views": str(v.get("play")) if isinstance(v.get("play"), int) else "",
                        "likes": str(v.get("like")) if isinstance(v.get("like"), int) else "",
                        "comments": str(v.get("review")) if isinstance(v.get("review"), int) else "",
                        "favorites": str(v.get("favorites")) if isinstance(v.get("favorites"), int) else "",
                        "danmaku": str(v.get("video_review")) if isinstance(v.get("video_review"), int) else "",
                        "tag": clean(v.get("tag")),
                        "source_url": f"https://www.bilibili.com/video/{bvid}",
                    })
                query_stats.append({
                    "person_id": pid,
                    "query_keyword": kw,
                    "sort_mode": order,
                    "num_results": payload.get("numResults", 0),
                    "screened": len(result),
                    "new_unique": added,
                })
                time.sleep(1.5)
    OUT.write_text(
        json.dumps({"captured_date": captured_date, "rows": rows, "query_stats": query_stats}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print("TOTAL", len(rows), Counter(r["person_id"] for r in rows))


if __name__ == "__main__":
    main()
