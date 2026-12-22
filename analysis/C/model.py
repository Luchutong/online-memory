"""Person-level prediction, fixed specification shared with analysis/A."""
import csv
from collections import defaultdict, Counter
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TAB = HERE / 'tables'
TAB.mkdir(exist_ok=True)
SEED = 42
FEATURES = 'baseline pre_mean pre_sd pre_last14_mean first_week_mean first_week_max'.split()
METHODS = ['ridge', 'random_forest', 'train_median']


def read(path):
    with (ROOT / path).open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def save(name, rows):
    with (TAB / (name+'.csv')).open('w', encoding='utf-8-sig', newline='') as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def load():
    people, roster = [{r['person_id']: r for r in read('data/meta/'+file+'.csv')}
                      for file in ('people', 'focus_roster')]
    views = defaultdict(dict)
    hits = defaultdict(Counter)
    for r in read('scratch/accepted.csv'):
        pid, d = r['person_id'], date.fromisoformat(r['date'])
        if r['metric'] == 'views':
            assert r['status']=='accepted' and d not in views[pid]
            views[pid][d] = int(r['value'])
        elif r['kind']=='trend' and r['platform']=='weibo':
            hits[pid][d] += 1
    return people, roster, views, hits


def window(v, d, a, b):
    return [v[d+timedelta(days=i)] for i in range(a,b+1) if d+timedelta(days=i) in v]


def cohort(people, roster, views):
    rows, screen = [], []
    for pid,v in sorted(views.items()):
        p = people[pid]
        d = date.fromisoformat(p['death_date'])
        pre, fw, target = [window(v,d,a,b) for a,b in [(-56,-8),(0,6),(31,90)]]
        missing = dict(pre_missing=49-len(pre), week_missing=7-len(fw), target_missing=60-len(target))
        reasons = [k for k,x in missing.items() if x]
        if p['date_check']!='matched':
            reasons.append('date_unverified')
        meta = dict(person_id=pid, name=roster.get(pid,{}).get('name_zh',p['article']),
                    death_date=d, core=int(pid in roster))
        screen.append(dict(**meta, **missing, reason='|'.join(reasons) or 'included'))
        if not reasons:
            vals = [np.median(pre),np.mean(pre),np.std(pre,ddof=1),np.mean(pre[-14:]),np.mean(fw),max(fw)]
            rows.append(dict(**meta, **dict(zip(FEATURES,np.round(vals,2))),
                             target_31_90_mean=round(float(np.mean(target)),2)))
    save('eligibility',screen)
    return rows


def fit_predict(x,y,train,test):
    assert not set(train).intersection(test)
    estimators = [make_pipeline(StandardScaler(),Ridge(alpha=10.0)),
                  RandomForestRegressor(n_estimators=300,random_state=SEED,n_jobs=1)]
    pred = [m.fit(x[train],y[train]).predict(x[test]) for m in estimators]
    if len(test)>1:
        import gzip
        import json
        scaler, ridge = estimators[0].steps[0][1], estimators[0].steps[1][1]
        trees = []
        for fitted in estimators[1].estimators_:
            t = fitted.tree_
            trees.append([[int(t.feature[i]),float(t.threshold[i]),int(t.children_left[i]),int(t.children_right[i])]
                          if t.children_left[i]>=0 else [-1,float(t.value[i,0,0])] for i in range(t.node_count)])
        spec = dict(features=FEATURES, median=float(np.median(y[train])), forest=trees,
                    ridge=dict(mean=scaler.mean_.tolist(),scale=scaler.scale_.tolist(),
                               intercept=float(ridge.intercept_),coef=ridge.coef_.tolist()))
        (HERE/'model.json.gz').write_bytes(gzip.compress(json.dumps(spec).encode(),mtime=0))
    pred.append(np.repeat(np.median(y[train]),len(test)))
    return np.array(pred).T


def run(rows):
    x = np.array([[r[f] for f in FEATURES] for r in rows])
    y = np.array([r['target_31_90_mean'] for r in rows])
    order = np.random.default_rng(SEED).permutation(len(rows))
    n = round(len(rows)*.25)
    test, train = np.sort(order[:n]), np.sort(order[n:])
    predictions = {}
    for i in train:
        predictions[i] = fit_predict(x,y,train[train!=i],[i])[0]
    predictions.update(zip(test, fit_predict(x,y,train,test)))
    for i,r in enumerate(rows):
        r['split'] = 'holdout' if i in test else 'train_loo'
        r['fit_n'] = len(train) if i in test else len(train)-1
        for method,p in zip(METHODS,predictions[i]):
            r['pred_'+method] = round(float(p),6)
            r['abs_error_'+method] = round(abs(float(p)-y[i]),6)
    save('predictions',rows)
    save('holdout',[rows[i] for i in test])
    summary = []
    for split,ids in [('holdout',test),('train_loo',train)]:
        for method in METHODS:
            errors = np.array([rows[i]['abs_error_'+method] for i in ids])
            summary.append(dict(split=split, model=method, n=len(ids), unit='次/日',
                                window='31..90', MAE=round(errors.mean(),4),
                                MedAE=round(np.median(errors),4),max_error=errors.max(),
                                largest_error_id=rows[ids[errors.argmax()]]['person_id']))
    save('R09',summary)
    print('eligible/core/zero',len(rows),sum(r['core'] for r in rows),sum(r['baseline']==0 for r in rows))
    print([(r['model'],r['MAE']) for r in summary])
    return summary


if __name__=='__main__':
    run(cohort(*load()[:3]))
