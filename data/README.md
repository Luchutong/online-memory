# 数据入口与来源

建模只读 `clean` 或合并脚本产生的已通过表。`pilot` 保留原始试采、计算结果及脱敏 XML 原件样本，和正式表重叠处不重复累加。`meta` 记载主键、时间口径、来源版本和候选覆盖率。未入库的原始网页、全量第三方归档、原始 JSONL 与原始弹幕 XML 均位于本地忽略目录 `data/raw/`（严禁推送原始大数据到 Git）。

- [Wikimedia Analytics](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html) 的中文维基百科逐日用户浏览量（原始格式：**JSON**），`agent=user`，所有接入端与三个分端分别保存。每条记录可回查源 API。浏览量没有用户身份、回访与情绪标签，存在改名、重定向和建条时间差异。
- 参照名单来自中文维基百科贡献者的 [2023 年 1 月](https://zh.wikipedia.org/wiki/2023年1月逝世人物列表)至 [12 月](https://zh.wikipedia.org/wiki/2023年12月逝世人物列表)的逝世人物列表。每月按固定哈希排序选 8 个候选，原名单 96 个，4 个无记录、1 个非人物已排除。抽取、规范化及筛选过程见 `scripts/cohort.py` 及 `pilot/cohort.csv`。名单来源遵循 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)，页面历史可查贡献者。补充的 25 人是研究者目的抽样，两组均不代表总体。
- 身份校验使用 [Wikidata](https://www.wikidata.org/) 的 QID 与 P570 日期声明，结构化数据使用 CC0。存在多值、无值或日期不一致时保留原值并标记 `review`，需人工查证。
- 微博与知乎取自迷渡维护的 [微博归档](https://github.com/justjavac/weibo-trending-hot-search) 与 [知乎归档](https://github.com/justjavac/zhihu-trending-hot-questions)（原始格式：**Markdown**），原许可见 `meta` 下两个 LICENSE 文件。每条链接固定到采集版本和行号。保留公开标题用于研究和查证，不收集账号、评论或联系方式。知乎自 2025-05-12 之后没有本次归档数据；微博没有 2020 年 1 月科比离世时的热搜记录。
- 三平台人工精标与抽样日志表（原始格式：**CSV**）位于 `submissions/{A,B,C,D}/social_items.csv` 与 `sampling_log.csv`，合并产物位于本地 `scratch/social_accepted.csv`。
- **B 站公开视频扩容与公开弹幕 XML 大数据层**（由 A、B、C 三组按各 10 人无交集并行采集与清洗，详见 [报告与扩容分工](../docs/report_tasks/README.md)）：
  - 视频扩容脚本 `scripts/expand_bilibili_videos.py` 调用零登录公开只读接口（`x/web-interface/view`、`x/web-interface/archive/related`、`x/web-interface/wbi/search/type`），原始增量断点检查点存为本地 `JSONL`（`data/raw/bilibili_videos/`，仅作断点缓存，不单列为独立源生格式），清洗去重表存为 `data/clean/bilibili_videos_{A,B,C}.csv`（不含 UP 主 UID/MID）。
  - 弹幕采集脚本 `scripts/harvest_bilibili_danmaku.py` 调用零登录公开静态弹幕接口 `https://comment.bilibili.com/{cid}.xml`（原始格式：**XML**），本地原始文件存于忽略目录 `data/raw/bilibili_danmaku_xml/`，解析脱敏后的压缩表存为 `data/clean/bilibili_danmaku_{A,B,C}.csv.gz`（已彻底剔除发送者 `user_crc32` 哈希），并在 `data/pilot/bilibili_danmaku_xml_sample/` 保留脱敏（`REDACTED`）XML 原件样本供格式核验。注意该公开接口返回的是各视频的实时弹幕池上限，不等同于全量历史弹幕，覆盖与截断比例记录在 `bilibili_danmaku_coverage_{A,B,C}.csv`。
- `coverage.csv` 一行是一份本地解析的热搜档案。没有文件或当天 `parsed` 为 0 属于未观测，不能按无人讨论处理。请勿把公开数据用于联系或识别普通用户。
