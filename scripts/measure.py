"""python3 measure.py 复算两个案例。使用 --refresh 可重新拉取固定时间段的公开逐日数据。"""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from urllib.parse import quote
import requests

out = Path(__file__).resolve().parents[1] / "data" / "pilot"
out.mkdir(exist_ok=True)
cases = [("kobe","科比·布莱恩特","2020-01-26","20190101"), ("zhang","张雪峰","2026-03-24","20250101")]
with (out / "cases.csv").open("w", encoding="utf-8-sig",newline="") as f:
    w=csv.writer(f)
    w.writerow(["article","date_utc","relative_day","views","baseline","median_7d","relative_7d"])
    for key,title,day,start in cases:
        path=out/(key+".json")
        url=("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/zh.wikipedia.org/"
             f"all-access/user/{quote(title)}/daily/{start}00/2026121900")
        if "--refresh" in sys.argv or not path.exists():
            response=requests.get(url,headers={"User-Agent":"DigitalMemoryCourseStudy/1.0 (educational research)"},timeout=60)
            response.raise_for_status()
            assert response.json()["items"]
            path.write_bytes(response.content)
        data=json.loads(path.read_bytes())["items"]
        t0=date.fromisoformat(day)
        v={}
        for row in data:
            x=row["timestamp"]
            t=(date(int(x[:4]),int(x[4:6]),int(x[6:8]))-t0).days
            assert t not in v and row["views"]>=0 and row["article"]==title
            v[t]=row["views"]
        assert all(t in v for t in range(-56,271))
        baseline=median(v[t] for t in range(-56,-7))
        moving={t:median(v[i] for i in range(t-6,t+1)) for t in sorted(v) if all(i in v for i in range(t-6,t+1))}
        for t in sorted(v):
            w.writerow([title,t0+timedelta(days=t),t,v[t],baseline,moving.get(t,""),moving[t]/baseline if t in moving else ""])
        print(title,"基线",baseline,"第270天止7日中位数",moving[270],"倍数",round(moving[270]/baseline,2))
        for threshold in (2,3,5):
            first=next((t for t in range(7,258) if all(moving[i]<threshold*baseline for i in range(t,t+14))),None)
            print(threshold,"倍以下连续14天的首日",first if first is not None else "观察期内未达到")
