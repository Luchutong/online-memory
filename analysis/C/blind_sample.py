"""Reproduce the hidden B handoff from sample.py lines 165–175."""
import csv, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent/'tables'
FIELDS = 'sample_id platform item_id title judge_class judge_name_visible judge_identity coder note'.split()

def load(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def write(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def rebuild():
    source=ROOT/'analysis/B/tables'
    usable=[r for r in load(source/'sample_B.csv') if r['relabel_class'] in ('致敬','复用','玩梗')]
    assert len(usable)==163
    selection=sorted(random.Random(42).sample(usable,60),key=lambda r:r['sample_id'])
    hidden=[{k:r[k] if k in FIELDS[:4] else '' for k in FIELDS} for r in selection]
    if (source/'blind_for_C.csv').exists():
        assert hidden==load(source/'blind_for_C.csv')
    write('blind_for_C.csv',hidden)

if __name__=='__main__':
    rebuild()
