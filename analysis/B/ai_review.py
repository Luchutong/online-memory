"""R10 22 条 ai_afterlife 单条内容的逐条复核与标签流向。

复核口径（仅凭公开页面与标题，不推断观众认知，也不推定授权状态）：
- 原作留存：保留原始影像/声音，含 AI 修复后重发；
- 剪辑再传播：原始素材的二次剪辑或片段搬运；
- 生成式模拟：用生成式模型或虚拟形象重现逝者外貌/声音；
- 事件报道：媒体报道、平台公告、家属回应等关于事件的记录。
授权证据只记公开可查者，其余记“未知”。
"""
from __future__ import annotations

from collections import Counter, defaultdict

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from common import TAB_DIR, load_social, save_fig, write_csv

CATEGORIES = ("原作留存", "剪辑再传播", "生成式模拟", "事件报道")
AUTH = ("可查", "未知")

# item_id: (复核类别, 授权证据, 证据说明)
REVIEW = {
    "BV1j34y1i724": ("生成式模拟", "未知", "全息/虚拟形象演出合集，未见公开授权说明"),
    "BV1cd8qzvEgM": ("生成式模拟", "未知", "AI 声音翻唱，未见公开授权说明"),
    "BV1A8sqzRE6i": ("生成式模拟", "未知", "sora2 生成视频引发的反应视频"),
    "BV1K5EZ69Efs": ("生成式模拟", "未知", "以生成式视频“复活”的整活作品"),
    "BV1SW4y1d7Td": ("生成式模拟", "未知", "【AI比利】声音与形象合成"),
    "BV1tv4y1v7Pa": ("生成式模拟", "未知", "AI 绘图迭代生成人物形象"),
    "BV1KfV6zGEVq": ("生成式模拟", "未知", "AI 中文配音替换原片旁白"),
    "BV17zNwzAEBT": ("生成式模拟", "未知", "AI 同人短片，使用 AI 赵忠祥配音"),
    "BV1MzmZzUEkd": ("生成式模拟", "未知", "AI 生成 MJ 小剧场"),
    "BV1ogUWzYEVD": ("生成式模拟", "未知", "AI 生成龙珠场景"),
    "BV1Zi42197ss": ("生成式模拟", "未知", "AI 生成龙珠角色致敬"),
    "BV1chxz61EkD": ("原作留存", "未知", "原曲 AI 修复/重置后重发"),
    "BV1MvUjzPE8J": ("生成式模拟", "未知", "AI 制作致敬短片"),
    "BV1jvUszTEGG": ("剪辑再传播", "未知", "台湾综艺原片片段搬运，节目版权归属未注明"),
    "BV1Hp421U7ZG": ("事件报道", "可查", "家属公开回应，明确表示未经同意、不可接受"),
    "BV11Q4y1h7c5": ("剪辑再传播", "未知", "电视剧原片片段搬运，版权归属未注明"),
    "BV15e4y1V7fC": ("事件报道", "可查", "纪念账号评论区现状记录，账号纪念状态可核"),
    "BV1TV411b7N2": ("事件报道", "可查", "B 站将墨茶 Official 列为纪念账号的报道"),
    "BV1pp4y1W7qT": ("事件报道", "可查", "B 站官方回应：列为纪念账号并返还打赏"),
    "BV1tv411s77k": ("事件报道", "可查", "同一平台公告的另一次转载"),
    "BV1ct4y167XF": ("事件报道", "可查", "纪念账号与打赏返还的短讯"),
    "BV1WR4y1w7iJ": ("事件报道", "可查", "墨茶之后同类账号纪念化的报道"),
}


def build_r10(items):
    ai = [r for r in items if r["memory_dim"] == "ai_afterlife"]
    rows, missing = [], []
    for r in sorted(ai, key=lambda x: (x["person_id"], x["item_id"])):
        cat, auth, note = REVIEW.get(r["item_id"], ("", "", ""))
        if not cat:
            missing.append(r["item_id"])
        rows.append({
            "item_id": r["item_id"], "person_id": r["person_id"], "platform": r["platform"],
            "title": r["title"], "initial_label": r["memory_dim"],
            "review_category": cat, "authorization": auth, "evidence_note": note,
            "source_url": r["source_url"],
        })
    write_csv(TAB_DIR / "R10.csv",
              ["item_id", "person_id", "platform", "title", "initial_label",
               "review_category", "authorization", "evidence_note", "source_url"], rows)
    if missing:
        raise SystemExit(f"有 {len(missing)} 条未复核：{missing}")

    flows = Counter((r["review_category"], r["authorization"]) for r in rows)
    cat_counts = Counter(r["review_category"] for r in rows)
    auth_counts = Counter(r["authorization"] for r in rows)

    fig, ax = plt.subplots(figsize=(11.6, 5.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")

    def box(x, y, w, h, text, color, fontsize=10):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.12",
                                    linewidth=1, edgecolor="#2d3748", facecolor=color, alpha=0.9))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize)

    def arrow(x0, y0, x1, y1, rad=0.0, lw=1.3):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=11,
                                     linewidth=lw, color="#4a5568", alpha=0.65,
                                     connectionstyle=f"arc3,rad={rad}"))

    box(0.15, 4.1, 1.7, 1.8, f"初标\nai_afterlife\n{len(rows)} 条", "#edf2f7", 11)
    colors = ["#c6f6d5", "#bee3f8", "#fed7d7", "#e9d8fd"]
    ys = [7.5, 5.6, 3.7, 1.8]
    for (cat, color, y) in zip(CATEGORIES, colors, ys):
        box(3.1, y, 2.3, 1.25, f"{cat}\n{cat_counts[cat]} 条", color)
        arrow(1.85, 5.0, 3.1, y + 0.62)
    box(7.1, 5.6, 2.6, 1.5, f"授权证据可查\n{auth_counts['可查']} 条\n（平台公告/家属声明）", "#fefcbf")
    box(7.1, 2.4, 2.6, 1.5, f"授权证据未知\n{auth_counts['未知']} 条\n（不推定侵权或已授权）", "#e2e8f0")
    for cat, color, y in zip(CATEGORIES, colors, ys):
        n_ok = flows[(cat, "可查")]
        n_unknown = flows[(cat, "未知")]
        if n_ok:
            arrow(5.4, y + 0.62, 7.1, 6.35, rad=-0.12)
            ax.text(5.55, y + 0.72, f"{n_ok}", fontsize=8.5, color="#2d3748")
        if n_unknown:
            arrow(5.4, y + 0.62, 7.1, 3.15, rad=0.12)
            ax.text(5.55, y + 0.42, f"{n_unknown}", fontsize=8.5, color="#2d3748")
    ax.set_title("R10 数字纪念与 AI 标签复核前后流向（22 条单条内容）", fontsize=12)
    save_fig(fig, "R10")

    return {
        "n": len(rows), "categories": dict(cat_counts), "authorization": dict(auth_counts),
        "unknown_examples": [r["item_id"] for r in rows if r["authorization"] == "未知"][:3],
    }


def main():
    items, *_ = load_social()
    print(build_r10(items))


if __name__ == "__main__":
    main()
