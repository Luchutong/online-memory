# 进阶拓展任务 C · 抖音/B站/快手开源热榜全量解析 + 天大图书馆核查 + 第 5 种格式归档 + C 组扩容

负责人：**C（`@alanogino`）** · 覆盖人物（C 组 10 人）：张雪峰、左耳朵耗子、袁隆平、邓稼先、霍金、金庸、琼瑶、李咏、徐熙媛、高以翔。

> 请在个人独立本地仓库与分支中执行，**`data/raw/` 下原始克隆仓库与原始 XML 严禁入库**。

## 任务一：完成 C 组 10 人 B 站视频扩容与实时弹幕 XML（基础大样本）

```bash
python3 scripts/check.py --merge
python3 scripts/expand_bilibili_videos.py --group C --target 200 --max-bfs-seeds 35
python3 scripts/harvest_bilibili_danmaku.py --group C --per-person-top 15 --workers 1 --delay 1.0
```

- 抽检 `data/clean/bilibili_videos_C.csv` 每位人物 5–10 条标题，确认 `陈皓/耗子叔`、`李咏/李咏琪`、`大S/大S弯/大size` 无同名误命中。
- 产出：`data/clean/bilibili_videos_C.csv`、`bilibili_expansion_log_C.csv`、`bilibili_danmaku_C.csv.gz`、`bilibili_danmaku_coverage_C.csv`、`bilibili_danmaku_summary_C.csv` 及 `data/pilot/bilibili_danmaku_xml_sample/C_*.xml`。

## 任务二：抖音 / B 站 / 快手 2023–2026 开源历史热榜全量解析（免登录大样本）

目标：绕开抖音网页登录墙与反爬风控，直接从 MIT 开源归档 [`cxyfreedom/website-hot-hub`](https://github.com/cxyfreedom/website-hot-hub)（含 2023–2024、2025 Release 压缩包及 2026 主分支，持续更新至 2026-12）在本地解析 **约 30 万条抖音 + B 站 + 快手热榜标题**，按 30 位重点人物严格消歧筛选，补齐年轻视频平台的多年热榜大样本！

```bash
# 1. 仅克隆到本地忽略目录 data/raw/（切勿入库）
git clone --depth 1 https://github.com/cxyfreedom/website-hot-hub.git data/raw/website-hot-hub
mkdir -p data/raw/website-hot-hub/releases
# 2. 下载历史年份 Release 压缩包（2023-2024.zip 与 2025.zip）
gh release download v0.0.1 -R cxyfreedom/website-hot-hub -p '2023-2024.zip' -D data/raw/website-hot-hub/releases
gh release download v0.0.2 -R cxyfreedom/website-hot-hub -p '2025.zip' -D data/raw/website-hot-hub/releases
# （可选补充 2023 年更早日期）git clone --depth 1 https://github.com/lonnyzhang423/douyin-hot-hub.git data/raw/douyin-hot-hub

# 3. 本地解析并输出清洗候选表与逐日扫描覆盖率表
python3 scripts/parse_youth_hot_archives.py
```

- 核对并提交：`data/clean/youth_hot_candidates.csv`（抽检误命中后标 `accepted` 或 `excluded`）与 `data/clean/youth_hot_coverage.csv`（记录三平台每日扫描总条数，证明全量扫描规模），同时保存上游 MIT 许可快照至 `data/meta/website-hot-hub.LICENSE`。

## 任务三：巨量算数抖音人群画像（C 组 10 人）+ 天大图书馆核查 + 第 5 种源生格式归档

1. **巨量算数画像（C 组 10 人）**：登录 [巨量算数](https://trendinsight.oceanengine.com/arithmetic-index)，按 [模板](templates/douyin_oceanengine_profile_template.csv) 提交 `data/clean/douyin_oceanengine_profile_C.csv`（重点观察张雪峰、袁隆平、徐熙媛在 18–30 岁年轻群体中的 TGI 对比）。
2. **天津大学图书馆电子资源核查**：用天大统一身份认证登录 [天大图书馆主页](https://home.lib.tju.edu.cn/) 或 [远程访问云系统](https://p.lib.tju.edu.cn/)，在「数据库导航 / 试用数据库」检索 **`慧科 / WiseSearch`**、**`CNRDS`**、**`清博 / 新榜 / CSMAR`**，将核查日期、订购/试用状态（及如可用时的可导出字段）写入 `data/meta/tju_library_check.md`（若发现已订购慧科或 CNRDS，立刻在群内同步以便追加合规跨平台明细）。
3. **坐实第 5 种源生原始数据格式（HTML / PDF）**：保存 2–3 份公开官方原件样本至 `data/pilot/policy_html_pdf/`（如 B 站/微博纪念账号公开规则网页 `.html`、香港食环署“无尽思念”公开年报 `.pdf` 或巨量算数公开行业白皮书 `.pdf`），并参照 [source_format_inventory_template.csv](templates/source_format_inventory_template.csv) 生成 `data/meta/source_format_inventory.csv`，正式完成 **`JSON + Markdown + CSV + XML + HTML/PDF`** 5 种源生格式证据链。

## 提交前验收清单

- [ ] `git status` 中不含 `data/raw/` 或任何个人凭证。
- [ ] 运行 `python3 scripts/check.py --merge && python3 -m unittest discover -s tests` 全部通过。
- [ ] 提交 PR 并关联本 Issue，随后按 [docs/report_tasks/C.md](../report_tasks/C.md) 更新 `analysis/C/` 视频级预测、覆盖质检与 `results.csv`。
