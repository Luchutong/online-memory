# A · B 站扩容清洗（A 组）+ 关注轨迹、回落时间与周年效应建模

负责论点一、二，交付 **A 组 10 人 B 站视频与弹幕 XML 清洗数据** + **2 种方法、2 张统计图、5 张结果图**。工作目录为 `data/clean/`（A 组文件）与 `analysis/A/`。由 D 写正文。

## 一、新增：B 站视频扩容与弹幕 XML 采集清洗（A 组 10 人）

负责人物（原 A 组 7 人 + 周年/数字墓碑音乐人物 3 人）：
`leslie_cheung`（张国荣）、`wong_ka_kui`（黄家驹）、`anita_mui`（梅艳芳）、`teresa_teng`（邓丽君）、`kathy_chow`（周海媚）、`ryuichi_sakamoto`（坂本龙一）、`ken_takakura`（高仓健）、`yao_beina`（姚贝娜）、`alien_huang`（黄鸿升）、`khalil_fong`（方大同）。

- [ ] 运行扩容采集与清洗脚本（本地 `data/raw/` 保持忽略，不入库）：
  ```bash
  python3 scripts/check.py --merge
  python3 scripts/expand_bilibili_videos.py --group A --target 200 --max-bfs-seeds 35
  python3 scripts/harvest_bilibili_danmaku.py --group A --per-person-top 15 --workers 1 --delay 1.0
  ```
- [ ] 人工抽检 `data/clean/bilibili_videos_A.csv` 每位人物 5–10 条标题，确认无同名误命中（若发现噪声，先补充 `scripts/expand_bilibili_videos.py` 的消歧规则并重跑）。目标产出约 **1,800–2,200 条**视频及 **15 万–30 万+ 条**带发送日期的弹幕。
- [ ] 提交 `data/clean/bilibili_videos_A.csv`、`data/clean/bilibili_expansion_log_A.csv`、`data/clean/bilibili_danmaku_A.csv.gz`、`data/clean/bilibili_danmaku_coverage_A.csv`、`data/clean/bilibili_danmaku_summary_A.csv` 与 `data/pilot/bilibili_danmaku_xml_sample/A_*.xml`，通过 `python3 -m unittest discover -s tests`。

## 二、既有与升级建模任务（`analysis/A/`）

- [ ] **百科日表回落与 AFT 回归**：以逝世日为第 0 天，以第 −56 至 −8 天日浏览中位数为基线（基线 > 0 且第 0–270 天完整），复算科比、张雪峰绝对/相对量与回落日；跑 AFT 回归并做 3 倍、5 倍与消息日 ±1 天敏感性检验。
- [ ] **Spark MLlib K-means 轨迹聚类**：按基线归一的同窗周轨迹聚类，记录 K、随机种子、轮廓系数、重采样稳定性及离群反例。
- [ ] **百科周年检验 + 新增弹幕时间戳周年/长尾对照**：
  - 保留张国荣、黄家驹、梅艳芳、邓丽君、金庸 2022–2025 年百科周年 ±1 天 vs 平移 ±28 天及安慰剂日期检验。
  - **新增**：利用合并后的 `data/clean/bilibili_danmaku_{A,B,C}.csv.gz` 中的 `send_date`，对上述周年人物（及坂本龙一圣诞节、方大同忌日）统计**旧视频在发布多年后仍持续收到的年度/忌日弹幕回峰**，与百科浏览量周年倍数并列对照（注意注明实时弹幕池截断口径）。
- [ ] 给 C 核对首周特征、复跑 C 的留出评估，并在 `analysis/A/results.csv` 更新样本量、复跑命令与下表 7 组图表及底表。

| 图号 | 交付内容 |
|---|---|
| S09 | 榜单归档有效日期日历（可附弹幕时间戳年度覆盖说明） |
| S10 | 人物日表可用前史和随访长度 |
| R01 | 科比与张雪峰的绝对量和相对量曲线 |
| R02 | 回落阈值敏感性与删失标记 |
| R03 | 逐周轨迹聚类与簇内差异 |
| R04 | 周年与平移对照的逐年倍数（含百科与 B 站弹幕对照） |
| R05 | 周年和安慰剂日期的差异 |
