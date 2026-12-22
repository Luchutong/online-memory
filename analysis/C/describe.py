"""Social observations, archive denominators and evidence for cases."""
from collections import Counter, defaultdict
from statistics import median
from model import date, read, save, ROOT

PLAT = dict(bilibili='B 站',weibo='微博',douyin='抖音')
FIELDS = ['views','likes','comments','shares','danmaku_or_favs']
Z = 'zhang_xuefeng'


def sources():
    stats = defaultdict(Counter)
    key = lambda r: tuple(r[k] for k in ('person_id','platform','date','kind','item_id','metric'))
    manual = {key(r):r for owner in 'ABCD' for r in read(f'submissions/{owner}/records.csv')}
    for path in sorted((ROOT/'data/clean').glob('*.csv')):
        for r in read(path):
            r = manual.pop(key(r),r)
            stats[r['metric'] or r['platform']+'_archive'][r['status']] += 1
    for r in manual.values():
        assert r['kind']=='event'
        stats['events'][r['status']] += 1
    for path in sorted((ROOT/'submissions').glob('*/social_items.csv')):
        for r in read(path):
            stats[r['platform']+'_social'][r['status']] += 1
    out = [dict(source=k,total=sum(c.values()),accepted=c['accepted'],review=c['review'],
                excluded=c['excluded'],unit='行',window='合并后全期') for k,c in stats.items()]
    save('S01',out)
    print('sources',[(a['source'],a['total']) for a in out])


def social(roster):
    works = [r for r in read('scratch/social_accepted.csv') if r['item_type']!='topic']
    common = set.intersection(*[{r['person_id'] for r in works if r['platform']==p} for p in PLAT])
    assert len(common)==8
    bins = ['生前','当日','1–7','8–30','31–90','91–365','366–1095','1096+','日期待核']
    for r in works:
        pid = r['person_id']
        p = roster[pid]
        diff = (date.fromisoformat(r['publish_date'])-date.fromisoformat(p['death_date'])).days
        r['bin'] = sum(diff>x for x in [-1,0,7,30,90,365,1095]) if p['date_check']=='matched' else 8
        r['post'] = 2<=r['bin']<8
    time,missing = [],[]
    for scope in ['all','common8']:
        for pl in PLAT:
            sub = [r for r in works if r['platform']==pl and (scope=='all' or r['person_id'] in common)]
            for i,label in enumerate(bins):
                time.append(dict(scope=scope,platform=pl,relative_days=label,n=sum(r['bin']==i for r in sub),
                                 denominator=len(sub),unit='条'))
            for f in FIELDS:
                n = sum(not r[f].strip() for r in sub)
                missing.append(dict(scope=scope,platform=pl,field=f,missing=n,denominator=len(sub),
                                    percent=round(100*n/len(sub),3),unit='%',window='全期单条内容'))
    save('S04',time)
    save('S05',missing)
    persons,uses = [],[]
    for pid,p in roster.items():
        sub = [r for r in works if r['person_id']==pid]
        ok = p['date_check']=='matched'
        after = [r for r in sub if r['post']]
        counts = {pl:sum(r['platform']==pl for r in after) if ok else '' for pl in PLAT}
        persons.append(dict(person_id=pid,name=p['name_zh'],common8=int(pid in common),
                            date_check=p['date_check'],total=len(sub),post_n=len(after) if ok else '',
                            unit='条',window='发布日>逝世日',**counts))
        if pid not in common:
            continue
        for pl in [*PLAT,'all']:
            group = [r for r in after if pl=='all' or r['platform']==pl]
            uses.append(dict(person_id=pid,name=p['name_zh'],platform=pl,post_n=len(group),
                             clip_repost=sum(r['item_type']=='clip_repost' for r in group),
                             **{m:sum(r['memory_dim']==m for r in group) for m in
                                'reuse ritual tribute biography news controversy meme ai_afterlife'.split()}))
    save('S07',persons)
    save('common8',uses)
    ids = {'7665310463848548593':'页面有转载声明，考研授课',
           '7320395525977689381':'展示陈皓署名的技术书，不能当成本人新授课',
           '7591793258456419593':'射雕英雄传解读，作品衍生',
           '7642295410681318699':'逝世五周年前一日的纪念发布'}
    cases = []
    for r in works:
        if r['item_id'] in ids:
            assert r['post'] and r['platform']=='douyin'
            cases.append(dict(person_id=r['person_id'],item_id=r['item_id'],source_url=r['source_url'],
                              published=r['publish_date'],recorded='未核实',item_type=r['item_type'],
                              purpose=r['memory_dim'],evidence=ids[r['item_id']],batch=r['notes'].split()[0]))
    assert len(cases)==4
    save('cases',cases)
    print('common8',[(r['name'],r['post_n'],r['reuse'],r['ritual']) for r in uses if r['platform']=='all'])
    print('timing',Counter(r['bin'] for r in works),sum(r['post'] for r in works))


def monthly(views,hits):
    valid = {date.fromisoformat(r['date']):int(r['parsed']) for r in read('data/meta/coverage.csv')
             if r['platform']=='weibo' and r['parsed']==r['reported'] and int(r['parsed'])>0}
    monthly = []
    src = {r['month']:r for r in read('submissions/C/season_weibo.csv')}
    wiki = {r['month_utc']:r for r in read('submissions/C/season_wiki.csv') if r['person_id']==Z}
    for y in (2025,2026):
        for m in (5,6,7):
            month = f'{y}-{m:02}'
            days = [date(y,m,i) for i in range(1,31 if m==6 else 32)]
            n = sum(hits[Z][d] for d in days if d in valid)
            total = sum(valid.get(d,0) for d in days)
            vals = [views[Z][d] for d in days if d in views[Z]]
            rate = round(n*10000/total,3) if total else ''
            med = median(vals) if len(vals)==len(days) else ''
            assert (n,total,rate,med)==(int(src[month]['accepted']),int(src[month]['archive_entries']),
                                      float(src[month]['per_10000']),float(wiki[month]['median_daily']))
            events = {'2025-05':'05-31 计划停播','2025-06':'06-07 高考开考',
                      '2026-06':'06-06 团队代发，06-07 高考开考及上榜'}
            monthly.append(dict(month=month,calendar_days=len(days),weibo_missing=sum(d not in valid for d in days),
                                archive_rows=total,accepted_hits=n,review_hits=src[month]['review'],
                                per_10000=rate,wiki_missing=len(days)-len(vals),wiki_days=len(vals),
                                wiki_median_views_per_day=med,events=events.get(month,'')))
    save('R06',monthly)
    return valid
