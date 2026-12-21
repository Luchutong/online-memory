import csv
from pathlib import Path
from datetime import date

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
FIELDS="person_id,platform,date,date_basis,kind,item_id,metric,value,title,label,status,source_url,collector".split(",")
SOCIAL_FIELDS="person_id,platform,item_type,item_id,publish_date,captured_date,query_keyword,title,views,likes,comments,shares,danmaku_or_favs,memory_dim,identity_retention,sentiment,source_url,status,collector,notes".split(",")
LOG_FIELDS="log_id,person_id,platform,query_keyword,sort_mode,time_window,captured_date,screened_count,included_count,collector,notes".split(",")
END=date(2026,12,19)
SOCIAL_END=date(2027,12,31)

def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f)

def writer(file,fields=FIELDS):
    w=csv.writer(file,lineterminator="\n")
    w.writerow(fields)
    return w

def people():
    return {p["person_id"]:p for p in read(DATA/"meta/people.csv")}

def focus_roster():
    return {r["person_id"]:r for r in read(DATA/"meta/focus_roster.csv")}
