# 四人共用的数据格式

所有新观察沿用 submissions/A/records.csv 的 13 列。UTF-8，逗号分隔，保留表头，含英文逗号的字段加双引号，未知值留空。日期按来源原样记录。主键由 person_id、platform、date、kind、item_id、metric 组成。不要把姓名或标题当作主键。

| 列 | 填写规则 |
|---|---|
| person_id | 取自 data/meta/people.csv，例如 kobe、zhang_xuefeng。新增人物先统一主键 |
| platform | zhwiki、weibo、zhihu、bilibili、douyin、news、official 或 other |
| date | YYYY-MM-DD。浏览量记观测日，榜单记档案日，作品记首发日，事件记发生日。截止 2026-12-19 |
| date_basis | UTC、Asia/Shanghai、local（事件当地日）、archive（上游档案日） |
| kind | daily 日指标、trend 榜单、content 作品、event 已核事件 |
| item_id | 复核时原样保留；补采使用公开作品编号或事件稳定短名，不填用户 ID |
| metric | 仅 daily 填 views、views_desktop、views_mobile-web 或 views_mobile-app |
| value | 仅 daily 填非负整数。零是实测零，缺测不补行 |
| title | 日表留空，其他填简短公开标题或中性事件描述。不要复制全文或评论 |
| label | tribute 纪念、biography 生平、reuse 旧作或知识复用、meme 玩梗、news 报道、unrelated 无关、unclear 不能判定。日表留空 |
| status | accepted 确认、review 待复核、excluded 排除。自动日表的 accepted 指日期一致，不代表已作因果验证 |
| source_url | 指向公开原件的 HTTPS 永久链接，删除追踪参数、临时签名与凭证 |
| collector | 自动生成是 auto，四名同学分别填 A、B、C、D |

补采事件示例，复制前核实来源并先查重。

```csv
person_id,platform,date,date_basis,kind,item_id,metric,value,title,label,status,source_url,collector
zhang_xuefeng,news,2026-03-24,Asia/Shanghai,event,obituary_20260324,,,公司发布讣告,news,accepted,https://www.jfdaily.com/wx/detail.do?id=1086481,C
```

## 判定与提交

1. 从自己的 queue.csv 复制完整一行到 records.csv，保留主键、标题和来源网址，只改 label 和 status。队列只读，不确定的先留 review。查重时同一平台、同一日期、同一人物的同一来源只提交一次。跨日上榜可分别记录。
2. 先查人物指代，再看内容主旨。单独出现“曼巴”或“峰学蔚来”不足以判定。标题不能说明意图时标 unclear 和 review。无关用 unrelated 和 excluded。作品被重新剪辑时记本次发布日期，原始发布与转载分别查证。
3. 新作品和事件直接追加到 records.csv。复核同伴的样本时把意见写进合并请求，由原负责人修改，避免提交两个相同主键。公共仓库禁止上传个人账号资料、原始评论、联系方式、登录信息或未经许可的音视频。
4. 运行 `python3 scripts/check.py --merge`。人工复核替换相同主键的待复核记录，未决和排除不进结果。分析时只汇总同一个 metric，渠道与总量不能相加。日期冲突需要保留证据，不能覆盖原始日期。
