# 逝者形象的娱乐化消费及其伦理边界

本目录保存第五轮数据分析报告的 LaTeX 源文件、PaperDraw 风格矢量图和编译后的 PDF。

## 文件

- `main.tex`：报告主文件
- `sections/`：九个章节
- `redraw_round5_paperdraw.py`：生成八张矢量图的脚本
- `figures_paperdraw/`：图表 PDF
- `main.pdf`：编译结果

## 编译

当前环境可使用 `tectonic` 编译 XeTeX 源文件：

```bash
cd report
tectonic -X compile main.tex
```

有完整 TeX Live 环境时，也可以使用：

```bash
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

## 数据来源

正文使用 `analysis/round4` 和 `analysis/round5` 中的汇总结果，重点文件包括 `kobe.csv`、`zhang.csv`、`zhang_works.csv`、`sensitivity.csv`、`network.csv`、`m3_dynamic.csv`、`metrics.csv`、`challenge_metrics.csv`、`order_check.csv`、`candidate_summary.csv` 和 `work_candidates.csv`。重复发送保留，跨来源仅按 `(cid,dmid)` 处理同一条记录。

图表数字均在正文中标出分母和口径。模型筛选候选数不作为真实玩梗比例，快照可见集合不作为新增发送，发送次数不作为人数。
