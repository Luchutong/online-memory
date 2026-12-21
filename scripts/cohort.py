"""Python 3.10+。依赖 requests 和 beautifulsoup4。运行 python3 pilot.py <输出目录>。
仅取公有页面及公开汇总浏览量。缓存便于续跑，目录不存在时自动新建。
"""
import csv
import hashlib
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote, unquote
import requests
from bs4 import BeautifulSoup

BASE = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/zh.wikipedia.org/all-access/user/"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("pilot_data")
OUT.mkdir(parents=True, exist_ok=True)
CACHE = OUT / "raw"
CACHE.mkdir(exist_ok=True)
session = requests.Session()
session.headers.update({"User-Agent": "DigitalMemorialCourseStudy/1.0 (academic pageview sampling; Python requests)"})

def fetch(url, path):
    if path.exists():
        return path.read_bytes()
    for attempt in range(3):
        time.sleep(5)
        try:
            response = session.get(url, timeout=30)
            if response.status_code == 429:
                delay = response.headers.get("Retry-After", "60")
                if not delay.isdigit():
                    raise SystemExit("请于限流结束后再运行：" + delay)
                print("限流，退避", delay, flush=True)
                time.sleep(max(15 * (attempt + 1), int(delay)))
                continue
            if response.status_code == 404:
                if path.suffix == ".json":
                    path.write_text(json.dumps({"items": [], "status": 404}))
                return None
            response.raise_for_status()
            data = response.content
            if path.suffix == ".json":
                assert isinstance(json.loads(data)["items"], list)
            temp = path.with_suffix(".part")
            temp.write_bytes(data)
            temp.replace(path)
            return data
        except (requests.RequestException, ValueError, KeyError, AssertionError) as err:
            print("retry", attempt, str(err)[:120], flush=True)
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("请求失败，可重新运行以继续：" + url)

def candidates(month):
    page = f"2023年{month}月逝世人物列表"
    data = fetch("https://zh.wikipedia.org/wiki/" + quote(page), CACHE / f"list-{month:02}.html")
    if not data:
        raise RuntimeError(page)
    root = BeautifulSoup(data.decode("utf-8"), "html.parser").select_one(".mw-parser-output")
    people = {}
    for h in root.select("h3"):
        match = re.fullmatch(r"(\d{1,2})日", h.get_text(strip=True))
        if not match:
            continue
        day = date(2023, month, int(match[1]))
        container = h.parent if "mw-heading" in h.parent.get("class", []) else h
        ul = container.find_next_sibling()
        if not ul or ul.name != "ul":
            continue
        for li in ul.find_all("li", recursive=False):
            a = li.find("a")
            if not a or not a.get("href","").startswith("/wiki/") or "mw-redirect" in a.get("class",[]):
                continue
            if not li.get_text(strip=True).startswith(a.get_text(strip=True)):
                continue
            title = unquote(a["href"][6:])
            if any(s in title for s in (":", "#", "/", "逝世人物列表")):
                continue
            people[title] = day
    return sorted(people.items(), key=lambda p: hashlib.sha256(("memorial-v1|" + p[0]).encode()).hexdigest())

def run():
    seen = set()
    with (OUT / "daily.csv").open("w", encoding="utf-8", newline="") as f, (OUT / "sample.csv").open("w", encoding="utf-8", newline="") as s:
        daily, sample = csv.writer(f), csv.writer(s)
        daily.writerow(["article","death_date","date_utc","relative_day","views"])
        sample.writerow(["article","death_date","days_received","source_url"])
        for month in range(1,13):
            pool = candidates(month)
            print(month, "候选",len(pool),flush=True)
            n = 0
            for title, death in pool:
                if title in seen:
                    continue
                seen.add(title)
                start, end = death - timedelta(days=60), death + timedelta(days=746)
                url = BASE + quote(title,safe="") + f"/daily/{start:%Y%m%d}00/{end:%Y%m%d}00"
                key = hashlib.sha256(url.encode()).hexdigest()[:20]
                blob = fetch(url, CACHE / (key + ".json"))
                items = json.loads(blob)["items"] if blob else []
                days = set()
                for x in items:
                    d = date.fromisoformat(x["timestamp"][:8]) if sys.version_info >= (3,11) else date(int(x["timestamp"][:4]),int(x["timestamp"][4:6]),int(x["timestamp"][6:8]))
                    if d in days or not start <= d <= end or x["views"] < 0:
                        raise ValueError((title,d))
                    days.add(d)
                    daily.writerow([title,death,d,(d-death).days,x["views"]])
                sample.writerow([title,death,len(days),url])
                f.flush()
                s.flush()
                n += 1
                if n == 8:
                    break
            print(month,"完成",n,flush=True)

if __name__ == "__main__":
    run()
