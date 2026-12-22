# 进阶一轮：B 站 / 抖音年轻媒体多源数据拓展分工（A / B / C）

为充分体现 **B 站与抖音等年轻化中文互联网平台** 的表达特征，同时把社交媒体侧数据量级拉齐至与维基百科（16.2 万条）同量级甚至反超、并彻底坐实 **5 种源生原始数据格式**，本轮在上一轮“B 站视频扩容 + 实时弹幕 XML”基础上，设计 **A / B / C 三组进阶拓展任务**（全部无文件冲突，**严禁在 Git 中推送 `data/raw/` 原始数据或任何个人 Cookie / `SESSDATA`**）。

## 总分工矩阵

| 成员 | GitHub | 进阶数据拓展专项（无冲突交付） | 核心产出文件 |
|---|---|---|---|
| **A** | `1400524382` | 1. **A 组 10 人 B 站视频扩容 + 实时弹幕 XML**<br>2. **B 站跨年历史弹幕纵向快照（Protobuf，本人登录态低频定点 3–4 条经典老视频）**：验证周年/忌日弹幕长期回峰<br>3. **巨量算数抖音人群画像（A 组 10 人）**：记录 18–30 岁占比与 TGI | `data/clean/bilibili_videos_A.csv`<br>`data/clean/bilibili_danmaku_A.csv.gz`<br>`data/clean/bilibili_history_danmaku_A.csv.gz`<br>`data/clean/douyin_oceanengine_profile_A.csv` |
| **B** | `zlham` | 1. **B 组 10 人 B 站视频扩容 + 实时弹幕 XML**<br>2. **B 站“身份剥离拐点”历史弹幕快照（Protobuf，本人登录态低频定点 3–4 条老视频）**：追踪科比/比利/李玟/墨茶 2020–2026 弹幕从致敬到玩梗的语义拐点<br>3. **巨量算数抖音人群画像（B 组 10 人）**：量化年轻群体对玩梗/亚文化人物的 TGI 偏好 | `data/clean/bilibili_videos_B.csv`<br>`data/clean/bilibili_danmaku_B.csv.gz`<br>`data/clean/bilibili_history_danmaku_B.csv.gz`<br>`data/clean/douyin_oceanengine_profile_B.csv` |
| **C** | `alanogino` | 1. **C 组 10 人 B 站视频扩容 + 实时弹幕 XML**<br>2. **抖音 / B 站 / 快手 2023–2026 开源历史热榜全量解析（免登录大样本）**：扫描约 30 万条年轻视频平台热榜并按 30 人严格消歧<br>3. **巨量算数抖音人群画像（C 组 10 人）+ 天大图书馆（慧科/CNRDS）核查 + 第 5 种源生格式（官方 HTML/PDF）归档** | `data/clean/bilibili_videos_C.csv`<br>`data/clean/bilibili_danmaku_C.csv.gz`<br>`data/clean/youth_hot_candidates.csv`<br>`data/clean/youth_hot_coverage.csv`<br>`data/clean/douyin_oceanengine_profile_C.csv`<br>`data/meta/tju_library_check.md`<br>`data/meta/source_format_inventory.csv` |

## 详细任务书

- [A 组进阶任务书](A.md)
- [B 组进阶任务书](B.md)
- [C 组进阶任务书](C.md)
- [模板文件目录](templates/)

## 合规与安全底线（必读）

1. **个人登录态仅用于 B 站低频定点历史弹幕（每组仅 3–4 条视频、共约 12–20 次请求）**：
   - `BILI_SESSDATA` **只能通过本地终端静默输入环境变量**（`read -rs -p 'BILI_SESSDATA: ' BILI_SESSDATA && echo && export BILI_SESSDATA`），避免写入 Bash 历史，严禁写入代码、CSV、Markdown、Issue 或 `.env` 推送到仓库；
   - 脚本禁止带 Cookie 跨站重定向，单线程运行且所有接口统一间隔 `>= 1.5s`（默认 `2.5s`），遇 `HTTP 412/429` 或 `-101` 立即熔断停止；
   - 解析阶段**自动丢弃 Protobuf 字段 6（`midHash` 发送者哈希）**，只保存匿名文本、时间戳与播放偏移。
2. **抖音侧坚持零风控合规采集**：不拿个人抖音号跑自动化爬虫、不破解滑块/签名；用 **MIT 开源历史热榜归档（量级）+ 巨量算数官方人群画像（年轻代际结构）+ 已有精标作品（BGM/切片形态）** 完整覆盖抖音生态。
3. **本地原始大文件严禁入库**：`data/raw/`（含原始 `.xml`、`.so`、`.jsonl` 及克隆的 `website-hot-hub` 仓库）已配置 `.gitignore`，切勿 `git add -f`。
4. **独立工作目录与提交前校验**：每位成员在各自独立克隆目录与分支中运行命令，提交前务必通过：
   ```bash
   python3 scripts/check.py --merge
   python3 -m unittest discover -s tests
   ```
