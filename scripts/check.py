"""Offline validation and optional deterministic merge, Python 3.10+."""
import csv
import re
import sys
from collections import Counter
from datetime import date
from urllib.parse import urlsplit
from queues import owner as queue_owner
from common import DATA, END, FIELDS, LOG_FIELDS, ROOT, SOCIAL_END, SOCIAL_FIELDS, focus_roster, people, read, writer

SOCIAL_PLATFORMS={"bilibili","weibo","douyin"}
SOCIAL_ITEM_TYPES={"video","guichu","clip_repost","post","topic","ai_digital"}
SOCIAL_MEMORY_DIMS={"tribute","biography","reuse","meme","ritual","ai_afterlife","controversy","news"}
SOCIAL_IDENTITY={"high","medium","low"}
SOCIAL_SENTIMENTS={"reverent","nostalgic","playful","practical","critical","neutral"}
SOCIAL_METRICS=("views","likes","comments","shares","danmaku_or_favs")
SENSITIVE_QUERY=("token=","signature=","session=","cookie=","access_key=")

TOPIC_ID_RE=re.compile(r"^topic_[a-z0-9_]{2,64}$")
BILI_ID_RE=re.compile(r"^(BV[0-9A-Za-z]{10}|cv[0-9]+|opus_[0-9]+)$")
WEIBO_MID_RE=re.compile(r"^[0-9]{10,20}$")
DOUYIN_ID_RE=re.compile(r"^[0-9]{10,25}$")

def require(ok,message):
    if not ok:
        raise ValueError(message)

def check_url(url):
    u=urlsplit(url)
    require(u.scheme=="https" and u.hostname and not u.username and not u.password,"来源须为公开 HTTPS")
    require(not any(s in u.query.lower() for s in SENSITIVE_QUERY),"来源含敏感参数")

def parse_iso(value):
    day=date.fromisoformat(value)
    require(day.isoformat()==value,"日期格式须为 YYYY-MM-DD")
    return day

def check_social_item_id(platform,item_type,item_id):
    if item_type=="topic":
        require(bool(TOPIC_ID_RE.match(item_id)),"topic 类 item_id 须符合 topic_<小写字母数字下划线>")
        return
    if platform=="bilibili":
        require(bool(BILI_ID_RE.match(item_id)),"B站 item_id 须为 BV号、cv号 或 opus_<数字>")
    elif platform=="weibo":
        require(bool(WEIBO_MID_RE.match(item_id)),"微博博文 item_id 须统一使用 10-20 位纯数字 mid（避免 mid/bid 重复计数）")
    elif platform=="douyin":
        require(bool(DOUYIN_ID_RE.match(item_id)),"抖音视频 item_id 须为 10-25 位纯数字视频 ID")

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
    day=parse_iso(row["date"])
    require(day<=END,"超出固定观察期或格式错误")
    check_url(row["source_url"])
    if row["kind"]=="daily":
        require(row["metric"] in {"views","views_desktop","views_mobile-app","views_mobile-web"} and row["value"].isascii() and row["value"].isdigit(),"日指标或非负整数错误")
    else:
        require(row["metric"]==row["value"]=="" and row["title"],"内容需要标题，指标留空")
        if row["status"]=="accepted":
            require(row["label"] and row["label"]!="unrelated","通过的内容须有相关标签")
    return tuple(row[k] for k in ("person_id","platform","date","kind","item_id","metric"))

def validate_social(row,roster,owner):
    require(None not in row and all(v is not None and v==v.strip() for v in row.values()),"字段数量或首尾空白")
    require(row["collector"]==owner,"collector 与目录不符")
    require(row["person_id"] in roster,"social_items 的 person_id 须在 data/meta/focus_roster.csv 中")
    require(roster[row["person_id"]]["primary_owner"]==owner,f"{row['person_id']} 归属成员 {roster[row['person_id']]['primary_owner']}，非 {owner}")
    require(row["platform"] in SOCIAL_PLATFORMS,"social_items 平台仅限 bilibili/weibo/douyin")
    require(row["item_type"] in SOCIAL_ITEM_TYPES,"未知 item_type")
    require(row["item_id"] and row["query_keyword"] and row["title"],"item_id、query_keyword、title 必填")
    require(all(not v.startswith(("=","+","-","@")) for v in row.values()),"含电子表格公式前缀")
    check_social_item_id(row["platform"],row["item_type"],row["item_id"])
    pub=parse_iso(row["publish_date"])
    cap=parse_iso(row["captured_date"])
    require(date(1990,1,1)<=pub<=cap<=SOCIAL_END,"发布日或采集日越界（须满足 1990-01-01 <= publish_date <= captured_date）")
    for col in SOCIAL_METRICS:
        v=row[col]
        require(v=="" or (v.isascii() and v.isdigit()),f"{col} 须留空或填非负整数")
    require(row["memory_dim"] in SOCIAL_MEMORY_DIMS,"未知 memory_dim")
    require(row["identity_retention"] in SOCIAL_IDENTITY,"未知 identity_retention")
    require(row["sentiment"] in SOCIAL_SENTIMENTS,"未知 sentiment")
    require(row["status"] in {"accepted","review","excluded"},"未知状态")
    check_url(row["source_url"])
    return (row["platform"],row["item_id"],row["captured_date"])

def validate_sampling_log(row,roster,owner):
    require(None not in row and all(v is not None and v==v.strip() for v in row.values()),"字段数量或首尾空白")
    require(row["collector"]==owner,"collector 与目录不符")
    require(row["log_id"] and all(not v.startswith(("=","+","-","@")) for v in row.values()),"空 log_id 或公式前缀")
    if row["person_id"]!="multi":
        require(row["person_id"] in roster,"sampling_log 的 person_id 须在 focus_roster.csv 中或为 multi")
        require(roster[row["person_id"]]["primary_owner"]==owner,f"{row['person_id']} 归属成员 {roster[row['person_id']]['primary_owner']}，非 {owner}")
    require(row["platform"] in SOCIAL_PLATFORMS,"sampling_log 平台仅限 bilibili/weibo/douyin")
    require(row["query_keyword"] and row["sort_mode"] and row["time_window"],"检索词、排序方式、时间口径必填")
    cap=parse_iso(row["captured_date"])
    require(date(2026,1,1)<=cap<=SOCIAL_END,"sampling_log 采集日期越界")
    for col in ("screened_count","included_count"):
        require(row[col].isascii() and row[col].isdigit(),f"{col} 须为非负整数")
    require(int(row["included_count"])<=int(row["screened_count"]),"included_count 不能大于 screened_count")
    return row["log_id"]

def check_social_log_coverage(social_rows,log_rows):
    covered={(r["collector"],r["person_id"],r["platform"]) for r in log_rows}
    for r in social_rows:
        owner=r["collector"]
        pid=r["person_id"]
        plat=r["platform"]
        require((owner,pid,plat) in covered or (owner,"multi",plat) in covered,f"缺少抽样日志覆盖: collector={owner} person_id={pid} platform={plat}")

def checked(path,ids,owner,fields=FIELDS,validator=validate):
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        require(reader.fieldnames==fields,str(path)+" 表头错误")
        for row in reader:
            try:
                key=validator(row,ids,owner)
            except ValueError as e:
                raise ValueError(f"{path}:{reader.line_num} {e}") from e
            yield key,row

def run(merge=False):
    baseline_ids=people()
    roster=focus_roster()
    all_ids=baseline_ids|roster
    manual={}
    social={}
    logs={}
    for owner in "ABCD":
        for key,row in checked(ROOT/f"submissions/{owner}/records.csv",all_ids,owner):
            require(key not in manual,f"人工记录重复 {key}")
            manual[key]=row
        social_path=ROOT/f"submissions/{owner}/social_items.csv"
        if social_path.exists():
            for key,row in checked(social_path,roster,owner,SOCIAL_FIELDS,validate_social):
                require(key not in social,f"三平台记录重复 {key}")
                social[key]=row
        log_path=ROOT/f"submissions/{owner}/sampling_log.csv"
        if log_path.exists():
            for key,row in checked(log_path,roster,owner,LOG_FIELDS,validate_sampling_log):
                require(key not in logs,f"抽样日志编号重复 {key}")
                logs[key]=row
    check_social_log_coverage(social.values(),logs.values())
    files=sorted((DATA/"clean").glob("wiki_*.csv"))+[DATA/"clean/trends.csv",DATA/"clean/channels.csv"]
    require(len(files)==14,"缺年份或自动数据文件")
    seen=set()
    count=Counter()
    social_count=Counter()
    coverage=Counter()
    scratch=ROOT/"scratch"
    if merge:
        scratch.mkdir(exist_ok=True)
        temp=(scratch/"accepted.part").open("w",encoding="utf-8",newline="")
        out=writer(temp)
        social_temp=(scratch/"social_accepted.part").open("w",encoding="utf-8",newline="")
        social_out=writer(social_temp,SOCIAL_FIELDS)
    def emit(row):
        count[row["metric"] or row["platform"],row["status"]]+=1
        if merge and row["status"]=="accepted":
            out.writerow([row[k] for k in FIELDS])
    for path in files:
        for key,row in checked(path,baseline_ids,"auto"):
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
    for key,row in social.items():
        social_count[row["platform"],row["status"]]+=1
        if merge and row["status"]=="accepted":
            social_out.writerow([row[k] for k in SOCIAL_FIELDS])
    for row in read(DATA/"meta/coverage.csv"):
        require(row["parsed"]==row["reported"],"榜单解析数量不符")
        require(coverage.pop((row["platform"],row["date"]),0)==int(row["candidates"]),"榜单候选数不符")
    require(not coverage,"未记录的榜单日期")
    if merge:
        temp.close()
        (scratch/"accepted.part").replace(scratch/"accepted.csv")
        social_temp.close()
        (scratch/"social_accepted.part").replace(scratch/"social_accepted.csv")
    print("OK",dict(count),"SOCIAL",dict(social_count),"LOGS",len(logs))
if __name__=="__main__":
    run("--merge" in sys.argv)
