"""Independent reconstruction of A's reference windows and prediction checks."""
from statistics import median
from model import date, timedelta, np, read, save, window, FEATURES, METHODS

A = 'analysis/A/tables/'


def crosscheck(people, views, hits, valid, rows):
    ref = {r['person_id']:r for r in read(A+'first_week_handoff_C.csv')}
    assert set(ref)=={r['person_id'] for r in rows}
    for r in rows:
        a = ref[r['person_id']]
        assert str(r['death_date'])==a['death_date'] and r['core']==int(a['core'])
        for f in FEATURES+['target_31_90_mean']:
            assert r[f]==float(a[f]), (r['person_id'],f)
    old = {r['person_id']:r for r in read(A+'holdout_rerun_C.csv')}
    test = [r for r in rows if r['split']=='holdout']
    assert set(old)=={r['person_id'] for r in test}
    checks = []
    for r in test:
        pid = r['person_id']
        subset = [q for q in test if q!=r]
        out = dict(person_id=pid)
        for m in METHODS:
            out['pred_delta_vs_A_'+m] = round(r['pred_'+m]-float(old[pid]['pred_'+m]),6)
            out['MAE_without_'+m] = round(np.mean([q['abs_error_'+m] for q in subset]),4)
        checks.append(out)
    save('sensitivity',checks)
    decay = []
    for pid,v in sorted(views.items()):
        d = date.fromisoformat(people[pid]['death_date'])
        def calc(shift, mult):
            anchor = d+timedelta(days=shift)
            pre = window(v,anchor,-56,-8)
            series = window(v,anchor,-6,270)
            if len(pre)!=49 or len(series)!=277 or median(pre)<=0:
                return '', ''
            threshold = mult*median(pre)
            run = 0
            for i in range(7,271):
                run = run+1 if median(series[i:i+7])<threshold else 0
                if run==14:
                    return i-13,1
            return 270,0
        if calc(0,2)[0]=='':
            continue
        out = dict(person_id=pid,death_date=d.isoformat(),baseline=median(window(v,d,-56,-8)),
                   first_week_mean=round(sum(window(v,d,0,6))/7,2))
        for tag,m,s in [('2x',2,0),('3x',3,0),('5x',5,0),('2x_shift_m1',2,-1),('2x_shift_p1',2,1)]:
            out['decay_'+tag],out['event_'+tag] = calc(s,m)
        decay.append(out)
    reference = {r['person_id']:r for r in read(A+'decay_censoring.csv')}
    assert set(reference)=={r['person_id'] for r in decay}
    for r in decay:
        a = reference[r['person_id']]
        for k,v in r.items():
            assert str(v)==a[k] or float(v)==float(a[k]),(k,v,a[k])
    save('decay_check',decay)
    results = []
    for kind in ('anniversary','placebo'):
        src = 'anniversary_windows' if kind=='anniversary' else 'placebo_windows'
        for a in read(A+src+'.csv'):
            pid = a['person_id']
            center = date.fromisoformat(people[pid]['death_date']).replace(year=int(a['year']))
            center += timedelta(days=int(a.get('offset_from_anniversary_days',0)))
            assert center.isoformat()==a[kind+'_date']
            obs = [center+timedelta(days=j) for j in (-1,0,1)]
            ctrl = [t+timedelta(days=j) for t in obs for j in (-28,28)]
            means = []
            out = dict(person_id=pid,kind=kind,center=center)
            for label,days in [('obs',obs),('ctrl',ctrl)]:
                avg = sum(views[pid][t] for t in days)/len(days)
                means.append(avg)
                out[label+'_mean_views'] = round(avg,2)
                out[label+'_weibo_headline_days'] = sum(hits[pid][t] for t in days)
                out[label+'_archive_valid_days'] = sum(t in valid for t in days)
            out['anniversary_ratio'] = round(means[0]/means[1],4)
            for k in list(out)[3:]:
                assert float(a[k])==out[k], (pid,center,k)
            results.append(out)
    save('anniversary_check',results)
    print('A checks',len(ref),len(decay),len(results))
