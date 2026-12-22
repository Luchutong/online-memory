"""A 部分一键复算：在仓库根目录执行

    python3 scripts/check.py --merge
    python3 analysis/A/run_all.py

产出 analysis/A/figures/S09.png..R05.png、analysis/A/tables/*.csv 与 results.csv。
"""
from __future__ import annotations

import json
import os
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
import matplotlib
import lifelines

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import A_DIR, SEED, load_inputs, write_csv
from coverage_plots import build_s09, build_s10
from decay_analysis import build_decay_and_aft, build_r01
from cluster_analysis import build_r03, _ensure_java_home
from anniversary_analysis import build_anniversary
from danmaku_anniversary import build_danmaku_anniversary
from handoff_c import build_first_week_handoff, rerun_holdout_c

REPRO = ("python3 scripts/check.py --merge && "
         "python3 scripts/expand_bilibili_videos.py --group A --target 200 --max-bfs-seeds 35 && "
         "python3 scripts/harvest_bilibili_danmaku.py --group A --per-person-top 15 --workers 1 --delay 1.0 && "
         "python3 analysis/A/run_all.py")


def _pyspark_version():
    try:
        import pyspark
        return pyspark.__version__
    except Exception:
        return "unavailable"


def main():
    _ensure_java_home()
    people, roster, views, headlines, events, archive_valid = load_inputs()
    s09 = build_s09(archive_valid)
    s10 = build_s10(people, roster, views)
    r01 = build_r01(people, roster, views)
    r02 = build_decay_and_aft(people, roster, views, r01)
    r03 = build_r03(people, roster, views)
    dm_ann = build_danmaku_anniversary()
    r04 = build_anniversary(people, roster, views, headlines, events, archive_valid, danmaku=dm_ann)
    fw = build_first_week_handoff(people, roster, views)
    holdout = rerun_holdout_c(fw)

    kobe, zxf = r01["kobe"], r01["zhang_xuefeng"]
    cov_map = {"log_baseline": "log(生前基线)", "core": "核心名单", "first_week_ratio": "首周倍数"}
    aft_sig = "; ".join(
        f"{cov_map.get(r['term'], r['term'])} 时间比={r['time_ratio_exp_coef']} "
        f"[{r['ci_lower']},{r['ci_upper']}] (p={r['p_value']})"
        for r in r02["aft_rows"] if r["term"] in cov_map and r["time_ratio_exp_coef"] != ""
    )
    aft_med = round(r02["aft_median"], 2) if r02["aft_median"] else "NA"
    km_med = round(r02["km_median"], 2) if r02["km_median"] else "未达到"
    rows = [
        {
            "figure_id": "S09", "title": "榜单归档有效日期日历",
            "figure_file": "figures/S09.png", "table_file": "tables/S09.csv",
            "sample_size": f"微博归档文件 {s09['weibo_total_files']} 份；有效日 {s09['valid_days']} 天",
            "window_and_unit": "2020-11-24 至 2026-12-19；日；parsed=reported 且 >0 记有效",
            "key_result": f"微博有效归档 {s09['valid_range']}；知乎最后有效日 {s09['zhihu_last_valid']}，之后无归档，2020-01 微博无科比离世热搜记录",
            "limitations": "无归档日视为未观测，不按无人讨论处理；日历仅覆盖榜单归档，不含百科日表",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "S10", "title": "人物日表可用前史和随访长度",
            "figure_file": "figures/S10.png", "table_file": "tables/S10.csv",
            "sample_size": f"筛选 {s10['total_screened']} 人，入选 {s10['eligible']} 人（核心名单 {s10['core_eligible']} 人）",
            "window_and_unit": "生前 −56..−8 共 49 天 + 随访 0..270 共 271 天；次/日（基线为日浏览中位数）",
            "key_result": f"109 名日期已核且有日表者中 {s10['eligible']} 人满足完整窗口且基线>0，其中 {s10['core_eligible']} 人来自核心名单；排除理由：{s10['reason_counts']}",
            "limitations": "中文维基百科日表仅代表该站查阅，不含算法推荐平台；逝世早于 2015-07-01 者前史不足，逝世晚于 2026-03-23 者随访未满",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R01", "title": "科比与张雪峰的绝对量和相对量曲线",
            "figure_file": "figures/R01.png", "table_file": "tables/R01.csv",
            "sample_size": "2 人 × 327 天（−56..270）",
            "window_and_unit": "第 −56..270 天；七日移动中位数（次/日）与相对生前基线倍数",
            "key_result": f"科比基线 {kobe['base']:.0f}、末周 {kobe['last_views']:.0f}（{kobe['last_ratio']:.2f} 倍）、回落日第 {kobe['decay']} 天；张雪峰基线 {zxf['base']:.0f}、末周 {zxf['last_views']:.0f}（{zxf['last_ratio']:.2f} 倍）、270 天内未回落（右删失）",
            "limitations": "绝对量高不等于相对增幅高；基线受词条建条时间与历史知名度影响；末周为窗口截断值，非最终热度",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R02", "title": "回落阈值敏感性与删失标记",
            "figure_file": "figures/R02.png", "table_file": "tables/R02.csv",
            "sample_size": f"36 人 × 5 种设定（2x/3x/5x 与消息日 ±1 天）；底表 tables/decay_censoring.csv",
            "window_and_unit": "第 0..270 天；回落日（天）；连续 14 天七日移动中位数 < 阈值×基线；右删失于 270 天",
            "key_result": f"2x 基准下事件 {r02['events']} 人、右删失 {r02['censored']} 人；KM 中位回落 {km_med} 天，Weibull AFT 中位 {aft_med} 天；{aft_sig}；核心/非核心 log-rank p={r02['logrank_p']:.4f}",
            "limitations": "回落仅指七日移动中位数低于阈值，不等于公众遗忘；3x/5x 与日期平移下部分边界人物窗口不完整；AFT 比例加速假设需结合 KM 曲线解读",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R03", "title": "逐周轨迹聚类与簇内差异",
            "figure_file": "figures/R03.png", "table_file": "tables/R03.csv",
            "sample_size": f"{r03['n']} 人 × 38 个完整周；底表 tables/cluster_labels.csv",
            "window_and_unit": "第 0..265 天，每周 7 天；周均浏览量 / 生前基线（倍数，截尾 20 倍）",
            "key_result": f"K={r03['k']}（seed={r03['seed']}，轮廓系数 {next(d['silhouette'] for d in r03['diag'] if d['k']==r03['k'])}，重采样 ARI {next(d['bootstrap_ari_mean'] for d in r03['diag'] if d['k']==r03['k'])}）；簇规模 {r03['sizes']}；簇形态 {' / '.join(r03['patterns'])}；非典型轨迹（离群或小簇）共 {len(r03['non_typical'])} 人并全部保留：{'、'.join(r03['non_typical'])}",
            "limitations": "Spark MLlib KMeans（k-means|| 初始化、seed=42、maxIter=300）；轮廓系数用 Spark ClusteringEvaluator(squaredEuclidean)，重采样 ARI 15 轮；38 周固定长度截去第 266–270 天；高倍数首周截尾至 20 倍",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R04", "title": "周年与平移对照的逐年倍数（百科 + B 站弹幕并列）",
            "figure_file": "figures/R04.png", "table_file": "tables/R04.csv",
            "sample_size": f"百科 {r04['anniversary_windows']} 个周年窗（5 人 × 2022–2025）；弹幕 {len(dm_ann)} 个窗（A 组 6 人 2022–2026，旧视频发布≥2 年）；底表 tables/anniversary_windows.csv、danmaku_anniversary_windows.csv",
            "window_and_unit": "周年 ±1 天共 3 天 vs 整窗平移 ±28 天共 6 天；日均浏览倍数与日均弹幕倍数并列",
            "key_result": "百科：张国荣四年 8.87/20.67/11.02/7.60 倍，金庸 1.43/0.96/0.92/0.72 倍；弹幕旧视频长尾回峰：张国荣忌日年均 2.69 倍（4/5 年>2x）、坂本龙一圣诞年均 5.43 倍（最高 12.0 倍），黄家驹/梅艳芳/邓丽君/方大同见底表",
            "limitations": "弹幕为实时弹幕池截断口径（非全量历史），2026 年截至采集日，未到的周年 obs=0；周年分析允许纳入无生前基线对象；榜单缺档时跳过该窗口；单次标题上榜按日计，不能解释为独立发帖人数",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R05", "title": "周年和安慰剂日期的差异",
            "figure_file": "figures/R05.png", "table_file": "tables/R05.csv",
            "sample_size": f"{r04['anniversary_windows']} 个周年窗口 vs {r04['placebo_windows']} 个安慰剂窗口（距周年 ±60/120/180/240 天）",
            "window_and_unit": "同为 3 天观察窗 + ±28 天 6 天对照；日均浏览倍数与倍数差",
            "key_result": f"周年倍数与安慰剂倍数配对比较 Wilcoxon p={r04['wilcoxon_p']:.4f}；逐人净效应见 R05.csv 与 anniversary_person_summary.csv；周年窗口榜单缺档 {r04['archive_gaps']} 个",
            "limitations": "安慰剂日期为固定偏移，可能恰逢生日、重映或突发新闻；事件表仅覆盖部分人物，重映与突发新闻需结合微博标题逐年复核",
            "reproduce_command": REPRO,
        },
    ]
    fields = ["figure_id", "title", "figure_file", "table_file", "sample_size",
              "window_and_unit", "key_result", "limitations", "reproduce_command"]
    write_csv(A_DIR / "results.csv", fields, rows)

    meta = {
        "python": platform.python_version(),
        "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__,
        "matplotlib": matplotlib.__version__, "scikit_learn": sklearn.__version__,
        "lifelines": lifelines.__version__, "seed": SEED,
        "pyspark": _pyspark_version(), "java_home": os.environ.get("JAVA_HOME", ""),
        "command": REPRO,
        "handoff_C": {
            "first_week_rows": len(fw),
            "first_week_full_window": int(fw["a_full_window"].sum()),
            "holdout": holdout,
        },
    }
    (A_DIR / "run_metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    print("A_DONE")


if __name__ == "__main__":
    main()
