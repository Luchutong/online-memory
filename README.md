# 人走了，梗还在吗？——中文互联网数字记忆与“赛博永生”实证研究

中文互联网如何记住逝去的公众人物？项目以 B 站、微博、抖音的 30 位人物样本为主，结合历史榜单、百科逐日浏览量，以及正在推进的 **B 站公开视频与弹幕 XML 大数据扩容**，现进入**大数据扩容清洗与建模升级阶段**。

## 当前任务 · B 站大数据扩容清洗与建模升级

**D 独立撰写完整报告；A、B、C 并行完成 B 站视频扩容 + 弹幕 XML 采集清洗（各 10 人无交集），并继续交付建模、图表与可复核结果。** 详见[总分工与交接约定](docs/report_tasks/README.md)。

| 成员 | 扩容与建模任务书 | GitHub Issue | 建模交付入口 |
|---|---|---|---|
| A | [A 组 10 人 B 站扩容 + 时间序列/聚类/周年检验](docs/report_tasks/A.md) | [#6](https://github.com/Luchutong/online-memory/issues/6) | [7 张图的结果表](analysis/A/results.csv) |
| B | [B 组 10 人 B 站扩容 + 内容分类/身份复标/数字纪念](docs/report_tasks/B.md) | [#7](https://github.com/Luchutong/online-memory/issues/7) | [7 张图的结果表](analysis/B/results.csv) |
| C | [C 组 10 人 B 站扩容 + 热度预测/跨来源对照/质检](docs/report_tasks/C.md) | [#8](https://github.com/Luchutong/online-memory/issues/8) | [6 张图的结果表](analysis/C/results.csv) |
| D | [数据验收、唯一执笔、技术路线与定稿](docs/report_tasks/D.md) | [#9](https://github.com/Luchutong/online-memory/issues/9) | [报告提纲](docs/report_outline.md) |

### A / B / C 一键执行扩容采集、清洗与校验

```bash
# 将 <G> 替换为 A、B 或 C；原始文件留在本地忽略目录 data/raw/，只提交脱敏 clean 表与样本 XML
python3 scripts/check.py --merge
python3 scripts/expand_bilibili_videos.py --group <G> --target 200 --max-bfs-seeds 35
python3 scripts/harvest_bilibili_danmaku.py --group <G> --per-person-top 15 --workers 1 --delay 1.0
python3 -m unittest discover -s tests
```

## 核心入口

- [进阶一轮：B 站历史弹幕 / 抖音热榜与人群画像拓展分工](docs/expansion_tasks/README.md) · [B 站历史弹幕脚本](scripts/harvest_bilibili_history_danmaku.py) · [抖音/B站/快手热榜解析脚本](scripts/parse_youth_hot_archives.py)
- [报告与扩容阶段总分工](docs/report_tasks/README.md) · [科技报告提纲与摘要初稿](docs/report_outline.md) · [五个论点的描述统计复算](scripts/outline_stats.py)
- [B 站视频扩容脚本](scripts/expand_bilibili_videos.py) · [B 站弹幕 XML 采集脱敏脚本](scripts/harvest_bilibili_danmaku.py) · [离线校验测试](tests/test_bilibili_expanded.py)
- [三平台多元采集方案与口径指南](docs/collection_guide.md) · [30 人八维核心研究名单](data/meta/focus_roster.csv)
- [统一数据格式（三表规范与示例）](docs/schema.md) · [前期采集任务书](docs/tasks) · [提交目录](submissions)
- [存量百科基线人物与日期校验（116 人）](data/meta/people.csv) · [清洗数据目录](data/clean) · [来源与限制说明](data/README.md)

## 数据结构与定位（源生原始格式：`JSON / Markdown / CSV / XML` + 政策 `HTML/PDF`）

| 数据层 | 位置 | 当前规模 / 扩容目标 | 原始格式与定位 |
|---|---|---|---|
| **B 站视频与弹幕大数据层（本轮扩容）** | `data/clean/bilibili_videos_{A,B,C}.csv` + `bilibili_danmaku_{A,B,C}.csv.gz` | 目标 **5,000+ 条视频** + **50 万～90 万+ 条弹幕**（A/B/C 各 10 人并行） | **XML / JSON / CSV**；零登录公开视频与弹幕池，严格消歧且剔除用户 `user_crc32` 哈希，弥补社媒样本量级差距并补齐 `XML` 源生格式（本地断点 `JSONL` 仅作缓存） |
| **三平台精标层（已完成）** | `submissions/{A..D}/social_items.csv` | 已合并 **1,932 条**（具体作品 1,343、话题 589） | **CSV**；B 站、微博、抖音精标样本，含记忆维度、身份保留度与情感人工标注 |
| **抽样日志层** | `submissions/{A..D}/sampling_log.csv` + `bilibili_expansion_log_{A,B,C}.csv` | 随每轮检索与扩容同步记录 | **CSV**；记录检索词、排序方式、BFS 筛查与入选数，保证透明可复现 |
| **榜单复核与事件层** | `data/clean/trends.csv` + `submissions/{A..D}/records.csv` | 存量 2,043 条候选（微博 1,424、知乎 619，已确认 1,864）+ 补录事件 | **Markdown / CSV**；历史热搜归档人工复核与权威时间线事件 |
| **百科参照基线层** | `data/clean/wiki_2015..2026.csv` + `channels.csv` | 162,744 条已确认日记录 + 22,368 条分端记录 | **JSON / CSV**；中文维基百科仅作跨年份参照基线，渠道与总量不相加 |

> [data/pilot](data/pilot) 仅用于保存早期试采结果与脱敏 XML 原件样本（`bilibili_danmaku_xml_sample/`），分析时不重复累加。

## 八大多元研究维度（30 位核心人物）

本轮数据覆盖八个互补维度（详见 [focus_roster.csv](data/meta/focus_roster.csv)）：

1. **抽象玩梗与亚文化符号化**（科比、比利·海灵顿、赵忠祥、迈克尔·杰克逊、李小龙）
2. **实用知识与旧作切片复用**（张雪峰、左耳朵耗子/陈皓、霍金、金庸、琼瑶）
3. **周期仪式与跨代怀旧**（张国荣、黄家驹、梅艳芳、邓丽君）
4. **作品/角色寄生与圈层传承**（鸟山明、吴孟达、周海媚、坂本龙一、方大同）
5. **AI 复活与数字永生伦理**（李玟、乔任梁、高以翔、邓丽君虚拟人、赵忠祥 AI 配音）
6. **数字墓碑与停更账号树洞**（墨茶Official、姚贝娜、乔任梁、黄鸿升、平台纪念账号机制）
7. **公共功勋与代际记忆断层**（袁隆平、邓稼先、高仓健、李咏）
8. **突发离世与逝后争议回峰**（徐熙媛/大S、李玟、黄家驹墓碑事件、高以翔）

## 离线校验

每次提交前，在仓库根目录运行离线校验与单元测试（仅需 Python 3.10+ 标准库）：

```bash
python3 scripts/check.py --merge
python3 -m unittest discover -s tests
```

通过后会在本地 `scratch/` 生成两个已确认分析表：`scratch/social_accepted.csv` 与 `scratch/accepted.csv`。严禁上传任何登录凭证、Cookie、原始 `data/raw/` 归档、私信、联系方式与普通用户身份信息。
