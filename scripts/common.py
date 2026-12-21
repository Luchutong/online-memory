import csv
from pathlib import Path
from datetime import date

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"
FIELDS="person_id,platform,date,date_basis,kind,item_id,metric,value,title,label,status,source_url,collector".split(",")
END=date(2026,12,19)

def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f)

def writer(file,fields=FIELDS):
    w=csv.writer(file,lineterminator="\n")
    w.writerow(fields)
    return w

def people():
    return {p["person_id"]:p for p in read(DATA/"meta/people.csv")}
