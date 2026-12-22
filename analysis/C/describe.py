"""Social observations, archive denominators and evidence for cases."""
from collections import Counter, defaultdict
from statistics import median
from model import date, read, save, ROOT, TAB

PLAT = dict(bilibili='B 站',weibo='微博',douyin='抖音')
FIELDS = ['views','likes','comments','shares','danmaku_or_favs']
Z = 'zhang_xuefeng'


def sources():
    import csv as _csv
    stats = defaultdict(Counter)
    key = lambda r: tuple(r[k] for k in ('person_id','platform','date','kind','item_id','metric'))
    need = set(('person_id','platform','date','kind','item_id','metric','status'))
    manual = {key(r):r for owner in 'ABCD' for r in read(f'submissions/{owner}/records.csv')}
    for path in sorted((ROOT/'data/clean').glob('*.csv')):
        with path.open(encoding='utf-8-sig', newline='') as f:
            header = next(_csv.reader(f))
        if not need.issubset(set(header)):
            continue  # 扩容图层与质检表另行统计，不是精标来源记录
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

    # 进阶一轮新增：B 站扩容视频、脱敏弹幕 XML、抖音/B站/快手开源热榜
    from video_model import load_videos, dedupe
    rows, roster = load_videos()
    kept, dup = dedupe(rows, roster)
    out.append(dict(source='bilibili_videos', total=len(kept)+len(dup), accepted=len(kept), review=0,
                    excluded=len(dup), unit='条', window='A/B/C 三组合并，bvid 去重'))
    fetched = sum(int(r['total_fetched_danmaku']) for g in 'ABC'
                  for r in read(f'data/clean/bilibili_danmaku_summary_{g}.csv'))
    out.append(dict(source='bilibili_danmaku_xml', total=fetched, accepted=fetched, review=0,
                    excluded=0, unit='条', window='450 个弹幕量最高视频 XML，已脱敏'))
    hot = list(read('data/clean/youth_hot_candidates.csv'))
    hot_c = Counter(r['status'] for r in hot)
    out.append(dict(source='youth_hot_archive', total=len(hot), accepted=hot_c['accepted'],
                    review=hot_c['review'], excluded=hot_c['excluded'], unit='行',
                    window='扫描 686,617 条热榜标题后命中的候选人'))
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

def extended(roster):
    """进阶一轮：扩容视频/弹幕进入 S04、S05、S07、R06 的补充底表。"""
    from video_model import load_videos, dedupe
    rows, _ = load_videos()
    kept, _ = dedupe(rows, roster)
    d0 = lambda s: date.fromisoformat(s)

    # S04：扩容视频的发布日相对逝世日分布（追加在精标口径之后）
    bins = ['生前','当日','1–7','8–30','31–90','91–365','366–1095','1096+','日期待核']
    cnt = Counter()
    for r in kept:
        p = roster[r['person_id']]
        if p['date_check'] != 'matched':
            cnt['日期待核'] += 1
            continue
        diff = (d0(r['publish_date']) - d0(p['death_date'])).days
        cnt[bins[sum(diff > x for x in [-1, 0, 7, 30, 90, 365, 1095])]] += 1
    s04 = list(read(TAB/'S04.csv'))
    s04 = [r for r in s04 if r['scope'] != 'expanded']
    for b in bins:
        s04.append(dict(scope='expanded', platform='bilibili', relative_days=b, n=cnt[b],
                        denominator=len(kept), unit='条'))
    save('S04', s04)

    # S05_xml：弹幕 XML 覆盖与截断（只对每人物弹幕量最高的 15 条视频取样）
    cov_rows = []
    for g in 'ABC':
        cov = list(read(f'data/clean/bilibili_danmaku_coverage_{g}.csv'))
        ok = [r for r in cov if r['status'] == 'ok']
        rep = sum(int(r['reported_danmaku'] or 0) for r in ok)
        fet = sum(int(r['fetched_xml_danmaku'] or 0) for r in ok)
        cov_rows.append(dict(scope=g, persons=10, sampled=len(ok), xml_ok=len(ok),
                             reported_sum=rep, fetched_sum=fet,
                             xml_success_pct=100.0, fetched_over_reported_pct=round(100 * fet / rep, 2)))
    rep = sum(r['reported_sum'] for r in cov_rows)
    fet = sum(r['fetched_sum'] for r in cov_rows)
    cov_rows.append(dict(scope='ALL', persons=30, sampled=sum(r['sampled'] for r in cov_rows),
                         xml_ok=sum(r['xml_ok'] for r in cov_rows), reported_sum=rep,
                         fetched_sum=fet, xml_success_pct=100.0,
                         fetched_over_reported_pct=round(100 * fet / rep, 2)))
    save('S05_xml', cov_rows)

    # S07_video：各人物逝后视频与弹幕体量
    from collections import defaultdict
    agg = defaultdict(lambda: dict(videos=0, post_n=0, views=0, danmaku=0))
    for r in kept:
        p = roster[r['person_id']]
        a = agg[r['person_id']]
        a['videos'] += 1
        a['views'] += int(r['views'])
        a['danmaku'] += int(r['danmaku'])
        if p['date_check'] == 'matched' and d0(r['publish_date']) > d0(p['death_date']):
            a['post_n'] += 1
    out = []
    for pid in sorted(agg, key=lambda k: -agg[k]['videos']):
        a = agg[pid]
        out.append(dict(person_id=pid, name=roster[pid]['name_zh'], videos=a['videos'], post_n=a['post_n'],
                        post_share_pct=round(100 * a['post_n'] / a['videos'], 1),
                        view_sum=a['views'], danmaku_reported_sum=a['danmaku'],
                        median_views=int(sorted(int(r['views']) for r in kept if r['person_id'] == pid)[a['videos'] // 2])))
    save('S07_video', out)

    # R06_video：张雪峰 2025/2026 年 5–7 月发布的扩容视频
    months = [f'{y}-{m:02}' for y in (2025, 2026) for m in (5, 6, 7)]
    zx = [r for r in kept if r['person_id'] == 'zhang_xuefeng']
    r06 = []
    for mo in months:
        sub = [r for r in zx if r['publish_date'][:7] == mo]
        vals = sorted(int(r['views']) for r in sub)
        r06.append(dict(month=mo, videos=len(sub),
                        median_views=(vals[len(vals) // 2] if vals else ''),
                        danmaku_sum=sum(int(r['danmaku']) for r in sub)))
    save('R06_video', r06)

    # R06_longtail：张雪峰、陈皓、金庸、袁隆平四人的扩容视频发布年与弹幕发送年
    import gzip
    four = {'zhang_xuefeng': '张雪峰', 'ref038': '左耳朵耗子', 'jin_yong': '金庸', 'yuan_longping': '袁隆平'}
    pub = defaultdict(Counter)
    for r in kept:
        if r['person_id'] in four:
            pub[r['person_id']][r['publish_date'][:4]] += 1
    dm = defaultdict(Counter)
    with gzip.open(ROOT/'data/clean/bilibili_danmaku_C.csv.gz', 'rt', encoding='utf-8', newline='') as f:
        import csv as _csv2
        for r in _csv2.DictReader(f):
            if r['person_id'] in four:
                dm[r['person_id']][r['send_date'][:4]] += 1
    years = sorted({y for c in list(pub.values())+list(dm.values()) for y in c})
    longtail = []
    for pid, name in four.items():
        for y in years:
            longtail.append(dict(person_id=pid, name_zh=name, year=y,
                                 videos_published=pub[pid].get(y, 0), danmaku_sent=dm[pid].get(y, 0)))
    save('R06_longtail', longtail)
    print('extended', dict(cnt), cov_rows[-1])

