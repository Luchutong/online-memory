# B · B 站扩容清洗（B 组）+ 内容分类、人物身份线索与数字纪念建模

负责论点四、五，交付 **B 组 10 人 B 站视频与弹幕 XML 清洗数据** + **1 种分类方法（含大规模文本扩展）、4 张统计图、3 张结果图**。工作目录为 `data/clean/`（B 组文件）与 `analysis/B/`。由 D 写正文。

## 一、新增：B 站视频扩容与弹幕 XML 采集清洗（B 组 10 人）

负责人物（原 B 组 7 人 + AI 复活与数字墓碑核心人物 3 人）：
`kobe`（科比）、`billy_herrington`（比利·海灵顿）、`zhao_zhongxiang`（赵忠祥）、`michael_jackson`（迈克尔·杰克逊）、`akira_toriyama`（鸟山明）、`ng_man_tat`（吴孟达）、`bruce_lee`（李小龙）、`coco_lee`（李玟）、`qiao_renliang`（乔任梁）、`mocha_official`（墨茶Official）。

- [ ] 运行扩容采集与清洗脚本（本地 `data/raw/` 保持忽略，不入库）：
  ```bash
  python3 scripts/check.py --merge
  python3 scripts/expand_bilibili_videos.py --group B --target 200 --max-bfs-seeds 35
  python3 scripts/harvest_bilibili_danmaku.py --group B --per-person-top 15 --workers 1 --delay 1.0
  ```
- [ ] 人工抽检 `data/clean/bilibili_videos_B.csv` 每位人物 5–10 条标题，重点核验同名干扰（如 `李玟雨`、`科比·梅努`、`达叔传奇`、`墨茶色` 是否已被脚本全部排除）。目标产出约 **1,600–2,000 条**视频及 **15 万–30 万+ 条**带发送日期的弹幕。
- [ ] 提交 `data/clean/bilibili_videos_B.csv`、`data/clean/bilibili_expansion_log_B.csv`、`data/clean/bilibili_danmaku_B.csv.gz`、`data/clean/bilibili_danmaku_coverage_B.csv`、`data/clean/bilibili_danmaku_summary_B.csv` 与 `data/pilot/bilibili_danmaku_xml_sample/B_*.xml`，通过 `python3 -m unittest discover -s tests`。

## 二、既有与升级建模任务（`analysis/B/`）

- [ ] **人工精标与盲审复核**：保留三平台精标表（`scratch/social_accepted.csv`）上的抽样、与 C 交叉盲审（一致率、Cohen's κ、分歧裁决），以及 22 条初标 `ai_afterlife` 内容的逐条复核与授权证据表。
- [ ] **TF-IDF + 逻辑回归分类（精标训练 → 大规模扩容泛化）**：
  - 在独立盲审精标样本上按人物分组交叉验证（词表只在训练折拟合），报告宏平均 F1、混淆矩阵及移除姓名词后的敏感性。
  - **新增**：将上述分类器及严格词典规则应用到合并后的 **5,000+ 条 B 站扩容视频标题** 与 **数十万条 B 站弹幕文本**（`data/clean/bilibili_danmaku_{A,B,C}.csv.gz`），重点量化：
    1. 科比/比利·海灵顿/赵忠祥等人物弹幕中**“符号玩梗词（如牢大/曼巴/冰红茶/孩子）”与“真实身份/致敬词（如科比/24/青春/RIP）”按 `send_date` 的年度占比演化**，从大样本直接验证“身份剥离拐点”；
    2. 李玟/乔任梁/墨茶Official 等人物在扩容视频与弹幕中“悼念/数字墓碑”与“AI 复活伦理质疑”的分布比例。
- [ ] 在 `analysis/B/results.csv` 更新精标与大样本两套口径的关键数字、误差、复跑命令及下表 7 组图表与底表。

| 图号 | 交付内容 |
|---|---|
| S02 | 30 人与三平台/B 站扩容视频覆盖矩阵 |
| S03 | 单条作品、话题入口与弹幕 XML 大样本构成 |
| S06 | 八类记忆标签样本分布（含大样本自动预测对照） |
| S08 | 抽样关键词、排序方式与 BFS 扩容来源分布 |
| R07 | 姓名显现、独立身份复标与弹幕符号演化对照 |
| R08 | 内容分类混淆矩阵、误判例与扩容标题泛化分布 |
| R10 | 数字纪念与 AI 标签复核前后流向 |
