"""B 部分一键复算：在仓库根目录执行

    python3 scripts/check.py --merge
    python3 scripts/expand_bilibili_videos.py --group B --target 200 --max-bfs-seeds 35
    python3 scripts/harvest_bilibili_danmaku.py --group B --per-person-top 15 --workers 1 --delay 1.0
    python3 analysis/B/run_all.py

产出 analysis/B/figures/S02..R11.png、tables/*.csv 与 results.csv、run_metadata.json。
扩容与弹幕文件缺失时，脚本自动退回精标口径并照常产出图表；历史弹幕快照缺失时跳过 R11。
"""
from __future__ import annotations

import json
import platform
import sys
from importlib import metadata
from pathlib import Path

import matplotlib
import numpy
import sklearn

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import B_DIR, SEED, TAB_DIR, ensure_dirs, load_social, write_csv
from coverage import build_s02, build_s03, build_s06
from sample import build_s08, build_sample, annotate
from identity_audit import build_r07
from classify import build_r08
from ai_review import build_r10
from history_shift import build_r11
from large_scale import (
    danmaku_totals, danmaku_yearly, load_expanded, predict_titles, source_mix,
    summarise_predictions,
)

REPRO = ("python3 scripts/check.py --merge && "
         "python3 scripts/expand_bilibili_videos.py --group B --target 200 --max-bfs-seeds 35 && "
         "python3 scripts/harvest_bilibili_danmaku.py --group B --per-person-top 15 --workers 1 --delay 1.0 && "
         "python3 scripts/harvest_bilibili_history_danmaku.py --group B "
         "--targets-csv docs/expansion_tasks/history_targets_B.csv --parse-only && "
         "python3 analysis/B/run_all.py")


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


def trend_of(yearly, pid="kobe", min_dm=500):
    sub = [r for r in yearly if r["person_id"] == pid and int(r["danmaku"]) >= min_dm]
    if len(sub) < 2:
        return None
    sub.sort(key=lambda r: r["year"])
    first, last = sub[0], sub[-1]
    return {"first_year": first["year"], "first_symbol": first["symbol_share"],
            "first_identity": first["identity_share"], "last_year": last["year"],
            "last_symbol": last["symbol_share"], "last_identity": last["identity_share"]}


def main():
    ensure_dirs()
    items, topics, roster, logs = load_social()
    sample = build_sample(items)
    labelled = annotate(sample)
    fields = ["sample_id", "person_id", "platform", "item_type", "item_id", "title",
              "initial_class", "initial_identity", "relabel_class", "name_in_title",
              "nickname_in_title", "source_url"]
    write_csv(TAB_DIR / "sample_B.csv", fields, labelled)

    expanded = load_expanded()
    pred_rows, pred_metrics = predict_titles(labelled, expanded)
    per_person_pred, year_rows = summarise_predictions(pred_rows) if pred_rows else ([], [])
    source_rows = source_mix(expanded) if expanded else []
    dm_yearly = danmaku_yearly()
    dm_total = danmaku_totals()
    trend = trend_of(dm_yearly)

    s08 = build_s08(logs, source_rows)
    s02 = build_s02(items, roster, expanded)
    s03 = build_s03(items, topics, roster, expanded, dm_total)
    s06 = build_s06(items, year_rows)
    r07 = build_r07(labelled, dm_yearly)
    r08 = build_r08(labelled, year_rows)
    r10 = build_r10(items)
    r11 = build_r11()

    exp_note = (f"扩容 {len(expanded)} 条视频、弹幕 {dm_total:,} 条" if expanded else "未纳入扩容数据")
    pred_note = ""
    if per_person_pred:
        top = per_person_pred[0]
        pred_note = (f"扩容标题自动预测：玩梗 {top['玩梗_share']}%、复用 {top['复用_share']}%、"
                     f"致敬 {top['致敬_share']}%（{top['person_id']}）")
    trend_note = ""
    if trend:
        trend_note = (f"科比弹幕符号词占比 {trend['first_year']} 年 {trend['first_symbol']}% → "
                      f"{trend['last_year']} 年 {trend['last_symbol']}%；身份词 "
                      f"{trend['first_identity']}% → {trend['last_identity']}%")

    hist_note = ""
    if r11.get("shifts"):
        d = {s["person_id"]: s for s in r11["shifts"]}
        parts = []
        if d.get("kobe"):
            k = d["kobe"]
            parts.append(f"科比符号玩梗词 {k['symbol_share_first']}% → {k['symbol_share_last']}%"
                         f"（峰值在 {k['symbol_peak_date']}）")
        if d.get("coco_lee"):
            c = d["coco_lee"]
            parts.append(f"李玟哀悼词 {c['grief_share_first']}% → {c['grief_share_last']}%、"
                         f"作品记忆词 {c['identity_only_share_first']}% → {c['identity_only_share_last']}%")
        if d.get("billy_herrington"):
            b = d["billy_herrington"]
            parts.append(f"比利哀悼词 {b['grief_share_first']}% → {b['grief_share_last']}%")
        hist_note = "；".join(parts)

    rows = [
        {
            "figure_id": "S02", "title": "30 人与三平台/B 站扩容视频覆盖矩阵",
            "figure_file": "figures/S02.png", "table_file": "tables/S02.csv",
            "sample_size": f"30 人 × 4 列（B站精标 {s02['curated']}、扩容新增 {s02['expanded']}、微博、抖音）",
            "window_and_unit": "精标全样本 + B 站扩容表；条（不含 589 条话题入口）",
            "key_result": f"90 个精标格中 {s02['cells']} 个非零；B 站扩容新增 {s02['expanded']} 条，"
                          f"覆盖 {len({r['person_id'] for r in expanded}) if expanded else 0}/10 位 B 组人物",
            "limitations": "扩容表来自相关推荐 BFS 与站内检索，非概率抽样；覆盖差异同时受配额与平台可检索量影响",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "S03", "title": "单条作品、话题入口与弹幕 XML 大样本构成",
            "figure_file": "figures/S03.png", "table_file": "tables/S03.csv",
            "sample_size": f"精标 {s03['items']} 条、话题 {s03['topics']} 条、扩容视频 {s03['expanded']} 条、"
                           f"弹幕 {s03['danmaku']:,} 条",
            "window_and_unit": "1,932 条纳入条目 + 扩容表 + 弹幕清洗表；条",
            "key_result": f"话题入口占精标 {s03['topics'] / (s03['items'] + s03['topics']):.1%}；"
                          f"扩容视频体量已是精标单条的 {s03['expanded'] / max(s03['items'], 1):.1f} 倍",
            "limitations": "话题页只用于发现线索；扩容视频与精标口径不同，不能直接相加；弹幕仅覆盖每人弹幕量最高的 15 条视频",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "S06", "title": "八类记忆标签分布（含大样本自动预测对照）",
            "figure_file": "figures/S06.png", "table_file": "tables/S06.csv",
            "sample_size": f"精标 1,343 条单条内容 + 扩容 {len(expanded)} 条视频标题",
            "window_and_unit": "条与占比；右图为按发布年的预测占比",
            "key_result": "精标中生平与复用合计过半；扩容标题的自动预测以复用为主，" + (pred_note or "未跑扩容预测"),
            "limitations": "八类标签来自采集期关键词初标；右图为模型自动预测，非人工标注，只作分布对照",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "S08", "title": "抽样关键词、排序方式与 BFS 扩容来源分布",
            "figure_file": "figures/S08.png", "table_file": "tables/S08.csv",
            "sample_size": f"{len(logs)} 条采样日志，{s08['keywords']} 个检索词；扩容来源 {len(source_rows)} 人",
            "window_and_unit": "四条采集线日志 + 扩容日志；条",
            "key_result": "检索词集中在本名与绰号/梗词；扩容来源以相关推荐 BFS 为主，站内检索补充有限",
            "limitations": "日志由四人分别填写，排序方式命名未统一；“未记录”单列；BFS 依赖种子质量，存在同圈层聚集",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R07", "title": "姓名显现、独立身份复标与弹幕符号演化对照",
            "figure_file": "figures/R07.png", "table_file": "tables/R07.csv",
            "sample_size": f"复标样本 {r07['n']} 条（含科比 30 条 B 站作品）；弹幕 {dm_total:,} 条",
            "window_and_unit": "标题表层 + 弹幕发送年份；条、占比",
            "key_result": f"科比 30 条中玩梗 {r07['kobe_meme'][0]}/{r07['kobe_meme'][1]} 条标题含姓名，"
                          f"其余 {r07['kobe_other'][0]}/{r07['kobe_other'][1]} 条含姓名；"
                          f"身份保留度初标—复标一致率 {r07['agreement']:.1%}，κ={r07['kappa']:.3f}；"
                          + (trend_note or "弹幕年度演化未生成"),
            "limitations": "只判标题是否出现姓名/绰号，未核画面与配音；一致率为同一标注者的初标—复标比较，跨标注者 κ 待 C 返回；弹幕词表为预设，未做同义词扩展，且刻意不含“直升机”等事故细节词（避免复述二次伤害、符合平台规范，且该词无法区分悼念与嘲弄）",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R08", "title": "内容分类混淆矩阵、误判例与扩容标题泛化分布",
            "figure_file": "figures/R08.png", "table_file": "tables/R08.csv",
            "sample_size": f"复标 {r08['n']} 条（五折分组交叉验证）；扩容预测 {pred_metrics.get('n', 0)} 条",
            "window_and_unit": "标题字符 2–3 gram TF-IDF；组=人物+近重复簇",
            "key_result": f"宏平均 F1={r08['macro_f1']:.3f}、准确率={r08['accuracy']:.3f}；"
                          f"掩去姓名后 {r08['macro_f1_masked']:.3f}（{r08['delta']:+.3f}）；"
                          + (pred_note or "未跑扩容预测"),
            "limitations": "致敬类样本少、单类召回偏低；扩容标题为自动预测且同人作品高度同质，泛化分布不能当作真实内容结构",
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
            "limitations": "只核公开页面与标题，未查授权合同；未知不等于未授权；扩容视频未逐条复核授权",
            "reproduce_command": REPRO,
        },
        {
            "figure_id": "R11", "title": "历史弹幕跨年语义拐点（周年快照）",
            "figure_file": "figures/R11.png", "table_file": "tables/R11_history.csv",
            "sample_size": f"{r11['people']} 人 × {r11['snapshots']} 次快照，共 {r11['n']:,} 条历史弹幕",
            "window_and_unit": "4 条高播视频 × 4 个周年节点；条与占该快照弹幕的比例",
            "key_result": hist_note or "未取得历史弹幕快照",
            "limitations": "每快照只返回截至该日的近端一段弹幕（受分片上限约束），比较的是“节点近端话语”而非全量累计；"
                           "身份词表含 rip/一路走好/致敬 等与哀悼词重叠的表述，图中改为“去掉哀悼词的本名/作品记忆词”；"
                           "抓取需本人登录态，通过本机浏览器页面内请求完成，脚本不接收也不保存 Cookie",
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
            "expansion": {"videos": len(expanded), "danmaku": dm_total,
                          "people": len({r["person_id"] for r in expanded}) if expanded else 0},
            "history": {"danmaku": r11["n"], "snapshots": r11["snapshots"],
                        "people": r11["people"]},
            "outputs": {"figures": 8, "tables": 13}}
    (B_DIR / "run_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    print(json.dumps({"sample": len(labelled), "r07_kappa": r07["kappa"],
                      "r08_f1": r08["macro_f1"], "expanded": len(expanded),
                      "danmaku": dm_total, "history": r11["n"], "trend": trend},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
