# B · B 站扩容清洗（B 组 10 人）+ 内容分类、身份线索与数字纪念建模

负责报告论点四、五：交付 **B 组 10 人 B 站视频与弹幕 XML 清洗数据**、**精标小样本与扩容大样本两套口径**、**7 组图表**。数据起点为 [12f4d4a](https://github.com/Luchutong/online-memory/tree/12f4d4a)，扩容数据在 `data/clean/`，分析在 `analysis/B/`，正文由 D 撰写。

## 复跑（按序）

```bash
python3 scripts/check.py --merge
python3 scripts/expand_bilibili_videos.py --group B --target 200 --max-bfs-seeds 35
python3 scripts/harvest_bilibili_danmaku.py --group B --per-person-top 15 --workers 1 --delay 1.0
python3 analysis/B/run_all.py
python3 analysis/B/qc.py
python3 -m unittest discover -s tests
```

扩容与弹幕缺失时 `run_all.py` 自动退回精标口径并照常出图。Python 3.14.10、scikit-learn 1.10.0、matplotlib 3.11.2，随机种子 42（见 `run_metadata.json`）。

## 一、B 站扩容与弹幕（新增）

| 人物 | 视频数 | 人物 | 视频数 |
|---|---:|---|---:|
| 李小龙 | 220 | 赵忠祥 | 185 |
| 科比 | 218 | 墨茶Official | 100 |
| 迈克尔·杰克逊 | 208 | 比利·海灵顿 | 73 |
| 鸟山明 | 205 | 乔任梁 | 203 |
| 李玟 | 202 | 吴孟达 | 201 |

合计 **1,818 条**视频（去重后按 bvid 唯一），均带 cid、发布日期、播放/点赞/评论/收藏/投币/弹幕量与发现来源；弹幕清洗表 **245,357 条**，来自每人弹幕量最高的 15 条视频共 150 个 XML，全部成功（`bilibili_danmaku_coverage_B.csv`），只保留 `send_date`、播放时间点与文本，**已删除 `user_crc32`**，pilot 仅保留 4 个脱敏 XML。

**人工抽检**（`tables/QC_probes.csv`、`tables/QC_sample.csv`）：任务书点名的 4 类同名干扰（李玟雨、科比·梅努、达叔传奇、墨茶色）命中数均为 **0**；每人随机 8 条共 80 条抽检中 1 条误命中（“僵王的陨落”关卡标题），另记录 5 条同类存疑（游戏副本“王的陨落”、比喻式“内地吴孟达”），未逐条删除，保留原始发现来源以便复核。

## 二、建模（精标 → 大样本泛化）

- **精标**：170 条复标样本（科比/比利/赵忠祥/吴孟达各 30，知识复用 30，致敬补充 20），可三分类 163 条；五折分组交叉验证（组=人物+近重复簇）宏平均 **F1=0.752**、准确率 0.816，掩去姓名后 0.748（+0.004）。
- **大样本**：同一分类器直接作用于 1,818 条扩容标题，预测分布 **致敬 18.4%、复用 71.3%、玩梗 10.3%**；玩梗占比由 2024 年 2.6% 升至 2025 年 12.5%、2026 年 16.6%，科比单人玩梗占比 42.7%。
- **弹幕年度演化**：科比弹幕的身份/致敬词占比由 2024 年 16.3% 降至 2026 年 5.6%，同期符号玩梗词稳定在 3.8%–3.9%，即“身份指代弱化、梗符号延续”；赵忠祥 2020 年身份词 19.3%、2022 年后回落至 1% 以下。弹幕 XML 只保留近期评论，科比序列仅覆盖 2024–2026，不能据此判断 2020 年的拐点。
- **AI 复核**：22 条初标中，生成式模拟 12、事件报道 7、剪辑再传播 2、原作留存 1；授权可查 7 条、未知 15 条。

## 三、任务清单完成情况

| 任务项 | 交付 |
|---|---|
| B 组扩容采集与清洗 | `data/clean/bilibili_videos_B.csv`（1,818 条）、`bilibili_expansion_log_B.csv`、`data/pilot/bilibili_danmaku_xml_sample/B_*.xml` |
| 弹幕 XML 采集与清洗 | `bilibili_danmaku_B.csv.gz`（245,357 条）、`bilibili_danmaku_coverage_B.csv`、`bilibili_danmaku_summary_B.csv` |
| 人工抽检与同名干扰核验 | `tables/QC_probes.csv`、`tables/QC_sample.csv` |
| 精标、盲审与 AI 逐条复核 | `tables/sample_B.csv`、`blind_for_C.csv`、`R10.csv` |
| 分类器 + 大规模标题/弹幕应用 | `classify.py`、`large_scale.py`、`R08*.csv`、`R07_danmaku.csv` |
| 7 组图表与底表 | S02、S03、S06、S08、R07、R08、R10（`figures/`、`tables/`、`results.csv`） |

## 四、局限

- 扩容语料来自相关推荐 BFS 与站内检索，属定向滚雪球，不是概率抽样；BFS 倾向同圈层，容易高估玩梗密度。
- 弹幕 XML 仅返回部分历史评论，科比样本集中在 2024–2026；词表为预设（牢大/曼巴/孩子 vs 科比/24/青春等），未做同义词扩展，也未区分反讽。
- 扩容标题的类别为模型自动预测，非人工标注，只用于分布对照；致敬类精标仅 31 条，单类召回 0.42。
- 抽检只覆盖 80 条标题与 4 个探针，未做全量人工去噪；“存疑”条目按要求保留并标注。
- 跨标注者 κ 仍待 C 回填 `blind_for_C.csv`；身份线索只判标题表层，未核画面与配音。
- **弹幕词表边界**：符号词固定为牢大/曼巴/孩子/冰红茶，身份词为科比/24/青春/RIP 等；**刻意不加入“直升机”等事故细节词**——一是复述事故细节会造成二次伤害并触碰平台社区规范，二是该词在弹幕中同时被悼念与嘲弄使用，无法区分语义，加入会系统性高估玩梗比例。因此词表结果应读作下限估计。

## 五、进阶拓展（Round-2）进度

- 任务一（扩容 + 实时弹幕 XML）已完成并入库：1,818 条视频、245,357 条弹幕。
- 任务二（跨年历史弹幕快照，Protobuf）目标为科比央视新闻缅怀报道（160.1 万播放）、比利逝世报道、李玟《刀马旦》、墨茶事件报道，共 16 个快照日（`docs/expansion_tasks/history_targets_B.csv`）；**待本人在终端静默导入 `BILI_SESSDATA` 后执行**，产出 `data/clean/bilibili_history_danmaku_B.csv.gz` 与 `bilibili_history_coverage_B.csv`。
- 任务三（巨量算数抖音人群画像）已生成 10 行骨架 `data/clean/douyin_oceanengine_profile_B.csv`，**待本人手机号登录巨量算数后回填**；官方未收录者保持数值列留空并在 `notes` 注明。

## 交接

- **给 C**：`tables/blind_for_C.csv` 60 条（已隐藏初标与检索词），回填后计算跨标注者 κ。
- **给 D**：精标口径用 `r08` 的 0.752 与 7/16、13/14；大样本口径用 18.4/71.3/10.3 与弹幕 16.3%→5.6%、3.8%→3.9%；两张底表 `R08_expanded.csv`、`R07_danmaku.csv` 可直接取数，注意在正文标注“自动预测/定向抽样”。
