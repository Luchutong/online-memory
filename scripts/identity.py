"""Link the frozen roster to Wikidata and check public dates. No private account metadata."""
import csv
import json
from pathlib import Path
import time
import requests
from pages import ROOT, HEADERS

def query(lang, args):
    r=requests.get(f"https://{lang}/w/api.php",params={"format":"json",**args},headers=HEADERS,timeout=60)
    r.raise_for_status()
    obj=r.json()
    if "error" in obj:
        raise RuntimeError(obj["error"])
    return obj

def main():
    people=list(csv.DictReader((ROOT/"data/meta/extra.csv").open(encoding="utf-8")))
    with (ROOT/"data/pilot/cohort.csv").open(encoding="utf-8-sig") as f:
        people.extend({**row,"person_id":"ref%03d"%i} for i,row in enumerate(csv.DictReader(f),1) if row["status"]=="保留")
    with (ROOT/"data/meta/people.csv").open("w",encoding="utf-8",newline="") as f:
        out=csv.writer(f,lineterminator="\n")
        out.writerow(["person_id","article","death_date","qid","wikidata_date","date_check"])
        for i in range(0,len(people),40):
            rows=people[i:i+40]
            q=query("zh.wikipedia.org",{"action":"query","prop":"pageprops","ppprop":"wikibase_item","titles":"|".join(r["article"] for r in rows)})["query"]
            index={x["title"].replace(" ","_"):x.get("pageprops",{}).get("wikibase_item","") for x in q["pages"].values()}
            time.sleep(2)
            wd=query("www.wikidata.org",{"action":"wbgetentities","ids":"|".join(x for x in index.values() if x),"props":"claims"})["entities"]
            for row in rows:
                title=row["article"]
                qid=index.get(title,"")
                dates=set()
                for claim in wd.get(qid,{}).get("claims",{}).get("P570",[]):
                    value=claim["mainsnak"].get("datavalue",{}).get("value",{})
                    if claim["rank"]!="deprecated" and value.get("precision",0)>=11:
                        dates.add(value["time"][1:11])
                check="matched" if dates=={row["death_date"]} else "review"
                if check=="review":
                    print(title,qid,dates,row["death_date"],flush=True)
                out.writerow([row["person_id"],title,row["death_date"],qid,"|".join(sorted(dates)),check])
            time.sleep(2)
if __name__=="__main__":
    main()
