"""B 部分：用 B站公开检索接口采集 7 位负责人的真实视频元数据。

只取公开字段（BV号/标题/发布日期/播放/点赞/评论/收藏/弹幕），不触碰登录态与个人信息。
输出 work/bili_raw.json 供 build_social_b.py 组装 social_items.csv。
"""
import json
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scratch" / "bili_raw_b.json"
OUT.parent.mkdir(exist_ok=True)

PEOPLE = {
    "kobe": ["科比", "牢大", "曼巴精神", "科比 鬼畜", "孩子们我回来了", "Mamba Out"],
    "billy_herrington": ["比利海灵顿", "森之妖精", "哲学鬼畜", "比利海灵顿 鬼畜"],
    "zhao_zhongxiang": ["赵忠祥", "动物世界 赵忠祥", "春天到了 赵忠祥", "赵忠祥 AI配音"],
    "michael_jackson": ["迈克尔杰克逊", "MJ 太空步", "迈克尔杰克逊 鬼畜", "迈克尔杰克逊 舞蹈"],
    "akira_toriyama": ["鸟山明", "龙珠 鸟山明", "鸟山明 手书", "七龙珠"],
    "ng_man_tat": ["吴孟达", "达叔 吴孟达", "周星驰 吴孟达", "重案组之虎"],
    "bruce_lee": ["李小龙", "李小龙 精武门", "截拳道 李小龙", "Be Water 李小龙"],
}
KEYWORDS = {
    "kobe": ["科比", "曼巴", "牢大", "Kobe", "kobe", "黑曼巴"],
    "billy_herrington": ["比利", "海灵顿", "森之妖精", "哲学", "比利王"],
    "zhao_zhongxiang": ["赵忠祥", "动物世界", "春天到了", "人与自然"],
    "michael_jackson": ["迈克尔杰克逊", "杰克逊", "MJ", "Mj", "mj"],
    "akira_toriyama": ["鸟山明", "龙珠", "阿拉蕾", "悟空"],
    "ng_man_tat": ["吴孟达", "达叔"],
    "bruce_lee": ["李小龙", "精武门", "截拳道", "Be Water", "李振藩"],
}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
HEADERS = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}
TZ = timezone(timedelta(hours=8))


def search(keyword, page, order, retry=3):
    q = urllib.parse.urlencode({
        "search_type": "video", "keyword": keyword, "page": page,
        "order": order, "page_size": 20,
    })
    url = "https://api.bilibili.com/x/web-interface/search/type?" + q
    for attempt in range(retry):
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.load(r)
        if data.get("code") != 0:
            raise RuntimeError(f"search code={data.get('code')} keyword={keyword}")
        result = data.get("data", {}).get("result") or []
        if result:
            return result
        time.sleep(8 * (attempt + 1))
    return []


def clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def parse_pub(ts):
    return datetime.fromtimestamp(ts, TZ).date().isoformat()


def main():
    seen = set()
    rows = []
    screened = Counter()
    for pid, keywords in PEOPLE.items():
        for kw in keywords:
            for order in ("totalrank", "click", "pubdate"):
                for page in (1, 2):
                    try:
                        result = search(kw, page, order)
                    except Exception as e:
                        print("ERR", pid, kw, order, e, flush=True)
                        time.sleep(5)
                        continue
                    for v in result:
                        bvid = v.get("bvid", "")
                        title = clean(v.get("title"))
                        if not bvid or not title or bvid in seen:
                            continue
                        screened[pid] += 1
                        if not any(k.lower() in title.lower() for k in KEYWORDS[pid]):
                            continue
                        seen.add(bvid)
                        rows.append({
                            "person_id": pid,
                            "item_id": bvid,
                            "publish_date": parse_pub(v.get("pubdate", 0)),
                            "query_keyword": kw,
                            "title": title[:80],
                            "views": v.get("play") or "",
                            "likes": v.get("like") or "",
                            "comments": v.get("review") or "",
                            "favorites": v.get("favorites") or "",
                            "danmaku": v.get("video_review") or "",
                            "order": order,
                        })
                    time.sleep(1.6)
        print(pid, "rows", sum(1 for r in rows if r["person_id"] == pid), "screened", screened[pid], flush=True)
    OUT.write_text(json.dumps({"rows": rows, "screened": screened}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOTAL", len(rows), Counter(r["person_id"] for r in rows))


if __name__ == "__main__":
    main()
