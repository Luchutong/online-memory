# C · B 站扩容清洗（C 组）+ 热度预测、旧作复用与全库质检建模

负责论点一、三，协助论点四。交付 **C 组 10 人 B 站视频与弹幕 XML 清洗数据** + **2 种预测方法（含视频级大样本扩展）、4 张统计图、2 张结果图**。工作目录为 `data/clean/`（C 组文件）与 `analysis/C/`。由 D 写正文。

## 一、新增：B 站视频扩容与弹幕 XML 采集清洗（C 组 10 人）

负责人物（原 C 组 8 人 + 突发争议高流量人物 2 人）：
`zhang_xuefeng`（张雪峰）、`ref038`（左耳朵耗子/陈皓）、`yuan_longping`（袁隆平）、`deng_jiaxian`（邓稼先）、`stephen_hawking`（霍金）、`jin_yong`（金庸）、`qiong_yao`（琼瑶）、`li_yong`（李咏）、`barbie_hsu`（徐熙媛/大S）、`godfrey_gao`（高以翔）。

- [ ] 运行扩容采集与清洗脚本（本地 `data/raw/` 保持忽略，不入库）：
  ```bash
  python3 scripts/check.py --merge
  python3 scripts/expand_bilibili_videos.py --group C --target 200 --max-bfs-seeds 35
  python3 scripts/harvest_bilibili_danmaku.py --group C --per-person-top 15 --workers 1 --delay 1.0
  ```
- [ ] 人工抽检 `data/clean/bilibili_videos_C.csv` 每位人物 5–10 条标题，重点核验 `陈皓/耗子叔`、`李咏/李咏琪`、`大S/大S弯/大size` 等同名干扰已彻底排除。目标产出约 **1,800–2,100 条**视频及 **20 万–35 万+ 条**带发送日期的弹幕。
- [ ] 提交 `data/clean/bilibili_videos_C.csv`、`data/clean/bilibili_expansion_log_C.csv`、`data/clean/bilibili_danmaku_C.csv.gz`、`data/clean/bilibili_danmaku_coverage_C.csv`、`data/clean/bilibili_danmaku_summary_C.csv` 与 `data/pilot/bilibili_danmaku_xml_sample/C_*.xml`，通过 `python3 -m unittest discover -s tests`。

## 二、既有与升级建模任务（`analysis/C/`）

- [ ] **百科 41 人热度预测（岭回归 + 随机森林）**：保留以生前（−56 至 −8 天）与首周（0–6 天）特征预测第 31–90 天日均浏览量的留出评估与中位数基线（主指标 MAE），禁止使用未来信息。
- [ ] **新增：B 站 5,000+ 条扩容视频互动/长尾预测（岭回归 + 随机森林）**：
  - 合并 `data/clean/bilibili_videos_{A,B,C}.csv`（≥ 5,000 条）时，**先按 `bvid` 去重并检查跨组共同视频**（同一视频若同时提及多位人物而出现在两组中，须按统一归属规则去重或划入同一评估折，严防跨折泄漏）；再以视频元数据特征（人物维度、相对逝世日发布间隔 `publish_date - death_date`、时长 `duration_sec`、分区 `tname`、标题特征等）预测 `log1p(views)` 或 `log1p(danmaku)`，严格采用 **按 `person_id` 分组交叉验证（GroupKFold）** 或时间切分，并输出特征重要性与残差反例。
- [ ] **张雪峰跨来源季节复用对比**：保留 2025/2026 年 5–7 月微博每万条命中数与百科日浏览中位数对照，并结合扩容视频中张雪峰、陈皓、金庸、袁隆平的发布时间与弹幕日期（`send_date`）检验旧作长尾复用。
- [ ] **全库覆盖率与缺测质检 + 交叉复核**：在 `S01`、`S04`、`S05`、`S07` 中纳入新增 B 站视频与弹幕 XML 大数据层的采集量、有效 XML 覆盖率与实时池截断比例（`fetched_xml_danmaku / reported_danmaku`），不以零替代缺测；继续完成与 B 的盲审对照及对 A 结果的复跑核验。
- [ ] 在 `analysis/C/results.csv` 更新百科与 B 站大样本两组评估指标、复跑命令及下表 6 组图表与底表。

| 图号 | 交付内容 |
|---|---|
| S01 | 各来源采集、待核与纳入数量（含百科、热搜归档、精标社媒、B 站扩容视频与弹幕 XML） |
| S04 | 作品相对逝世日的发布时间分布（精标与 B 站扩容全集） |
| S05 | 各平台互动字段缺测率与弹幕 XML 覆盖/截断率 |
| S07 | 各人物逝后作品与弹幕体量分布 |
| R06 | 张雪峰两年 5–7 月榜单与查阅量分面图（可附弹幕/切片复用对照） |
| R09 | 留出集上的岭回归、随机森林与基线误差对比（百科 41 人 + B 站 5,000+ 视频双口径） |
