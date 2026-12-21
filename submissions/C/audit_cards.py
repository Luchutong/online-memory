"""Check C card transcription, generate a blinded A/C review list in scratch/."""
from collections import Counter,defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
import csv, random, re

root = Path(__file__).resolve().parents[2]
p = root/'submissions/C'
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def mid(code):
    alphabet='0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
    chunks=[]
    while code:
        value=0
        for char in code[-4:]:
            value=value*62+alphabet.index(char)
        assert value<10000000
        chunks.insert(0,str(value).zfill(7))
        code=code[:-4]
    return str(int(''.join(chunks)))

roster={x['person_id']:x for x in read(root/'data/meta/focus_roster.csv')}
logs={x['log_id']:x for x in read(p/'sampling_log.csv')}
rows=read(p/'social_items.csv')
ev=read(p/'card_evidence.csv')
cards={(x['log_id'],int(x['rank'])):x for x in ev}
assert len(cards)==len(ev)
dy=read(p/'douyin_evidence.csv')
dy_cards={(x['log_id'],int(x['rank'])):x for x in dy}
assert len(dy_cards)==len(dy)
recovered={r['作品编号']:r for r in read(p/'date_review.csv') if r['处理']=='补入候选'}
screen=read(p/'douyin_screening.csv')
assert len(screen)==len({r['log_id'] for r in screen})
assert {r['log_id'] for r in screen}=={k for k,v in logs.items() if v['platform']=='douyin'}
for g in screen:
    log=logs[g['log_id']]
    assert g['included']==log['included_count'] and g['screened']==log['screened_count']
    assert sum(int(v) for k,v in g.items() if k not in ('log_id','screened'))==int(g['screened'])
counts=Counter()
strata=defaultdict(list)
keys=set()
phases=Counter()
for r in rows:
    pl,pid,uid=r['platform'],r['person_id'],r['item_id']
    assert (pl,uid,r['captured_date']) not in keys
    keys.add((pl,uid,r['captured_date']))
    log,rank=re.match(r'(C_\w+_\d+) 第(\d+)位',r['notes']).groups()
    counts[log]+=1
    g=logs[log]
    assert 1<=int(rank)<=int(g['screened_count'])
    assert all(r[k]==g[k] for k in ['person_id','platform','captured_date','query_keyword'])
    death=roster[pid]['death_date']
    phases[pl,'before' if r['publish_date']<death else 'day' if r['publish_date']==death else 'after']+=1
    strata[pl,pid].append(r)
    if log in {'C_bilibili_001','C_bilibili_002','C_bilibili_003'}:continue
    if pl=='douyin':
        x=dy_cards.pop((log,int(rank)))
        assert uid==x['video_id'] and r['source_url']=='https://www.douyin.com/video/'+uid
        assert r['title']==x['title_excerpt'] and r['title'].strip()
        d=x['date_display']
        if '年' not in d:d=r['captured_date'][:4]+'年'+d
        assert datetime.strptime(d,'%Y年%m月%d日').date().isoformat()==r['publish_date']
        approx=datetime.fromtimestamp(int(uid)>>32,timezone(timedelta(hours=8))).date()
        assert r['publish_date']<=r['captured_date']
        if approx.isoformat()!=r['publish_date']:
            proof=recovered.pop(uid)
            assert proof['原页与卡片日期']==r['publish_date'] and proof['原页']==r['source_url']
            assert proof['编号估日']==approx.isoformat()
            assert (proof['批次'],proof['排名'])==(log,rank)
        likes=x['likes_display']
        assert re.fullmatch(r'[0-9]+(?:[.][0-9]+万|万)?',likes)
        assert r['likes']==(likes if likes.isdigit() else '')
        assert not any(r[c] for c in ['views','shares','comments','danmaku_or_favs'])
        assert re.fullmatch(r'[0-9]+:[0-5][0-9](?::[0-5][0-9])?',x['duration'])
        continue
    x=cards.pop((log,int(rank)))
    d=x['date_display'].split()[0]
    if '年' not in d:d=r['captured_date'][:4]+'年'+d
    assert datetime.strptime(d,'%Y年%m月%d日').date().isoformat()==r['publish_date']
    code=x['public_code']
    if pl=='weibo':
        assert mid(code)==uid and r['source_url']=='https://m.weibo.cn/detail/'+uid
        cols=['shares','comments','likes']
    else:
        assert uid==code and r['source_url']=='https://www.bilibili.com/video/'+uid
        cols=['views','danmaku_or_favs']
    for k,v in zip(cols,[x['reposts_or_views'],x['comments_or_danmaku'],x['likes_or_duration']]):
        assert r[k]==(v if v.isdigit() else '')
assert not recovered and not dy_cards and not cards and all(counts[k]==int(v['included_count']) for k,v in logs.items())
rng=random.Random(20261211)
review=[]
for key,group in sorted(strata.items()):
    review.extend(rng.sample(group,round(len(group)*0.18)))
rng.shuffle(review)
dest=root/'scratch/C_blind_review_551.csv'
dest.parent.mkdir(exist_ok=True)
with dest.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f)
    cols=['platform','person_id','item_id','source_url','publish_date']
    w.writerow(cols+['memory_dim','identity_retention','sentiment','decision','note'])
    for r in review:w.writerow([r[k] for k in cols]+['']*5)
print('validated',len(rows),'evidence',len(ev)+len(dy),'review sample',len(review),Counter(r['platform'] for r in review))
print(phases)
print('screened',[(pl,sum(int(v['screened_count']) for v in logs.values() if v['platform']==pl)) for pl in ('bilibili','weibo','douyin')])
from itertools import combinations
from difflib import SequenceMatcher
def normalize_title(r):
    return re.sub(r'[^a-z0-9一-鿿]','',re.sub(r'#[^\s#]+','',r['title']).lower())
pairs=[]
for key,group in sorted(strata.items()):
    for a,b in combinations(group,2):
        ta,tb=map(normalize_title,(a,b))
        if min(len(ta),len(tb))<8:continue
        score=SequenceMatcher(None,ta,tb,autojunk=False).ratio()
        if score>=.8:
            pairs.append([*key,a['source_url'],b['source_url'],round(score,3),a['title'],b['title']])
with (p/'similar_titles.csv').open('w',encoding='utf8',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['platform','person_id','url_a','url_b','similarity','title_a','title_b'])
    w.writerows(pairs)
with (p/'quality_summary.csv').open('w',encoding='utf8',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['platform','person_id','n','before','day','after','exact_likes','exact_views','sample_n'])
    for (pl,pid),group in sorted(strata.items()):
        death=roster[pid]['death_date']
        w.writerow([pl,pid,len(group),sum(r['publish_date']<death for r in group),sum(r['publish_date']==death for r in group),sum(r['publish_date']>death for r in group),sum(bool(r['likes']) for r in group),sum(bool(r['views']) for r in group),sum(r in review for r in group)])
print('similar title pairs',len(pairs))
print('exact douyin likes',sum(bool(r['likes']) for r in rows if r['platform']=='douyin'))
assert len(strata)==24 and len({(r['platform'],r['item_id']) for r in rows})==len(rows)
