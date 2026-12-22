# 报告与大数据扩容阶段分工

**D 独立完成整篇报告；A、B、C 并行完成 B 站视频与弹幕 XML 大数据扩容清洗，并继续承担全部建模、复核与制图。** 研究问题和图号沿用[科技报告提纲](../report_outline.md)。原[前期采集任务](../tasks/)保留供查阅。

## 为什么新增 B 站视频 + 弹幕 XML 扩容？

- 存量中文维基日表有 **162,744 条**，而原三平台精标社媒表（`scratch/social_accepted.csv`）仅 **1,932 条**（具体作品 **1,343 条**），社交媒体侧体量与百科不在同一量级。
- 课程要求公开采集 **≥ 50,000 条**数据且覆盖 **5 种不同原始格式**（原仓库仅有 `JSON / Markdown / CSV` 3 种）。
- 新增 **B 站公开视频扩容 + 公开弹幕池（XML）** 后，三组并行即可将社媒侧数据扩至 **5,000+ 条视频** 与 **50 万～90 万+ 条带时间戳的中文弹幕**，同时真实补齐第 4 种源生原始格式 **`XML`**（`JSON / Markdown / CSV / XML`，本地增量断点 `JSONL` 仅作断点检查点，不计作独立源生格式；第 5 种源生格式由平台公开政策网页 **HTML** 或公开年报 **PDF** 补足）。

## 总分工表

| 成员 | 任务书与 Issue | B 站扩容与弹幕 XML 负责人物（各 10 人无交集） | 建模方法 | 图表 | 对应论点 |
|---|---|---|---|---|---|
| A · 1400524382 | [任务 A](A.md) · [#6](https://github.com/Luchutong/online-memory/issues/6) | 张国荣、黄家驹、梅艳芳、邓丽君、周海媚、坂本龙一、高仓健、姚贝娜、黄鸿升、方大同 | Spark MLlib K-means、AFT 回归 + 弹幕时间序列周年检验 | S09、S10、R01–R05 | 一、二 |
| B · zlham | [任务 B](B.md) · [#7](https://github.com/Luchutong/online-memory/issues/7) | 科比、比利·海灵顿、赵忠祥、迈克尔·杰克逊、鸟山明、吴孟达、李小龙、李玟、乔任梁、墨茶Official | TF-IDF + 逻辑回归 + 大规模弹幕符号/玩梗演化分析 | S02、S03、S06、S08、R07、R08、R10 | 四、五 |
| C · alanogino | [任务 C](C.md) · [#8](https://github.com/Luchutong/online-memory/issues/8) | 张雪峰、左耳朵耗子、袁隆平、邓稼先、霍金、金庸、琼瑶、李咏、徐熙媛、高以翔 | 岭回归、随机森林回归 + 视频长尾热度预测与覆盖质检 | S01、S04、S05、S07、R06、R09 | 一、三，协助四 |
| D · Luchutong | [任务 D](D.md) · [#9](https://github.com/Luchutong/online-memory/issues/9) | 汇总三组扩容表、全库验收与唯一执笔人 | 统一解释五种方法及大数据扩容口径 | 负责图注、引用与 1 张技术路线图 | 一至五 |

## A / B / C 统一扩容采集与清洗命令（零冲突并行）

仓库已预置经实测验证的零登录公开采集与清洗脚本（**每人须在各自独立克隆目录与独立分支中执行，勿在同一工作目录并发运行 `check.py --merge`**），**严禁将 `data/raw/` 下全量原始文件推送到 Git**，只提交脱敏清洗表与脱敏 XML 样本：

```bash
# 1. 先生成存量合并种子表（供扩展脚本读取已有有效 BV 种子）
python3 scripts/check.py --merge

# 2. 按本人组别（将 <G> 替换为 A、B 或 C）扩容 10 位人物的 B 站公开视频
python3 scripts/expand_bilibili_videos.py --group <G> --target 200 --max-bfs-seeds 35

# 3. 单线程礼貌拉取分层头部弹幕 XML 并自动脱敏解析（默认每人前 15 条高弹幕视频）
python3 scripts/harvest_bilibili_danmaku.py --group <G> --per-person-top 15 --workers 1 --delay 1.0

# 4. 提交前必跑离线校验与单元测试（会自动校验本人组别的新增数据、隐私脱敏与口径一致性）
python3 scripts/check.py --merge
python3 -m unittest discover -s tests
```

## 合规、隐私与交付规范

1. **只用零登录公开接口与礼貌限速**：脚本仅调用 B 站公开只读接口（`x/web-interface/view`、`x/web-interface/archive/related`、`x/web-interface/wbi/search/type` 与 `comment.bilibili.com/{cid}.xml`）。**严禁使用登录 Cookie、绕过风控/验证码或并发高频刷接口**；两个脚本均内置熔断器（连续 3 次收到 `HTTP 412/429` 限流响应时自动保存检查点并停止），请等待冷却后直接重跑以断点续传。
2. **严格脱敏**：清洗表禁止包含 UP 主 UID/MID、普通用户联系方式及弹幕发送者 CRC32 哈希（`user_crc32` 已在解析与样本 XML 中剔除/替换为 `REDACTED`）。
3. **零冲突提交路径**（每组仅修改自己名下文件）：
   - `data/clean/bilibili_videos_<G>.csv`（约 1,700–2,200 条严格消歧视频）
   - `data/clean/bilibili_expansion_log_<G>.csv`（逐人扩容筛查日志）
   - `data/clean/bilibili_danmaku_<G>.csv.gz`（压缩脱敏弹幕表，单文件控制在 20 MB 内，避免超过 GitHub 单文件限制）
   - `data/clean/bilibili_danmaku_coverage_<G>.csv` 与 `data/clean/bilibili_danmaku_summary_<G>.csv`
   - `data/pilot/bilibili_danmaku_xml_sample/<G>_*.xml`（每组自动生成 4 份脱敏 XML 原件样本，供核验 XML 原始格式）
   - `analysis/<G>/` 下更新后的建模代码、图表（`figures/`）、底表（`tables/`）与 `results.csv`
4. **原有数据基线不可破坏**：继续保留 `scratch/accepted.csv`（百科与榜单）和 `scratch/social_accepted.csv`（1,932 条三平台人工精标表），新增 B 站大数据层作为独立扩容表接入建模，并在结果说明中如实区分“人工精标小样本”与“B 站公开视频/弹幕大样本”以及 `comment.bilibili.com/{cid}.xml` 实时弹幕池上限（非全量历史弹幕）。
