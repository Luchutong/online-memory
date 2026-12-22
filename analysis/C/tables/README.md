# 底表索引

S01 按审核状态列出采集行数。S04 按相对日期分段，S05 按字段列出缺测分子和分母，二者的 all 与 common8 是重叠口径，不能相加。S07 的空值表示人物日期待核，平台列为严格逝后发布数。R06 是张雪峰月表，R09 是 MAE、绝对误差中位数和最大误差。

eligibility 列出全部 109 人及缺日原因。predictions 含训练集留一和留出结果，holdout 为同表留出子集。sensitivity 的差值为 C 减 A，MAE_without 为不重新拟合、去掉该人物后的误差。decay_check 中 event 为 0 表示右删失，空值表示日期平移后资料不足。anniversary_check 中 headline_days 是标题日记录数，同日可能有多个标题。

common8 的 all 为三个平台合计，clip_repost 是作品类型，可能与 reuse 等用途重合。cases 是四条示例，不作穷举。

## 进阶一轮（Round-2）新增表

- `S01.csv` 扩到 13 行：`bilibili_videos`（5,752 行，去重后 5,750、排除 2）、`bilibili_danmaku_xml`（759,670 条）、`youth_hot_archive`（扫描 686,617 条标题后命中 1,488 条）。`S04.csv` 追加 `scope=expanded` 的 5,750 条视频发布日分段；`S07_video.csv` 为 30 人扩容视频与弹幕体量（videos、post_n、views、danmaku）；`S05_xml.csv` 为 450 个弹幕 XML 的成功率与“实取/平台报告”（13.79%，只代表每人弹幕最高的 15 条视频）。
- `R06_video.csv` 是张雪峰 2025/2026 年 5–7 月扩容视频月表；`R06_longtail.csv` 是张雪峰、陈皓、金庸、袁隆平四人的发布年 × 弹幕发送年（仅 C 组 15 条/人的弹幕样本，不能当全量）。
- `R09_video.csv` 含 `spec` 列：`post_only`（仅发布时特征）与 `with_video_age`（加发布到采集日天数），每类下有 ridge / random_forest / train_median；`MAE` 单位为次（播放量），`MAE_log`、`MedAE_log` 为 log1p 尺度。`R09_video_folds.csv` 逐折，`R09_video_predictions.csv` 逐条，`R09_video_importance.csv` 随机森林重要度与岭回归标准化系数，`R09_video_terms.csv` 岭回归 TF-IDF 词项系数，`R09_video_residuals.csv` 误差最大的 12 条反例；`video_dedupe.csv` 记录 2 条跨组重复 bvid 的归属。
- `QC_probes_C.csv` 五类同名探针命中数（均 0），`QC_sample_C.csv` 每人 8 条共 80 条抽检。`douyin_age_C.csv` 是 9 人 × 5 年龄段占比与 TGI，`douyin_index_C.csv` 是综合/搜索指数均值与关联词前 5（窗口 2026-11-21 至 12-21，与年龄画像窗口不同）；两表均为人工读屏录入，非平台导出。
- 复核表 `blind_C_filled.csv`、`blind_pairs.csv`、`blind_pending.csv`、`blind_metrics.csv`、`blind_evidence.csv`、`blind_for_C.csv` 保持上一轮原样，B 尚未裁决。
