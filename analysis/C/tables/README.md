# 底表索引

S01 按审核状态列出采集行数。S04 按相对日期分段，S05 按字段列出缺测分子和分母，二者的 all 与 common8 是重叠口径，不能相加。S07 的空值表示人物日期待核，平台列为严格逝后发布数。R06 是张雪峰月表，R09 是 MAE、绝对误差中位数和最大误差。

eligibility 列出全部 109 人及缺日原因。predictions 含训练集留一和留出结果，holdout 为同表留出子集。sensitivity 的差值为 C 减 A，MAE_without 为不重新拟合、去掉该人物后的误差。decay_check 中 event 为 0 表示右删失，空值表示日期平移后资料不足。anniversary_check 中 headline_days 是标题日记录数，同日可能有多个标题。

common8 的 all 为三个平台合计，clip_repost 是作品类型，可能与 reuse 等用途重合。cases 是四条示例，不作穷举。
