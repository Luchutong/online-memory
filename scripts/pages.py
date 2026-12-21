"""Cache public daily user page views. Missing dates are left missing."""
from pathlib import Path
from urllib.parse import quote
import csv, json, time, sys
import requests

ROOT = Path(__file__).resolve().parents[1]
API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/zh.wikipedia.org/all-access/user/"
START = "20150701"
END = "20261219"
HEADERS = {"User-Agent": "OnlineMemoryResearch/1.0 (https://github.com/Luchutong/online-memory)"}

def url(article, access="all-access"):
    return f"{API.replace('all-access', access)}{quote(article, safe='')}/daily/{START}00/{END}00"

def main(access="all-access"):
    cache = ROOT / "data/raw/pageviews"
    if access != "all-access":
        cache = cache / access
    cache.mkdir(exist_ok=True, parents=True)
    for row in csv.DictReader((ROOT / "data/meta/extra.csv").open(encoding="utf-8")):
        if access != "all-access" and row["person_id"] not in ("kobe", "zhang_xuefeng"):
            continue
        article = row["article"]
        p = cache / (article + ".json")
        if p.exists():
            continue
        for attempt in range(4):
            time.sleep(6.5)
            try:
                r = requests.get(url(article,access), headers=HEADERS, timeout=60)
                if r.status_code == 429:
                    wait = r.headers.get("Retry-After", "60")
                    if not wait.isdigit():
                        raise SystemExit("Retry after " + wait)
                    time.sleep(max(60, int(wait)))
                    continue
                if r.status_code == 404:
                    print(article, "no data", flush=True)
                    break
                r.raise_for_status()
                records = r.json()["items"]
                assert records and all(x["article"] == article for x in records)
                temp = p.with_suffix(".part")
                temp.write_bytes(r.content)
                temp.replace(p)
                print(article, len(records),max(x["views"] for x in records), flush=True)
                break
            except (requests.RequestException, ValueError) as e:
                print(article, str(e)[:80],flush=True)
                time.sleep(15 * (attempt + 1))
        else:
            raise SystemExit("Retry budget exhausted. Resume from cache later.")
if __name__ == "__main__":
    main()
    if "--channels" in sys.argv:
        for access in ("desktop", "mobile-web", "mobile-app"):
            main(access)
