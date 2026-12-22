# 进阶拓展任务 A · B 站周年历史弹幕快照 + 抖音人群画像 + A 组扩容

负责人：**A（`@1400524382`）** · 覆盖人物（A 组 10 人）：张国荣、黄家驹、梅艳芳、邓丽君、周海媚、坂本龙一、高仓健、姚贝娜、黄鸿升、方大同。

> 请在个人独立本地仓库与分支中执行，**`data/raw/` 下原始数据与个人 `BILI_SESSDATA` 严禁入库**。

## 任务一：完成 A 组 10 人 B 站视频扩容与实时弹幕 XML（基础大样本）

```bash
python3 scripts/check.py --merge
python3 scripts/expand_bilibili_videos.py --group A --target 200 --max-bfs-seeds 35
python3 scripts/harvest_bilibili_danmaku.py --group A --per-person-top 15 --workers 1 --delay 1.0
```

- 抽检 `data/clean/bilibili_videos_A.csv` 每位人物 5–10 条标题确认无同名噪声。
- 产出：`data/clean/bilibili_videos_A.csv`、`bilibili_expansion_log_A.csv`、`bilibili_danmaku_A.csv.gz`、`bilibili_danmaku_coverage_A.csv`、`bilibili_danmaku_summary_A.csv` 及 `data/pilot/bilibili_danmaku_xml_sample/A_*.xml`。

## 任务二：B 站经典老视频跨年历史弹幕快照（Protobuf，本人登录态低频定点）

目标：解决“实时弹幕池会顶掉 2020–2023 年老弹幕”的痛点，用 **3–4 条高播经典老视频 × 3–4 个年度忌日/节日节点（总共仅约 15 次请求）**，纵向记录同一视频在多年间的仪式化弹幕回峰。

1. 从 `data/clean/bilibili_videos_A.csv` 中选出 3–4 条发布较早、累计弹幕高的代表视频（建议覆盖 **张国荣、黄家驹、坂本龙一、邓丽君**），复制模板 [history_targets_A.csv](templates/history_targets_A.csv) 为 `docs/expansion_tasks/history_targets_A.csv`，将 `BV_REPLACE_*` 替换为真实 BV 号与关键日期（用 `|` 分隔）。
2. 仅在当前本地终端会话静默导入本人 B 站登录 Cookie 中的 `SESSDATA`（不回显、不进命令历史，关闭终端即销毁，**绝不写入文件或命令参数**）：
   ```bash
   read -rs -p 'BILI_SESSDATA: ' BILI_SESSDATA && echo && export BILI_SESSDATA
   python3 scripts/harvest_bilibili_history_danmaku.py \
     --group A \
     --targets-csv docs/expansion_tasks/history_targets_A.csv \
     --delay 2.5
   unset BILI_SESSDATA
   ```
3. 脚本使用纯 Python Protobuf 解码器自动解析并**丢弃 `midHash`（用户哈希）**，产出脱敏文件：
   - `data/clean/bilibili_history_danmaku_A.csv.gz`
   - `data/clean/bilibili_history_coverage_A.csv`

## 任务三：巨量算数抖音人群年龄画像与 TGI（A 组 10 人）

目标：用字节跳动官方免费洞察平台验证**年轻群体（18–23 岁、24–30 岁）vs 银发/中年群体**对经典怀旧与周年人物（如张国荣、黄家驹、邓丽君、高仓健、方大同）的关注代际差异。

1. 手机号免费登录 [巨量算数](https://trendinsight.oceanengine.com/arithmetic-index)。
2. 参照模板 [douyin_oceanengine_profile_template.csv](templates/douyin_oceanengine_profile_template.csv)，新建 `data/clean/douyin_oceanengine_profile_A.csv`，逐一记录 A 组 10 位人物在统一观测窗口（如近一年或周年窗口，写明 `window_start` / `window_end`）的综合指数、搜索指数、各年龄段占比（`age_18_23_pct` 等）、年轻段 TGI（`age_18_23_tgi`、`age_24_30_tgi`）及 Top 关联词（未知项留空，不填 0）。

## 提交前验收清单

- [ ] 本地无 `SESSDATA` 明文残留，`git status` 中不含 `data/raw/` 或 `.env`。
- [ ] 运行 `python3 scripts/check.py --merge && python3 -m unittest discover -s tests` 全部通过。
- [ ] 提交 PR 并关联本 Issue，随后按 [docs/report_tasks/A.md](../report_tasks/A.md) 更新 `analysis/A/` 建模图表与 `results.csv`。
