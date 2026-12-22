"""B 部分一键复算：在仓库根目录执行

    python3 scripts/check.py --merge
    python3 analysis/B/run_all.py

产出 analysis/B/figures/S02..R10.png、tables/*.csv 与 results.csv、run_metadata.json。
"""
from __future__ import annotations

import json
import platform
import random
import sys
from importlib import metadata
from pathlib import Path

import matplotlib
import numpy
import sklearn

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import B_DIR, SEED, ensure_dirs, load_social, read_csv, write_csv
from coverage import build_s02, build_s03, build_s06
from sample import build_s08, build_sample, annotate
from identity_audit import build_r07
from classify import build_r08
from ai_review import build_r10

REPRO = "python3 scripts/check.py --merge && python3 analysis/B/run_all.py"


def versions():
    out = {"python": platform.python_version(), "numpy": numpy.__version__,
           "scikit-learn": sklearn.__version__, "matplotlib": matplotlib.__version__,
           "seed": SEED}
    for pkg in ("pandas", "scipy"):
        try:
            out[pkg] = metadata.version(pkg)
        except Exception:
            out[pkg] = "n/a"
    return out


def main():
    ensure_dirs()
    items, topics, roster, logs = load_social()
    sample = build_sample(items)
    labelled = annotate(sample)

    from common import TAB_DIR
    fields = ["sample_id", "person_id", "platform", "item_type", "item_id", "title",
              "initial_class", "initial_identity", "relabel_class", "name_in_title",
              "nickname_in_title", "source_url"]
    write_csv(TAB_DIR / "sample_B.csv", fields, labelled)
    s08 = build_s08(logs)
    s02 = build_s02(items, roster)
    s03 = build_s03(items, topics, roster)
    s06 = build_s06(items)
    r07 = build_r07(labelled)
    r08 = build_r08(labelled)
    r10 = build_r10(items)

    rows = [
        {
            "figure_id": "S02", "title": "30 人与三平台的单条内容覆盖矩阵",
            "figure_file": "figures/S02.png", "table_file": "tables/S02.csv",
            "sample_size": f"30 人 × 3 平台；{s02['total']} 条单条内容",
            "window_and_unit": "全样本；条（不含 589 条话题入口）",
            "key_result": f"90 个格中 {s02['cells']} 个有内容；微博/抖音单条覆盖明显少于 B 站",
            "limitations": "只统计已通过校验的条目；话题入口与试采数据不计入；覆盖差异同时受采集配额影响，不能当作平台真实存量比例",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "S03", "title": "单条作品与话题入口构成",
            "figure_file": "figures/S03.png", "table_file": "tables/S03.csv",
            "sample_size": f"{s03['items']} 条单条内容、{s03['topics']} 条话题入口",
            "window_and_unit": "1,932 条纳入条目；条",
            "key_result": f"话题入口占 {s03['topics'] / (s03['items'] + s03['topics']):.1%}，"
                          "抖音侧话题占比最高；逐人构成差异大",
            "limitations": "话题页只用于发现线索，其日期多为预设纪念日，不能用于证明周年效应；话题不并入单条内容统计",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "S06", "title": "八类记忆标签的样本分布",
            "figure_file": "figures/S06.png", "table_file": "tables/S06.csv",
            "sample_size": "1,343 条单条内容",
            "window_and_unit": "全样本；条与占比",
            "key_result": "生平与复用两类合计过半，玩梗、周期、AI 复活与争议均为少数类；三类平台构成不同",
            "limitations": "八类标签来自采集期关键词初标，含循环论证风险；分布反映抽样设计而非全网内容结构",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "S08", "title": "抽样关键词与排序方式分布",
            "figure_file": "figures/S08.png", "table_file": "tables/S08.csv",
            "sample_size": f"{len(logs)} 条采样日志，{s08['keywords']} 个不同检索词",
            "window_and_unit": "四条采集线全部日志；条",
            "key_result": "检索词集中在本名与绰号/梗词；平台间排序方式记录不一致，抖音多为综合排序",
            "limitations": "日志由四人分别填写，排序方式命名未完全统一；未记录的平台默认排序按“未记录”单列",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R07", "title": "姓名显现与独立身份复标对照",
            "figure_file": "figures/R07.png", "table_file": "tables/R07.csv",
            "sample_size": f"复标样本 {r07['n']} 条（含科比 30 条 B 站作品）",
            "window_and_unit": "标题表层；条与比例",
            "key_result": f"科比 30 条中玩梗 {r07['kobe_meme'][0]}/{r07['kobe_meme'][1]} 条标题含姓名，"
                          f"其余 {r07['kobe_other'][0]}/{r07['kobe_other'][1]} 条含姓名；"
                          f"身份保留度初标—复标一致率 {r07['agreement']:.1%}，κ={r07['kappa']:.3f}",
            "limitations": "只判标题是否出现姓名/绰号，未核画面与配音；一致率为同一标注者的初标—复标比较，跨标注者 κ 待 C 返回盲审后回填；不能据此断言观众遗忘",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R08", "title": "内容分类混淆矩阵及误判例",
            "figure_file": "figures/R08.png", "table_file": "tables/R08.csv",
            "sample_size": f"{r08['n']} 条复标样本（" + "、".join(f"{k} {v}" for k, v in r08["classes"].items()) + "）",
            "window_and_unit": "标题字符 2–3 gram TF-IDF；五折分组交叉验证（人物 + 近重复簇）",
            "key_result": f"宏平均 F1={r08['macro_f1']:.3f}、准确率={r08['accuracy']:.3f}；"
                          f"掩去姓名与绰号后 F1={r08['macro_f1_masked']:.3f}（变化 {r08['delta']:+.3f}）",
            "limitations": "致敬类样本偏少，单类指标不稳定；标签由单一标注者完成；近重复阈值 0.7 为预设值，未做敏感性扫描",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R10", "title": "数字纪念与 AI 标签复核前后流向",
            "figure_file": "figures/R10.png", "table_file": "tables/R10.csv",
            "sample_size": f"{r10['n']} 条初标 ai_afterlife 的单条内容",
            "window_and_unit": "逐条复核；条",
            "key_result": f"生成式模拟 {r10['categories'].get('生成式模拟', 0)} 条、事件报道 "
                          f"{r10['categories'].get('事件报道', 0)} 条、剪辑再传播 "
                          f"{r10['categories'].get('剪辑再传播', 0)} 条、原作留存 "
                          f"{r10['categories'].get('原作留存', 0)} 条；"
                          f"授权可查 {r10['authorization'].get('可查', 0)} 条、未知 "
                          f"{r10['authorization'].get('未知', 0)} 条",
            "limitations": "只核公开页面与标题，未查授权合同；把 22 条统一称作“AI 复活视频”会误纳账号纪念报道；未知不等于未授权",
            "reproduce_command": REPRO,
        },
    ]
    write_csv(B_DIR / "results.csv",
              ["figure_id", "title", "figure_file", "table_file", "sample_size",
               "window_and_unit", "key_result", "limitations", "reproduce_command"], rows)

    meta = {**versions(),
            "sampling": {"seed": SEED, "kobe": 30, "billy": 30, "zhao": 30, "ng": 30,
                         "knowledge_reuse": 30, "tribute_supplement": 20},
            "cv": {"folds": r08["folds"], "near_dup_jaccard": 0.7},
            "outputs": {"figures": 7, "tables": 8}}
    (B_DIR / "run_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    print(json.dumps({"sample": len(labelled), "r07": r07["kappa"], "r08_f1": r08["macro_f1"],
                      "r10": r10["categories"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
