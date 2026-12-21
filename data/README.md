# 数据入口与来源

建模只读 clean 或合并脚本产生的已通过表。pilot 保留原始试采与计算结果，和正式表重叠。meta 记载主键、时间口径、来源版本和候选覆盖率。未入库的原始网页及全量第三方归档位于本地忽略目录 raw。

- [Wikimedia Analytics](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html) 的中文维基百科逐日用户浏览量，agent=user，所有接入端与三个分端分别保存。每条记录可回查源 API。浏览量没有用户身份、回访与情绪标签。存在改名、重定向和建条时间差异。
- 参照名单来自中文维基百科贡献者的 [2023 年 1 月](https://zh.wikipedia.org/wiki/2023年1月逝世人物列表)至 [12 月](https://zh.wikipedia.org/wiki/2023年12月逝世人物列表)的逝世人物列表。每月按固定哈希排序选 8 个候选，原名单 96 个，4 个无记录、1 个非人物已排除。抽取、规范化及筛选过程见 scripts/cohort.py 及 pilot/cohort.csv。名单来源遵循 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)，页面历史可查贡献者。补充的 25 人是研究者目的抽样。两组均不代表总体。
- 身份校验使用 [Wikidata](https://www.wikidata.org/) 的 QID 与 P570 日期声明，结构化数据使用 CC0。存在多值、无值或日期不一致时保留原值并标记 review，需人工查证。
- 微博与知乎取自迷渡维护的 [微博归档](https://github.com/justjavac/weibo-trending-hot-search) 与 [知乎归档](https://github.com/justjavac/zhihu-trending-hot-questions)，原许可见 meta 下两个 LICENSE 文件。每条链接固定到采集版本和行号。保留公开标题用于研究和查证，不收集账号、评论或联系方式。标题是候选线索，可能包含争议、误传、同名及亲属话题，不能当成已核实事实。
- coverage.csv 一行是一份本地解析的档案。reported 是上游声明行数，parsed 是解析行数，candidates 是按人物及标题去重后的候选行数。没有文件或当天 parsed 为 0 属于未观测，不能按无人讨论处理。知乎自 2025-05-12 之后没有本次归档数据。微博没有 2020 年 1 月科比离世时的热搜记录。
- 数据截至 2026-12-19，采集于 2026-12-21。发布不改变各来源许可，第三方标题和图片的权利归原权利人。请勿把公开数据用于联系或识别普通用户。
