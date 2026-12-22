"""Compare frozen C decisions against the published B sample and R07."""
from collections import Counter
from hashlib import sha256
from blind_sample import ROOT, OUT, load, write, rebuild

def metric(title, rows, left, right, allowed):
    pairs = [(r[left], r[right]) for r in rows if r[left] in allowed and r[right] in allowed]
    n = len(pairs)
    a, b = map(Counter, zip(*pairs))
    same = sum(x == y for x, y in pairs)
    expected = sum(a[x]*b[x] for x in allowed)
    return dict(measure=title, total=len(rows), valid=n, excluded=len(rows)-n,
                same=same, agreement=round(same/n, 6),
                kappa=round((same*n-expected)/(n*n-expected), 6) if expected != n*n else '')

def main():
    rebuild()
    source = ROOT/'analysis/B/tables'
    b = load(source/'sample_B.csv')
    raw = load(source/'R07.csv')
    by_key = {(r['platform'],r['item_id']):r for r in b}
    by_id = {r['sample_id']:r for r in raw}
    c = load(OUT/'blind_C_filled.csv')
    ev = load(OUT/'blind_evidence.csv')
    hidden = load(OUT/'blind_for_C.csv')
    assert len(by_key)==len(b)==170 and len(by_id)==len(raw)==163
    assert len(c)==len(ev)==len(hidden)==len({r['sample_id'] for r in c})==60
    comparison = []
    for r, e, h in zip(c,ev,hidden):
        s = by_key[r['platform'],r['item_id']]
        p = by_id[r['sample_id']]
        assert all(r[k]==s[k]==h[k] for k in ('sample_id','platform','item_id','title'))
        assert e['sample_id']==r['sample_id'] and p['class']==s['relabel_class']
        row = dict(sample_id=r['sample_id'],platform=r['platform'],item_id=r['item_id'],
                   B_class=p['class'],C_class=r['judge_class'],B_name=p['name_in_title'],
                   C_name=r['judge_name_visible'],C_original=e['source_name_visible'],
                   B_identity=p['relabel_identity'],C_identity=r['judge_identity'])
        issues = []
        for field, reason in [('class','主旨'),('name','姓名'),('identity','身份口径')]:
            if row['C_'+field]=='未知':
                issues.append(reason+'待核')
            elif row['B_'+field]!=row['C_'+field]:
                issues.append(reason+'分歧')
        if row['C_name']!=row['C_original']:
            issues.append('原文与摘要不同')
        if r['platform']=='douyin':
            issues.append('画面受限')
        row.update(note=r['note'], review='、'.join(issues), decision='待双方核对' if issues else '三字段一致')
        comparison.append(row)
    classes = ('致敬','复用','玩梗')
    levels = ('high','medium','low')
    stats = [metric('BC主旨',comparison,'B_class','C_class',classes),
             metric('BC清单姓名',comparison,'B_name','C_name',('0','1')),
             metric('BC身份口径对照',comparison,'B_identity','C_identity',levels),
             metric('B内部主旨',raw,'initial_class','class',classes),
             metric('B内部身份',raw,'initial_identity','relabel_identity',levels)]
    write('blind_pairs.csv',comparison)
    write('blind_pending.csv',[r for r in comparison if r['review']])
    write('blind_metrics.csv',stats)
    print(sha256((OUT/'blind_C_filled.csv').read_bytes().replace(b'\r\n',b'\n')).hexdigest())

if __name__=='__main__':
    main()
