# 进阶拓展任务 B · B 站“身份剥离”历史弹幕快照 + 抖音人群画像 + B 组扩容

负责人：**B（`@zlham`）** · 覆盖人物（B 组 10 人）：科比、比利·海灵顿、赵忠祥、迈克尔·杰克逊、鸟山明、吴孟达、李小龙、李玟、乔任梁、墨茶Official。

> 请在个人独立本地仓库与分支中执行，**`data/raw/` 下原始数据与个人 `BILI_SESSDATA` 严禁入库**。

## 任务一：完成 B 组 10 人 B 站视频扩容与实时弹幕 XML（基础大样本）

```bash
python3 scripts/check.py --merge
python3 scripts/expand_bilibili_videos.py --group B --target 200 --max-bfs-seeds 35
python3 scripts/harvest_bilibili_danmaku.py --group B --per-person-top 15 --workers 1 --delay 1.0
```

- 抽检 `data/clean/bilibili_videos_B.csv` 每位人物 5–10 条标题，确认 `李玟雨`、`科比·梅努`、`达叔传奇`、`墨茶色` 等同名干扰已彻底过滤。
- 产出：`data/clean/bilibili_videos_B.csv`、`bilibili_expansion_log_B.csv`、`bilibili_danmaku_B.csv.gz`、`bilibili_danmaku_coverage_B.csv`、`bilibili_danmaku_summary_B.csv` 及 `data/pilot/bilibili_danmaku_xml_sample/B_*.xml`。

## 任务二：B 站“身份剥离拐点”跨年历史弹幕快照（Protobuf，本人登录态低频定点）

目标：这是整篇报告最具创新性的硬核实证之一——选取 **3–4 条 2020–2023 年发布的高播老视频 × 4 个年度节点（共约 16 次请求）**，直接量化**同一视频的弹幕如何从“RIP/悼念/生平致敬”逐步演变为“牢大/曼巴/玩梗”或“AI 争议/赛博树洞”**。

1. 从 `data/clean/bilibili_videos_B.csv` 中选出 3–4 条标志性高播老视频（强烈建议包含 **科比 2020 年致敬视频、比利·海灵顿纪念视频、李玟经典现场、墨茶Official 纪念视频**），复制模板 [history_targets_B.csv](templates/history_targets_B.csv) 为 `docs/expansion_tasks/history_targets_B.csv`，替换为真实 BV 号与关键日期。
2. 仅在当前本地终端会话静默导入本人 B 站 `SESSDATA`（不回显、不进命令历史，**严禁写入文件、脚本或命令行参数**）：
   ```bash
   read -rs -p 'BILI_SESSDATA: ' BILI_SESSDATA && echo && export BILI_SESSDATA
   python3 scripts/harvest_bilibili_history_danmaku.py \
     --group B \
     --targets-csv docs/expansion_tasks/history_targets_B.csv \
     --delay 2.5
   unset BILI_SESSDATA
   ```
3. 脚本使用纯 Python Protobuf 解码器自动解析并**丢弃 `midHash`**，产出脱敏文件：
   - `data/clean/bilibili_history_danmaku_B.csv.gz`
   - `data/clean/bilibili_history_coverage_B.csv`

## 任务三：巨量算数抖音人群年龄画像与 TGI（B 组 10 人）

目标：用抖音官方数据量化**18–23 岁、24–30 岁年轻群体**对“玩梗符号人物（科比、比利·海灵顿、赵忠祥、迈克尔·杰克逊）”与“AI 复活/数字墓碑人物（李玟、乔任梁、墨茶）”的显著偏好度（TGI）。

1. 手机号免费登录 [巨量算数](https://trendinsight.oceanengine.com/arithmetic-index)。
2. 参照模板 [douyin_oceanengine_profile_template.csv](templates/douyin_oceanengine_profile_template.csv)，新建 `data/clean/douyin_oceanengine_profile_B.csv`，记录 B 组 10 位人物（若小众人物在巨量算数无收录，在 `notes` 注明“官方未收录”并保持数值列留空，严禁填 0）。

## 提交前验收清单

- [ ] 本地无 `SESSDATA` 明文残留，`git status` 中不含 `data/raw/` 或 `.env`。
- [ ] 运行 `python3 scripts/check.py --merge && python3 -m unittest discover -s tests` 全部通过。
- [ ] 提交 PR 并关联本 Issue，随后按 [docs/report_tasks/B.md](../report_tasks/B.md) 更新 `analysis/B/` 分类模型、跨年弹幕演化图与 `results.csv`。
