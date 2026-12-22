"""Reproduce fixed holdout predictions with Python's standard library only."""
import csv
import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def predict(row, spec):
    x = [float(row[k]) for k in spec['features']]
    r = spec['ridge']
    linear = r['intercept'] + sum((v-m)/s*w for v,m,s,w in zip(x,r['mean'],r['scale'],r['coef']))
    total = 0
    for tree in spec['forest']:
        i = 0
        while tree[i][0]>=0:
            feature,threshold,left,right = tree[i]
            import struct
            value = struct.unpack('f',struct.pack('f',x[feature]))[0]
            i = left if value<=threshold else right
        total += tree[i][1]
    return dict(ridge=linear, random_forest=total/len(spec['forest']), train_median=spec['median'])


if __name__ == '__main__':
    with gzip.open(HERE/'model.json.gz','rt',encoding='utf8') as f:
        params = json.load(f)
    with (HERE/'tables/holdout.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==10
    for row in rows:
        for k,p in predict(row,params).items():
            assert abs(p-float(row['pred_'+k]))<1e-6
    print('30 holdout predictions matched')
