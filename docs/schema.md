# 四人共用的统一数据格式

本仓库采用**三表协同**的统一 CSV 规范（均为 UTF-8、逗号分隔、保留表头、含英文逗号或换行时加双引号、未知数值留空、禁止 `= + - @` 开头以防表格公式注入）：

1. `submissions/{A,B,C,D}/social_items.csv`（**本轮主力，20 列**）：B站、微博、抖音三平台的作品、话题、鬼畜二创、旧作切片、AI复活与数字墓碑观测表。
2. `submissions/{A,B,C,D}/sampling_log.csv`（**配套日志，11 列**）：记录每次平台检索的关键词、排序方式、筛选条件与入选/排除数量，保证抽样过程透明可复现。
3. `submissions/{A,B,C,D}/records.csv`（**兼容存量，13 列**）：用于复核原有 `queue.csv` 中的微博/知乎历史榜单候选，以及登记权威事件时间线。

所有日期统一使用 `YYYY-MM-DD`。存量自动日表与 `records.csv` 的固定观察上限为 `2026-12-19`；本轮三平台增量采集表（`social_items.csv` 与 `sampling_log.csv`）允许持续采集至 `2027-12-31`（须满足 `publish_date <= captured_date`）。**严禁上传任何个人凭证、登录 Cookie、私信、普通用户 UID/联系方式或原始评论全文。**

---

## 表一：`social_items.csv`（B站 / 微博 / 抖音主采集表，20 列）

主键由 `platform`、`item_id`、`captured_date` 组成（同一作品/话题在同一采集日全局只允许出现一次；若需做多时间点追踪，可用不同 `captured_date` 记录）。

| 列名 | 是否必填 | 填写规则与允许取值 |
|---|---|---|
| `person_id` | 必填 | 取自 [focus_roster.csv](../data/meta/focus_roster.csv) 的 30 人核心名单，且须与该人物的 `primary_owner`（A/B/C/D）一致，防止跨人重复采集 |
| `platform` | 必填 | 仅限 `bilibili`、`weibo`、`douyin` |
| `item_type` | 必填 | `video`（常规视频/短视频）、`guichu`（鬼畜/恶搞/抽象二创/音MAD）、`clip_repost`（旧视频切片/历史录像/语录或演出搬运）、`post`（微博正文/长文图文）、`topic`（微博话题/超话/抖音话题聚合页）、`ai_digital`（AI复活/AI翻唱/AI配音/虚拟人/纪念账号专题） |
| `item_id` | 必填 | 平台规范化公开唯一编号（防重复计数）：`item_type=topic` 统一填 `topic_<小写字母数字下划线>`；B站视频/专栏/动态填 `BV号`（12位）、`cv<数字>` 或 `opus_<数字>`；微博博文**统一填 10–20 位纯数字 `mid`**（可从 `m.weibo.cn/detail/<mid>` 获取，勿混用 `bid`）；抖音视频填 10–25 位纯数字视频 ID。**不得填用户 UID** |
| `publish_date` | 必填 | `YYYY-MM-DD`（北京时间 `Asia/Shanghai`）。视频/博文记首发日；话题聚合页记该话题首次引爆日或观测基准日 |
| `captured_date` | 必填 | `YYYY-MM-DD`（北京时间）。实际查看/采集互动指标的日期，须 `>= publish_date` |
| `query_keyword` | 必填 | 本条记录命中的检索词、话题词或 BGM 名称，例如 `牢大`、`海阔天空`、`AI复活李玟` |
| `title` | 必填 | 公开视频标题、话题名或简短中性摘要（建议 ≤80 字），不复制评论区原文 |
| `views` | 选填 | 非负整数：B站播放量 / 微博话题阅读量 / 抖音话题播放量（页面不公开时留空，**未知不填 0**） |
| `likes` | 选填 | 非负整数：点赞数（未知留空） |
| `comments` | 选填 | 非负整数：评论数 / 微博话题讨论量（未知留空） |
| `shares` | 选填 | 非负整数：转发数 / 分享数 / B站转发或投币数（若 B站记投币请在 `notes` 标明；未知留空） |
| `danmaku_or_favs` | 选填 | 非负整数：B站填弹幕数；抖音填收藏数；微博超话可填发帖数或留空（未知留空） |
| `memory_dim` | 必填 | 记忆机制标签（8 选 1）：`tribute`（悼念/怀念）、`biography`（生平科普/作品盘点）、`reuse`（知识/语录/BGM/影视切片实用或高频复用）、`meme`（玩梗/鬼畜/抽象符号化）、`ritual`（忌日/冥诞/高考季等周期仪式回峰）、`ai_afterlife`（AI复活/虚拟人/数字墓碑/纪念账号）、`controversy`（逝后争议/亲属舆情/版权/商业消费）、`news`（突发讣告/权威报道/行业资讯） |
| `identity_retention` | 必填 | 人物身份保留度（用于量化“身份死亡”）：`high`（明确围绕本人真实生平、品格或原作品讨论）、`medium`（借用其语录/歌曲/角色谈论当下现实议题）、`low`（高度符号化/脱钩玩梗，如仅剩“牢大/曼巴/声音梗/BGM”，受众未必关心本人经历） |
| `sentiment` | 必填 | 态度/情感倾向：`reverent`（崇敬/悼念）、`nostalgic`（怀旧/温情）、`playful`（玩梗/戏谑）、`practical`（实用/工具）、`critical`（批评/伦理质疑/争议）、`neutral`（中性/客观资讯） |
| `source_url` | 必填 | 公开 HTTPS 永久链接，须删除追踪参数（如 `spm_id_from`、`vd_source`、`refer_flag`）与任何签名/登录参数 |
| `status` | 必填 | `accepted`（已确认纳入分析）、`review`（边界模糊待组内互审）、`excluded`（同名误命中/无关/重复搬运排除） |
| `collector` | 必填 | `A`、`B`、`C` 或 `D`，须与所在提交目录一致 |
| `notes` | 选填 | 补充说明：如排序口径（`最多播放`/`最新发布`）、是否旧作重剪、是否官方授权虚拟人、复核分歧备注等 |

### `social_items.csv` 填写示例

```csv
person_id,platform,item_type,item_id,publish_date,captured_date,query_keyword,title,views,likes,comments,shares,danmaku_or_favs,memory_dim,identity_retention,sentiment,source_url,status,collector,notes
kobe,bilibili,guichu,BV1EXAMPLE01,2024-04-12,2026-12-21,牢大,示例-曼巴二创混剪标题,1250000,82000,4300,9100,6800,meme,low,playful,https://www.bilibili.com/video/BV1EXAMPLE01,accepted,B,排序=最多播放;示例行提交前请替换
coco_lee,weibo,topic,topic_ai_fuhuo_liwen,2024-03-16,2026-12-21,AI复活李玟,示例-#AI复活李玟#伦理争议话题,85000000,,12000,,,ai_afterlife,high,critical,https://s.weibo.com/weibo?q=%23AI%E5%A4%8D%E6%B4%BB%E6%9D%8E%E7%8E%9F%23,accepted,D,话题页仅公开阅读与讨论量
```

---

## 表二：`sampling_log.csv`（平台检索与抽样日志，11 列）

每次在 B站、微博、抖音执行一轮关键词检索并录入样本后，**必须**在同目录 `sampling_log.csv` 追加对应日志（离线校验会检查每条 `social_items.csv` 的 `(collector, person_id, platform)` 均有抽样日志覆盖，或在同平台记录 `person_id=multi`）。

| 列名 | 是否必填 | 填写规则 |
|---|---|---|
| `log_id` | 必填 | 唯一日志编号，建议格式 `{成员}_{平台}_{序号}`，例如 `B_bilibili_001` |
| `person_id` | 必填 | 负责的人物主键（须在 `focus_roster.csv` 中且归属本人），或跨人物专题填 `multi` |
| `platform` | 必填 | `bilibili`、`weibo` 或 `douyin` |
| `query_keyword` | 必填 | 实际输入的检索词或话题标签 |
| `sort_mode` | 必填 | 排序与筛选方式，如 `综合排序`、`最多播放`、`最多弹幕`、`最新发布`、`实时微博`、`热门微博` |
| `time_window` | 必填 | 时间范围口径，如 `不限`、`2020-2026`、`忌日前后7天`、`2025高考季` |
| `captured_date` | 必填 | `YYYY-MM-DD`，实际检索日期 |
| `screened_count` | 必填 | 非负整数：本轮实际浏览/筛选的前 N 条候选数量 |
| `included_count` | 必填 | 非负整数：实际录入 `social_items.csv` 的条数（须 `<= screened_count`） |
| `collector` | 必填 | `A`、`B`、`C` 或 `D` |
| `notes` | 选填 | 备注平台限流、重复搬运比例、关键词噪声情况（如“曼巴”命中球鞋/蛇类） |

---

## 表三：`records.csv`（存量队列复核与事件时间线，13 列）

沿用原有 13 列格式，主要用于：
1. 从同目录 `queue.csv` 复制微博/知乎历史热搜候选并完成人工复核（`label` 与 `status`）；
2. 登记经权威媒体核实的重大事件时间线（`kind=event`）。

主键由 `person_id`、`platform`、`date`、`kind`、`item_id`、`metric` 组成。

| 列 | 填写规则 |
|---|---|
| `person_id` | 取自 `data/meta/people.csv` 或 `data/meta/focus_roster.csv` |
| `platform` | `zhwiki`、`weibo`、`zhihu`、`bilibili`、`douyin`、`news`、`official` 或 `other` |
| `date` | `YYYY-MM-DD`。浏览量记观测日，榜单记档案日，作品记首发日，事件记发生日 |
| `date_basis` | `UTC`、`Asia/Shanghai`、`local`（事件当地日）、`archive`（上游档案日） |
| `kind` | `daily` 日指标、`trend` 榜单、`content` 作品、`event` 已核事件 |
| `item_id` | 复核时原样保留；补采使用公开作品编号或事件稳定短名，不填用户 ID |
| `metric` | 仅 `daily` 填 `views`、`views_desktop`、`views_mobile-web` 或 `views_mobile-app` |
| `value` | 仅 `daily` 填非负整数；未知/缺测不补行 |
| `title` | 日表留空，其他填简短公开标题或中性事件描述 |
| `label` | `tribute`、`biography`、`reuse`、`meme`、`news`、`unrelated`、`unclear`；日表留空 |
| `status` | `accepted`、`review`、`excluded` |
| `source_url` | 指向公开原件的 HTTPS 永久链接 |
| `collector` | 自动生成是 `auto`，四名同学分别填 `A`、`B`、`C`、`D` |

---

## 判定、去重与校验流程

1. **先判人物指代，再判记忆维度**：先确认是否真正指向目标人物（排除同名同姓、品牌球鞋、纯影视剧讨论未提及人物本人等噪声，噪声标 `excluded`），再标注 `memory_dim`、`identity_retention` 与 `sentiment`。
2. **明确搬运与二创区分**：纯搬运生前录像/旧综艺/老采访/旧直播切片统一标 `clip_repost`；做了鬼畜、配音恶搞、抽象拼贴、音MAD 的标 `guichu`；涉及 AI 换脸/AI 语音/虚拟人/平台纪念账号的标 `ai_digital`。
3. **跨成员互审**：每人先提交 **30 条试采样例**（三平台各 10 条）对齐标注口径，再推进全量采集；组内按 15%–20% 比例交叉复核，将分歧记录在 PR 评论中由原负责人修订。
4. **提交前必跑离线校验**：

```bash
python3 scripts/check.py --merge
python3 -m unittest discover -s tests
```

脚本会同时校验 `records.csv`、`social_items.csv`、`sampling_log.csv` 及存量自动数据表，并分别输出合并后的 `scratch/accepted.csv` 与 `scratch/social_accepted.csv`。
