# 报告阶段分工

**D 独立完成整篇报告。A、B、C 负责建模、复核和制图，交付可复算的结果，不分写章节。** 研究问题和图号沿用[科技报告提纲](../report_outline.md)。原[采集任务](../tasks/)保留供查阅。

| 成员 | 任务书 | 负责方法 | 统计图 | 结果图 | 对应论点 |
|---|---|---|---|---|---|
| A · 1400524382 [#6](https://github.com/Luchutong/online-memory/issues/6) | [时间轨迹与周年检验](A.md) | Spark MLlib K-means、AFT 回归 | S09、S10 | R01–R05 | 一、二 |
| B · zlham [#7](https://github.com/Luchutong/online-memory/issues/7) | [内容分类与数字纪念复标](B.md) | TF-IDF + 逻辑回归 | S02、S03、S06、S08 | R07、R08、R10 | 四、五 |
| C · alanogino [#8](https://github.com/Luchutong/online-memory/issues/8) | [热度预测、跨来源比较与质检](C.md) | 岭回归、随机森林回归 | S01、S04、S05、S07 | R06、R09 | 一、三，协助四 |
| D · Luchutong [#9](https://github.com/Luchutong/online-memory/issues/9) | [独立撰写、技术路线与定稿](D.md) | 统一解释五种方法及其局限 | 负责图注和引用 | 另绘 1 张技术路线图 | 一至五 |

## 同时开工

数据起点为 [12f4d4a](https://github.com/Luchutong/online-memory/tree/12f4d4a)。每个人在仓库根目录运行下列命令，生成相同的本地输入。后续修改样本需记录版本和受影响的图号。

```bash
python3 scripts/check.py --merge
python3 scripts/outline_stats.py
python3 -m unittest discover -s tests
```

- **第一轮**　A、C 各自从日表筛选人物，B 建立复标样本并交给 C 一份隐藏原标签的副本。D 从提纲、来源与政策索引开始写摘要草案和第 1–3 章，先确定版式和图号。
- **第二轮**　A、B、C 各交一张样图及底表。B、C 独立完成同一批盲审后再交换结果。A 和 C 核对共同人物的日期与首周特征。D 确认图表风格，继续写案例与行业背景。
- **第三轮**　A、B、C 冻结结果，在各自目录交付代码、数据、图和交接表。D 逐条核对数字与反例，完成第 4–7 章并回写摘要、方法及结论。A 复跑 C，C 复跑 A，B 核对正文中的分类口径，反馈给 D 统一修订。

## 数据和交接约定

1. 读取 `scratch/accepted.csv` 中的 `metric=views`，不叠加分端和试采数据。用 [people.csv](../../data/meta/people.csv) 校准日期。109 个有已通过日记录的词条可供筛选，其中 26 个属于[核心名单](../../data/meta/focus_roster.csv)。跨来源比较取实际交集。
2. `scratch/social_accepted.csv` 有 1,932 行。589 条话题入口单列，1,343 条为作品或帖子。严格晚于已核逝世日期的有 1,057 条。跨平台比较只覆盖三平台均有作品的 8 人。盲审意见另存，不覆盖原采集表。
3. A、B、C 分别使用 `analysis/A/`、`analysis/B/`、`analysis/C/`。每人交付可复跑脚本、依赖版本和随机种子、模型指标及排除清单。图文件用 `figures/S09.png` 等固定编号，配同号 `tables/S09.csv`。表中注明计量单位、分母与时间窗。不要提交登录信息、可识别个人的评论或未授权媒体。
4. 每人填写自己目录的 `results.csv`，每张图一行。填入样本量、关键数字、适用范围、反例或限制、复跑命令即可。D 从此表取数并撰写正文。未完成的结果留空，样本量不足或模型不稳定时记录实际原因及可复现的诊断结果。
5. 正文只由 D 在 `report/` 维护。验收时逐项核对 5 个论点、5 种方法、S01–S10、R01–R10、1 张技术路线图，约 1 万字且排版后至少 10 页。数据格式证据仍需核实，不能把链接或格式转换当作新采集原件。
