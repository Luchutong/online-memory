"""Produce non-overlapping queues. Re-running this never overwrites submissions."""
from common import DATA,ROOT,FIELDS,read,writer
from collections import Counter
from contextlib import ExitStack

def owner(row):
    if row["person_id"]=="kobe":
        return "B"
    if row["person_id"]=="zhang_xuefeng":
        return "C"
    return "A" if row["platform"]=="zhihu" else "D"

def main():
    counts=Counter()
    with ExitStack() as stack:
        output={k:writer(stack.enter_context((ROOT/"submissions"/k/"queue.csv").open("w",encoding="utf-8",newline=""))) for k in "ABCD"}
        for row in read(DATA/"clean/trends.csv"):
            k=owner(row)
            row["collector"]=k
            output[k].writerow([row[f] for f in FIELDS])
            counts[k]+=1
    print(counts)
if __name__=="__main__":
    main()
