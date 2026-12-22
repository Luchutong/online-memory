"""B 部分公共数据加载与口径定义。

运行前先在仓库根目录执行 python3 scripts/check.py --merge 生成 scratch/social_accepted.csv。
本目录只分析三平台社交条目（scratch/social_accepted.csv）与 scripts/sampling_log，
不读取登录信息、私信与可识别的普通用户资料。
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
B_DIR = Path(__file__).resolve().parent
FIG_DIR = B_DIR / "figures"
TAB_DIR = B_DIR / "tables"
SEED = 42

CLASSES = ("致敬", "复用", "玩梗")
DIM_TO_CLASS = {"tribute": "致敬", "ritual": "致敬", "reuse": "复用", "meme": "玩梗"}
CLASS_TO_DIM = {"致敬": ("tribute", "ritual"), "复用": ("reuse",), "玩梗": ("meme",)}

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

for _name in ("Microsoft YaHei", "Noto Sans SC", "SimHei"):
    if any(f.name == _name for f in fm.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [_name, "DejaVu Sans"]
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 130
plt.rcParams["savefig.dpi"] = 160
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.25
plt.rcParams["grid.linewidth"] = 0.7
plt.rcParams["font.size"] = 10

PALETTE = ["#2b6cb0", "#c53030", "#2f855a", "#b7791f", "#6b46c1", "#319795", "#975a16"]
PLATFORM_ZH = {"bilibili": "B站", "weibo": "微博", "douyin": "抖音"}
DIM_ZH = {
    "tribute": "致敬", "biography": "生平", "reuse": "复用", "meme": "玩梗",
    "ritual": "周期", "ai_afterlife": "AI 复活", "controversy": "争议", "news": "新闻",
}

# 姓名与绰号线索（只用于标题表层判定，不涉及画面与配音）
NAME_TOKENS = {
    "kobe": ("科比", "布莱恩特", "Kobe", "kobe"),
    "billy_herrington": ("比利", "海灵顿", "比利王"),
    "zhao_zhongxiang": ("赵忠祥",),
    "michael_jackson": ("迈克尔杰克逊", "杰克逊", "MJ", "Mj"),
    "akira_toriyama": ("鸟山明",),
    "ng_man_tat": ("吴孟达", "达叔"),
    "bruce_lee": ("李小龙", "李振藩", "Bruce Lee"),
    "zhang_xuefeng": ("张雪峰",),
    "ref038": ("左耳朵耗子", "陈皓"),
}
NICKNAME_TOKENS = {
    "kobe": ("牢大", "黑曼巴", "曼巴", "小飞侠", "24号", "8号"),
    "billy_herrington": ("森之妖精", "哲学", "兄贵"),
    "zhao_zhongxiang": ("动物世界", "春天到了"),
    "michael_jackson": ("太空步",),
    "ng_man_tat": ("达叔",),
    "bruce_lee": ("精武门", "截拳道"),
}


def read_csv(path):
    p = ROOT / path if not Path(path).is_absolute() else Path(path)
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fieldnames, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def save_fig(fig, name):
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{name}.png")
    plt.close(fig)


def load_social():
    """返回 (items, topics, roster, logs)。items 为单条作品/帖子，topics 为 589 条话题入口。"""
    rows = read_csv("scratch/social_accepted.csv")
    items = [r for r in rows if r["item_type"] != "topic"]
    topics = [r for r in rows if r["item_type"] == "topic"]
    roster = {r["person_id"]: r for r in read_csv("data/meta/focus_roster.csv")}
    logs = []
    for c in "ABCD":
        for r in read_csv(f"submissions/{c}/sampling_log.csv"):
            r["collector"] = r.get("collector") or c
            logs.append(r)
    return items, topics, roster, logs


def name_in_title(pid, title):
    return any(t.lower() in title.lower() for t in NAME_TOKENS.get(pid, ()))


def nickname_in_title(pid, title):
    return any(t.lower() in title.lower() for t in NICKNAME_TOKENS.get(pid, ()))


def name_tokens(pid):
    return list(NAME_TOKENS.get(pid, ())) + list(NICKNAME_TOKENS.get(pid, ()))


def initial_class(row):
    return DIM_TO_CLASS.get(row["memory_dim"], "")


def ensure_dirs():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    TAB_DIR.mkdir(parents=True, exist_ok=True)


__all__ = [n for n in dir() if not n.startswith("_")]
