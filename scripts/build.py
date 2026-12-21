"""Produce one common observation schema without treating candidate titles as confirmed mentions."""
import hashlib, json, re, unicodedata

from contextlib import ExitStack
from datetime import date, datetime
from common import DATA, END, people, read, writer
from pages import url

def wiki():
    registry=people()
    samples={r["article"]:r for r in read(DATA/"pilot/cohort.csv") if r["status"]=="保留"}
    pilot={p["article"]:pid for pid,p in registry.items() if pid.startswith("ref")}
    assert set(samples)==set(pilot)
    with ExitStack() as stack:
        files={}
        def add(pid,day,views,src):
            year=day[:4]
            if year not in files:
                files[year]=writer(stack.enter_context((DATA/f"clean/wiki_{year}.csv").open("w",encoding="utf-8",newline="")))
            status="accepted" if registry[pid]["date_check"]=="matched" else "review"
            files[year].writerow([pid,"zhwiki",day,"UTC","daily",pid+"_"+day,"views",views,"","",status,src,"auto"])
        for r in read(DATA/"pilot/cohort_daily.csv"):
            title=r["article"]
            add(pilot[title], r["date_utc"], r["views"],samples[title]["source_url"])
        for pid,p in registry.items():
            if pid.startswith("ref"):
                continue
            article=p["article"]
            path=DATA/"raw/pageviews"/(article+".json")
            for row in json.loads(path.read_bytes())["items"]:
                assert row["article"]==article and row["agent"]=="user" and row["access"]=="all-access"
                day=datetime.strptime(row["timestamp"],"%Y%m%d%H").date().isoformat()
                add(pid,day,row["views"],url(article))

def normalize(title):
    return " ".join(unicodedata.normalize("NFKC",title).split())

def trends():
    pattern=re.compile(r"^\d+\.\s*\[(.*?)\]\((https?://[^\n]+)\)\s*$",re.M|re.S)
    rules={r["person_id"]:[normalize(k).casefold() for k in r["aliases"].split("|")] for r in read(DATA/"meta/aliases.csv")}
    lookup={k:pid for pid,keys in rules.items() for k in keys}
    match=re.compile("|".join(map(re.escape,sorted(lookup,key=len,reverse=True))))
    with (DATA/"clean/trends.csv").open("w",encoding="utf-8",newline="") as f, (DATA/"meta/coverage.csv").open("w",encoding="utf-8",newline="") as g:
        out=writer(f)
        cov=writer(g,["platform","date","reported","parsed","candidates","source_url"])
        for platform,repo in [("weibo","weibo-trending-hot-search"),("zhihu","zhihu-trending-hot-questions")]:
            rev=(DATA/"meta"/(repo+".commit")).read_text().strip()
            files=sorted((DATA/"raw"/repo/"archives").glob("????-??-??.md"))
            if not files:
                raise FileNotFoundError(repo)
            for path in files:
                day=path.stem
                if date.fromisoformat(day)>END:
                    continue
                text=path.read_text(encoding="utf-8")
                base=f"https://github.com/justjavac/{repo}/blob/{rev}/archives/{path.name}"
                n=re.search(r"共\s*(\d+)\s*条",text)
                found=list(pattern.finditer(text))
                unique=set()
                for entry in found:
                    title=normalize(entry[1])
                    ids={lookup[k] for k in match.findall(title.casefold())}
                    if not ids:
                        continue
                    source=base+"#L"+str(text.count("\n",0,entry.start())+1)
                    item=hashlib.sha256(title.casefold().encode()).hexdigest()[:20]
                    for pid in sorted(ids):
                        if (pid,item) in unique:
                            continue
                        unique.add((pid,item))
                        safe="'"+title if title.startswith(("=","+","-","@")) else title
                        out.writerow([pid,platform,day,"archive","trend",item,"","",safe,"","review",source,"auto"])
                cov.writerow([platform,day,n[1] if n else "",len(found),len(unique),base])

if __name__=="__main__":
    import sys
    (DATA/"clean").mkdir(exist_ok=True)
    if "--trends-only" not in sys.argv:
        wiki()
    if "--wiki-only" not in sys.argv:
        trends()
