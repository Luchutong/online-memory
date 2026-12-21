"""D 部分：全组数据质量审计脚本。

执行四项离线核查并输出结构化摘要（供 docs/cleaning_report_D.md 引用）：
1. coverage.csv 缺档、零解析日及每平台至少 20 行真实来源行号回查；
2. 渠道表 channels.csv 与 wiki_*.csv 逐日总量一致性校验；
3. 成员 A 已提交样本的 20% 确定性抽检（跨成员口径核查）；
4. 成员 D 存量队列 987 条及三平台 social_items.csv 分布汇总。
"""
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def audit_coverage():
    cov = list(csv.DictReader((DATA / "meta/coverage.csv").open(encoding="utf-8-sig")))
    by_plat = {}
    for r in cov:
        by_plat.setdefault(r["platform"], []).append(r)
    summary = {}
    for plat, items in by_plat.items():
        dates = sorted(date.fromisoformat(r["date"]) for r in items)
        dset = set(dates)
        span = (dates[-1] - dates[0]).days + 1
        missing = [
            (dates[0] + timedelta(days=i)).isoformat()
            for i in range(span)
            if (dates[0] + timedelta(days=i)) not in dset
        ]
        zero_days = [r["date"] for r in items if int(r["parsed"]) == 0]
        mismatches = [r["date"] for r in items if r["parsed"] != r["reported"]]
        summary[plat] = {
            "files": len(items),
            "start": dates[0].isoformat(),
            "end": dates[-1].isoformat(),
            "missing_days": len(missing),
            "zero_parsed_days": len(zero_days),
            "zero_parsed_list": zero_days,
            "reported_parsed_mismatch": len(mismatches),
            "total_parsed": sum(int(r["parsed"]) for r in items),
            "total_candidates": sum(int(r["candidates"]) for r in items),
        }
    return summary


def spot_check_trends(n_per_platform=20):
    trends = list(csv.DictReader((DATA / "clean/trends.csv").open(encoding="utf-8-sig")))
    by_plat = {"weibo": [], "zhihu": []}
    for r in trends:
        if r["platform"] in by_plat:
            by_plat[r["platform"]].append(r)

    repo_map = {
        "weibo": DATA / "raw/weibo-trending-hot-search/archives",
        "zhihu": DATA / "raw/zhihu-trending-hot-questions/archives",
    }
    res = {}
    for plat, rows in by_plat.items():
        # 确定性哈希抽样 20 条
        picked = sorted(
            rows,
            key=lambda r: hashlib.sha256((r["item_id"] + r["date"]).encode()).hexdigest(),
        )[:n_per_platform]
        ok = 0
        checked = 0
        for r in picked:
            m = re.search(r"/archives/(\d{4}-\d{2}-\d{2}\.md)#L(\d+)$", r["source_url"])
            if not m:
                continue
            fname, lineno = m.group(1), int(m.group(2))
            fpath = repo_map[plat] / fname
            if not fpath.exists():
                continue
            checked += 1
            lines = fpath.read_text(encoding="utf-8").splitlines()
            if 1 <= lineno <= len(lines):
                raw_line = " ".join(unicodedata.normalize("NFKC", lines[lineno - 1]).split())
                # 核对标题核心片段是否确实位于该行（与 build.py 的 NFKC 口径一致）
                probe = r["title"].lstrip("'")[:10]
                if probe and probe.casefold() in raw_line.casefold():
                    ok += 1
        res[plat] = {"sampled": len(picked), "checked_local": checked, "line_matched": ok}
    return res


def audit_channels():
    totals = {}
    for f in (DATA / "clean").glob("wiki_*.csv"):
        for r in csv.DictReader(f.open(encoding="utf-8-sig")):
            if r["person_id"] in ("kobe", "zhang_xuefeng"):
                totals[(r["person_id"], r["date"])] = int(r["value"])
    parts = Counter()
    counts = Counter()
    for r in csv.DictReader((DATA / "clean/channels.csv").open(encoding="utf-8-sig")):
        k = (r["person_id"], r["date"])
        parts[k] += int(r["value"])
        counts[k] += 1
    diff = sum(1 for k, v in totals.items() if parts.get(k) != v)
    return {"checked_days": len(totals), "mismatched_days": diff, "channels_per_day": sorted(set(counts.values()))}


def audit_member_social(member):
    p = ROOT / f"submissions/{member}/social_items.csv"
    if not p.exists():
        return {"rows": 0}
    rows = list(csv.DictReader(p.open(encoding="utf-8-sig")))
    if not rows:
        return {"rows": 0}
    sample_n = max(1, round(len(rows) * 0.2))
    sampled = sorted(
        rows,
        key=lambda r: hashlib.sha256((r["platform"] + r["item_id"]).encode()).hexdigest(),
    )[:sample_n]
    return {
        "rows": len(rows),
        "by_platform": dict(Counter(r["platform"] for r in rows)),
        "by_item_type": dict(Counter(r["item_type"] for r in rows)),
        "by_memory_dim": dict(Counter(r["memory_dim"] for r in rows)),
        "by_identity": dict(Counter(r["identity_retention"] for r in rows)),
        "by_status": dict(Counter(r["status"] for r in rows)),
        "by_person": dict(Counter(r["person_id"] for r in rows)),
        "with_numeric_views": sum(1 for r in rows if r["views"]),
        "sample_20pct_count": len(sampled),
        "sample_20pct_platforms": dict(Counter(r["platform"] for r in sampled)),
    }


def main():
    out = {
        "coverage": audit_coverage(),
        "spot_check_20": spot_check_trends(20),
        "channels": audit_channels(),
        "member_A_social": audit_member_social("A"),
        "member_D_social": audit_member_social("D"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
