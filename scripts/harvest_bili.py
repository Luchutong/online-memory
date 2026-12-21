"""A 部分：用 B站公开检索接口采集 7 位负责人的真实视频指标。

只取公开字段，不触碰任何登录态/个人信息。输出中间文件 scratch/bili_raw.json
供后续 social_items.csv 组装使用。
"""
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "scratch" / "bili_raw.json"
OUT.parent.mkdir(exist_ok=True)

PEOPLE = {
    "leslie_cheung": ["张国荣", "哥哥 张国荣", "张国荣 风继续吹", "张国荣 告别乐坛演唱会"],
    "wong_ka_kui": ["黄家驹", "Beyond 海阔天空", "黄家驹 光辉岁月", "黄家驹 纪念"],
    "anita_mui": ["梅艳芳", "梅艳芳 夕阳之歌", "梅艳芳 女人花", "梅艳芳 演唱会"],
    "teresa_teng": ["邓丽君", "邓丽君 我只在乎你", "邓丽君 甜蜜蜜", "邓丽君 虚拟人"],
    "kathy_chow": ["周海媚", "周海媚 周芷若", "倚天屠龙记 周海媚", "周海媚 剪辑"],
    "ryuichi_sakamoto": ["坂本龙一", "坂本龙一 圣诞快乐劳伦斯先生", "坂本龙一 末代皇帝", "坂本龙一 乐评"],
    "ken_takakura": ["高仓健", "高仓健 追捕", "高仓健 千里走单骑", "高仓健 电影"],
}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
HEADERS = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}
TZ = timezone(timedelta(hours=8))


def search(keyword, page, order):
    q = urllib.parse.urlencode({
        "search_type": "video", "keyword": keyword, "page": page,
        "order": order, "page_size": 20,
    })
    url = "https://api.bilibili.com/x/web-interface/wbi/search/type?" + q
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.load(r)
    if data.get("code") != 0:
        raise RuntimeError(f"search code={data.get('code')} keyword={keyword}")
    return data.get("data", {}).get("result") or []


def clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def parse_pub(ts):
    return datetime.fromtimestamp(ts, TZ).date().isoformat()


def main():
    seen = set()
    rows = []
    for pid, keywords in PEOPLE.items():
        for kw in keywords:
            for order in ("totalrank", "click", "pubdate"):
                try:
                    result = search(kw, 1, order)
                except Exception as e:
                    print("ERR", pid, kw, order, e, flush=True)
                    time.sleep(3)
                    continue
                for v in result:
                    bvid = v.get("bvid", "")
                    if not bvid or bvid in seen:
                        continue
                    title = clean(v.get("title"))
                    if not title:
                        continue
                    seen.add(bvid)
                    rows.append({
                        "person_id": pid,
                        "item_type": "video",
                        "item_id": bvid,
                        "publish_date": parse_pub(v.get("pubdate", 0)),
                        "query_keyword": kw,
                        "title": title[:80],
                        "views": v.get("play") or "",
                        "likes": v.get("like") or "",
                        "comments": v.get("review") or "",
                        "shares": v.get("favorites") or "",  # 先行存收藏，组装时移入 danmaku_or_favs
                        "danmaku_or_favs": v.get("video_review") or "",
                        "source_url": f"https://www.bilibili.com/video/{bvid}",
                        "notes": f"排序={order};关键词={kw};API公开指标",
                    })
                time.sleep(1.2)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print("TOTAL", len(rows), Counter(r["person_id"] for r in rows))


if __name__ == "__main__":
    main()
