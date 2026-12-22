# A · B 站扩容清洗 + 关注轨迹、回落时间与周年效应（交付说明）

负责论点一、二，交付 A 组 10 人 B 站视频与弹幕 XML 清洗数据、Spark MLlib K-means、AFT 回归两种方法，以及 S09/S10、R01–R05 七组图表。正文由 D 撰写。百科建模只读 `scratch/accepted.csv` 中 `metric=views` 的已通过日记录，不叠加分端和试采数据；弹幕对照另用 A 组 B 站公开视频/弹幕大样本，两类口径在结果中分别标注。

## 复跑

```bash
python3 scripts/check.py --merge
python3 scripts/expand_bilibili_videos.py --group A --target 200 --max-bfs-seeds 35
python3 scripts/harvest_bilibili_danmaku.py --group A --per-person-top 15 --workers 1 --delay 1.0
python3 analysis/A/run_all.py
```

进阶拓展（跨年历史弹幕快照与抖音人群画像，需本人登录态，勿提交凭据）：

```bash
# 在本机静默导入 B 站 SESSDATA 后运行（不回显、不写文件），仅 15 次低频定点请求
python3 scripts/harvest_bilibili_history_danmaku.py --group A --targets-csv docs/expansion_tasks/history_targets_A.csv --delay 2.5
python3 analysis/A/history_snapshot_anniversary.py
```

前两条为 A 组 B 站扩容采集（零登录公开接口、礼貌限速、断点续传），原始 `data/raw/` 不入库；`data/clean/` 下只提交脱敏清洗表与脱敏 XML 样本。

依赖版本与随机种子见 `run_metadata.json`；本次实测为 Python 3.13.14、numpy 2.5.5、pandas 2.3.3、scipy 1.18.1、matplotlib 3.11.2、scikit-learn 1.10.0、lifelines 0.30.3、PySpark 3.5.10（JDK 1.8），随机种子 **42**。所有结果图与同号底表位于 `figures/`、`tables/`，逐图摘要填入 `results.csv`。

## 任务清单完成情况

| 任务项 | 交付 |
|---|---|
| A 组 10 人 B 站视频扩容 + 弹幕 XML 采集清洗（脱敏） | `data/clean/bilibili_videos_A.csv`（2049 条）、`bilibili_expansion_log_A.csv`、`bilibili_danmaku_A.csv.gz`（278,218 条）、`bilibili_danmaku_coverage_A.csv`、`bilibili_danmaku_summary_A.csv`、`data/pilot/bilibili_danmaku_xml_sample/A_*.xml`（4 份脱敏样本） |
| 日表覆盖、缺日与排除理由；−56..−8 基线；完整窗口筛选 | `S10.csv`、`S10.png`；36 人入选（核心 16 人），逐人排除理由在表内 |
| 科比、张雪峰绝对量/相对量；回落日；右删失 | `R01.csv/.png`、`decay_censoring.csv`；科比第 155 天回落，张雪峰 270 天内删失 |
| AFT 回归、删失人数、效应区间、与非参数生存曲线比较；3x/5x 与消息日 ±1 天敏感性 | `aft_regression.csv`、`aft_vs_km.csv`、`R02.csv/.png` |
| Spark MLlib K-means 周轨迹聚类；K、种子、轮廓系数、重采样稳定性；保留非典型人物 | `cluster_diagnostics.csv`、`cluster_labels.csv`、`R03.csv/.png` |
| 5 人 2022–2025 周年；±28 天平移对照；非周年安慰剂；榜单缺档/重映/突发新闻 | `anniversary_windows.csv`、`placebo_windows.csv`、`R04.csv/.png`、`R05.csv/.png` |
| 新增：B 站旧视频弹幕周年/长尾回峰，与百科倍数并列 | `danmaku_anniversary_windows.csv`、`danmaku_anniversary_summary.csv`；R04 图双面板（百科 + 弹幕） |
| 给 C 核对首周特征、复跑 C 留出评估；向 D 提交回落/删失表、聚类标签、周年底表与 7 组图 | `first_week_handoff_C.csv`、`holdout_rerun_C.csv`、`holdout_summary_C.csv`；本目录全部图表与底表 |

## 口径与关键结果

- **回落**：以逝世日为第 0 天，生前第 −56 至 −8 天（49 天）日浏览中位数为基线；自第 7 天起，连续 14 天**以当日结尾的七日移动中位数**低于 2 倍基线，取首日为回落日；共同随访至第 270 天，最后可判定起始日为第 257 天，未达者按右删失。
- **生存分析**：2 倍基线下 36 人中 31 人回落、5 人右删失；KM 中位回落 66 天，Weibull AFT 中位 55.36 天。AFT 时间比：log(生前基线) 0.669 [0.509, 0.879]；核心名单 5.25 [1.81, 15.26]；首周倍数 1.020 [1.002, 1.038]。核心/非核心 log-rank p=0.1353，不据此断言两组回落分布显著不同。
- **聚类**：第 0–265 天切为 38 个完整周，周均浏览按生前基线归一、截尾 20 倍；Spark MLlib K-means 比较 K=2..6 的轮廓系数与 15 次重采样 ARI，综合最优 K=4（轮廓 0.4242，ARI 0.5521，簇规模 23/10/1/2）。非典型轨迹（离群或小簇）3 人全部保留：ref045、ref086、张雪峰。逐 K 诊断见 `cluster_diagnostics.csv`。
- **周年（百科）**：张国荣 2022–2025 年倍数为 8.87/20.67/11.02/7.60，金庸为 1.43/0.96/0.92/0.72；20 个周年窗口对 160 个安慰剂窗口（距周年 ±60/120/180/240 天）配对比较，Wilcoxon p=0.0001。周年窗口微博归档缺档 0 个，窗口内标题日数与事件逐窗记录于底表。
- **周年（B 站弹幕长尾回峰）**：以发布≥2 年的旧视频为对象，取周年/纪念日 ±1 天 vs 平移 ±28 天的日均弹幕倍数。张国荣忌日（4/1）年均 2.69 倍、5 年中 4 年 >2 倍；坂本龙一圣诞作品回峰年均 5.43 倍、最高 12.0 倍；黄家驹 1.90 倍、梅艳芳 1.56 倍。邓丽君、方大同旧视频样本稀疏（多数视频发布不满 2 年），倍数不稳健。**弹幕为实时弹幕池截断口径，非全量历史；2026 年数据截至采集日，未到的周年 obs=0，解读需谨慎。**
- **跨年历史弹幕快照（解决实时池截断）**：以本人 B 站登录态对 4 条经典老视频 × 11–15 个年度忌日/节日节点定点拉取历史 `seg.so`（Protobuf 解码并丢弃 `midHash`），共 15 快照、43,000 条脱敏历史弹幕（`bilibili_history_danmaku_A.csv.gz`、`bilibili_history_coverage_A.csv`）。同快照内以「忌日/节日 2 天 vs 前 27 天」日均弹幕计倍数，仅保留对照窗未被条数上限截断的 12 个快照（`history_snapshot_anniversary.csv`）：张国荣 4/1 忌日 2021/2023/2025/2026 年 3.66/3.09/1.26/1.14 倍，黄家驹 6/30 为 1.40/1.96/1.03/0.86 倍，邓丽君 5/8 为 0.21/0/0 倍，坂本龙一 3/29 为 0.38 倍；其圣诞快照因 1000 条上限仅覆盖当日、对照窗不足而不计倍数。纵向看回峰强度随年份衰减，与百科/实时弹幕池的横截面对照互为补充。
- **抖音人群画像（代际差异）**：`data/clean/douyin_oceanengine_profile_A.csv` 为 A 组 10 人在平台默认近 30 天窗口（2026-11-21~2026-12-21）的指数、年龄占比/TGI、Top 关联词；黄鸿升未收录留空（该行已在 CSV `notes` 中标注「组长写报告请删除本行」，有效样本为 9 人）。18–23 岁 TGI 最高为方大同 432.4、坂本龙一 347.0、高仓健 213.4，41–50 岁偏好集中在梅艳芳（163.4）与周海媚（162.7），显示数字平台怀旧受众存在明显代际分化。

**回落不等于公众遗忘**：回落只描述七日移动中位数相对生前基线降到阈值以下；科比回落日之后仍出现第 264–270 天 2.10 倍的末周值，金庸等人物周年仍可回峰。

## Spark MLlib 环境与聚类口径

任务书要求的 **Spark MLlib K-means** 已在真实 Spark 上运行（非等价复算）：`cluster_analysis.py` 用 `pyspark.ml.clustering.KMeans`（`k-means||` 初始化、`seed=42`、`maxIter=300`），轮廓系数用 `pyspark.ml.evaluation.ClusteringEvaluator`(squaredEuclidean)，重采样稳定性为 15 轮 bootstrap ARI（ARI 指标函数用 sklearn，仅作评估、不涉及聚类算法；Spark 每轮需启动 job，故取 15 轮）。输入为 `build_features()` 输出的 36×38 周轨迹矩阵。

环境依赖与修复（本机实测）：Python 3.13 标准库已移除 `distutils`，需安装 `setuptools<81`（提供 `_distutils` 兼容层）后 `pyspark.ml` 才能导入；JDK 用 1.8（`C:\Program Files\Java\jdk1.8.0_202`），`JAVA_HOME` 若指向不存在的 JDK 会在 `cluster_analysis._ensure_java_home()` 中自动纠正。版本与种子见 `run_metadata.json`（含 `pyspark` 与 `java_home` 字段）。若换机复跑，只需保证 Java 8 + `setuptools<81` + `pyspark>=3.5,<4`，其余命令不变。

## 排除清单与边界

- 109 名日期已核且有日表者中，73 人未入选：61 人生前基线窗口缺日且随访未满；2 人随访未满且基线为 0；5 人生前基线缺日；5 人随访未满。逐人明细见 `S10.csv`，未删除任何人物。
- 中文维基百科日表只代表该站查阅，无推荐算法干扰，不代表中国内地全部网民；逝世早于 2015-07-01 者前史不足，逝世晚于 2026-03-23 者随访未满。
- 微博归档止于 2026-12-19，知乎归档止于 2025-05-12；无归档日按未观测处理。周年分析允许纳入无生前基线对象。
- 榜单标题按“人物 × 日期”计数，同一标题跨日上榜按日计，不能解释为独立发帖人数；安慰剂日期为固定偏移，可能恰逢生日、重映或突发新闻，事件表仅覆盖部分人物，相关反例需结合微博标题逐年复核。

## 交接给 C 与 D

- **给 C**：`first_week_handoff_C.csv` 按 C 的三窗口口径（−56..−8、0..6、31..90）输出 41 人逐行特征，其中 36 人同时满足 A 的完整窗口；零基线者首周倍数留空、保留绝对量特征。`holdout_rerun_C.csv` / `holdout_summary_C.csv` 为固定 seed=42、25% 留出上的独立复跑：岭回归 MAE 178.97、随机森林 MAE 177.74、训练折中位数基线 MAE 575.79（C 若冻结了不同留出名单，应以其名单重算并回写本表）。
- **给 D**：直接读取 `results.csv` 取数写正文；每张图注明单位、分母与时间窗，`limitations` 列给出必须保留的反例与限制。
