# 人走了，梗还在吗？

中文互联网如何记住逝去的公众人物？以科比、张雪峰为主案例，区分公众查阅、榜单曝光、纪念与内容再创作。现阶段先做数据采集和清洗。

## 从哪里开始

- [按年份的日表与分端表](data/clean) · [人物主键与日期校验](data/meta/people.csv) · [来源与限制](data/README.md)
- [统一表头与填写示例](docs/schema.md) · [四人任务](docs/tasks) · [提交目录](submissions)
- [试采旧表与两例原始响应](data/pilot)仅用于复现，已包含在正式数据的覆盖范围内，不再相加。

| 表 | 行数 | 口径 |
|---|---:|---|
| wiki_2015 至 wiki_2026 | 167,546 | 116 个词条的总浏览量日记录，162,744 条通过日期校验，另 4,802 条待核对 |
| channels | 22,368 | 仅两个案例，桌面、移动网页、移动应用拆分，不与总量相加 |
| trends | 2,043 | 微博 1,424、知乎 619 条候选，需人工排除同名、无关话题和重复搬运 |

25 个扩采词条从 2015-07-01 起查询至 2026-12-19；91 个参照词条按逝世前 60 天至后 746 天查询。只保留真实返回日期，缺测不填零。**日浏览量不是人数，标题命中不是悼念。** 分析总热度只选 kind=daily、metric=views、status=accepted。中文维基访问者不能代表内地全部网民。

## 小组工作流

每位同学从自己目录的 queue.csv 复制要审核的行到 records.csv，标注或补采后提交。分支名建议 collect/A 至 collect/D。不要改生成表或其他人的文件。没有写权限时可从个人 fork 提交合并请求。

使用 Python 3.10 或更高版本，在仓库根目录运行下列命令。离线校验和合并只用标准库。

```bash
python3 scripts/check.py --merge
python3 -m unittest discover -s tests
```

合并结果在 scratch/accepted.csv，只保留通过的行。提交前清除任何凭证、私信、联系方式和普通用户身份信息。

| 成员 | 本轮任务 | 只读候选 | 提交文件 |
|---|---|---:|---|
| A | [人物与日期核实、参照组知乎](docs/tasks/A.md) | [466](submissions/A/queue.csv) | [A](submissions/A/records.csv) |
| B | [科比与二创](docs/tasks/B.md) | [204](submissions/B/queue.csv) | [B](submissions/B/records.csv) |
| C | [张雪峰与旧作复用](docs/tasks/C.md) | [386](submissions/C/queue.csv) | [C](submissions/C/records.csv) |
| D | [微博参照组与合并检查](docs/tasks/D.md) | [987](submissions/D/queue.csv) | [D](submissions/D/records.csv) |

## 可选复采

安装 `python3 -m pip install -r requirements.txt`。仓库已包含清洗结果和初始名单，复采会访问上游，建议在独立分支保存更新。遇到限流按源站要求暂停。请勿绕过访问限制。

```bash
bash scripts/download_trends.sh
python3 scripts/pages.py --channels
python3 scripts/channels.py
python3 scripts/build.py
python3 scripts/queues.py
python3 scripts/check.py --merge
```

榜单下载固定到两个开源仓库的提交号。identity.py 可重新核对 Wikidata，cohort.py scratch/trial 可重采 2023 参照样本，measure.py 离线复算两位主角的试采指标。在线名单会变化，更新前要对比人物 ID 和每条源链接，避免污染已发出的队列。
