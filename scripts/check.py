"""Offline validation and optional deterministic merge, Python 3.10+."""
import csv
import sys
from collections import Counter
from datetime import date
from urllib.parse import urlsplit
from queues import owner as queue_owner
from common import DATA, END, FIELDS, ROOT, people, read, writer

def require(ok,message):
    if not ok:
        raise ValueError(message)

def validate(row,ids,owner):
    require(None not in row and all(v is not None and v==v.strip() for v in row.values()),"字段数量或首尾空白")
    require(row["collector"]==owner,"collector 与目录不符")
    require(row["person_id"] in ids,"未知 person_id")
    require(row["status"] in {"accepted","review","excluded"},"未知状态")
    require(row["date_basis"] in {"UTC","Asia/Shanghai","archive","local"},"日期口径")
    require(row["platform"] in {"zhwiki","weibo","zhihu","bilibili","douyin","news","official","other"},"平台")
    require(row["kind"] in {"daily","trend","content","event"},"记录类型")
    require(row["label"] in {"","tribute","biography","reuse","meme","news","unrelated","unclear"},"标签")
    require(row["item_id"] and all(not v.startswith(("=","+","-","@")) for v in row.values()),"空 ID 或电子表格公式前缀")
    day=date.fromisoformat(row["date"])
    require(day.isoformat()==row["date"] and day<=END,"超出固定观察期或格式错误")
    u=urlsplit(row["source_url"])
    require(u.scheme=="https" and u.hostname and not u.username and not u.password,"来源须为公开 HTTPS")
    require(not any(s in u.query.lower() for s in ("token=","signature=","session=","cookie=","access_key=")),"来源含敏感参数")
    if row["kind"]=="daily":
        require(row["metric"] in {"views","views_desktop","views_mobile-app","views_mobile-web"} and row["value"].isascii() and row["value"].isdigit(),"日指标或非负整数错误")
    else:
        require(row["metric"]==row["value"]=="" and row["title"],"内容需要标题，指标留空")
        if row["status"]=="accepted":
            require(row["label"] and row["label"]!="unrelated","通过的内容须有相关标签")
    return tuple(row[k] for k in ("person_id","platform","date","kind","item_id","metric"))

def checked(path,ids,owner):
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames==FIELDS,str(path)+" 表头错误")
        for row in reader:
            try:
                key=validate(row,ids,owner)
            except ValueError as e:
                raise ValueError(f"{path}:{reader.line_num} {e}") from e
            yield key,row

def run(merge=False):
    ids=people()
    manual={}
    for owner in "ABCD":
        for key,row in checked(ROOT/f"submissions/{owner}/records.csv",ids,owner):
            require(key not in manual,f"人工记录重复 {key}")
            manual[key]=row
    files=sorted((DATA/"clean").glob("wiki_*.csv"))+[DATA/"clean/trends.csv",DATA/"clean/channels.csv"]
    require(len(files)==14,"缺年份或自动数据文件")
    seen=set()
    count=Counter()
    coverage=Counter()
    scratch=ROOT/"scratch"
    if merge:
        scratch.mkdir(exist_ok=True)
        temp=(scratch/"accepted.part").open("w",encoding="utf-8",newline="")
        out=writer(temp)
    def emit(row):
        count[row["metric"] or row["platform"],row["status"]]+=1
        if merge and row["status"]=="accepted":
            out.writerow([row[k] for k in FIELDS])
    for path in files:
        for key,row in checked(path,ids,"auto"):
            require(key not in seen,f"自动记录重复 {key}")
            seen.add(key)
            if row["kind"]=="trend":
                coverage[row["platform"],row["date"]]+=1
            if key in manual:
                require(row["status"]=="review","只能覆盖自动待复核记录")
                replacement=manual.pop(key)
                if row["kind"]=="trend":
                    require(replacement["collector"]==queue_owner(row),"候选不在该成员的队列")
                    require(all(row[k]==replacement[k] for k in ("source_url","title","date_basis")),"不要改动榜单来源和原始标题")
                row=replacement
            emit(row)
    for key,row in manual.items():
        require(row["kind"]!="trend","复核候选应沿用原主键")
        emit(row)
    for row in read(DATA/"meta/coverage.csv"):
        require(row["parsed"]==row["reported"],"榜单解析数量不符")
        require(coverage.pop((row["platform"],row["date"]),0)==int(row["candidates"]),"榜单候选数不符")
    require(not coverage,"未记录的榜单日期")
    if merge:
        temp.close()
        (scratch/"accepted.part").replace(scratch/"accepted.csv")
    print("OK",dict(count))
if __name__=="__main__":
    run("--merge" in sys.argv)
