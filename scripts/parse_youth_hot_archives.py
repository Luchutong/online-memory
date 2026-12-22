"""Parse MIT-licensed Douyin / Bilibili / Kuaishou daily hot-list archives (2023-2026).

Reads locally cloned/extracted upstream MIT archives under gitignored `data/raw/`:
- Primary: https://github.com/cxyfreedom/website-hot-hub (archives/{douyin,bilibili,kuaishou}/*.md
  plus release zips `2023-2024.zip` and `2025.zip` if placed under `data/raw/website-hot-hub/releases/`)
- Optional supplement: https://github.com/lonnyzhang423/douyin-hot-hub (`archives/*.md`,
  filtered strictly to the `## 抖音热榜` main chart within the configured date window)

Uses strict per-person disambiguation regexes (`MATCH_RULES` in `expand_bilibili_videos.py`)
to extract candidate hot-list mentions across all 30 focus figures and emits daily coverage
counts proving the total raw headline scan volume.

Outputs:
- data/clean/youth_hot_candidates.csv   (matched Douyin/Bilibili/Kuaishou hot-list records)
- data/clean/youth_hot_coverage.csv     (daily headline counts & match counts per platform)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DATA, focus_roster
from expand_bilibili_videos import MATCH_RULES, clean_text, matches_person

DEFAULT_WEBSITE_HOT_HUB = DATA / "raw" / "website-hot-hub"
DEFAULT_DOUYIN_HOT_HUB = DATA / "raw" / "douyin-hot-hub"
OUT_CANDIDATES = DATA / "clean" / "youth_hot_candidates.csv"
OUT_COVERAGE = DATA / "clean" / "youth_hot_coverage.csv"

DATE_FILE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\.md$")
LIST_PREFIX_RE = re.compile(r"^\s*\d+\.\s+\[")
DECLARED_COUNT_RE = re.compile(r"^共\s*(\d+)\s*条\s*$")
DOUYIN_HOT_ID_RE = re.compile(r"/hot/(\d+)")
BILI_BV_RE = re.compile(r"(BV[0-9A-Za-z]{10})")
KUAISHOU_ID_RE = re.compile(r"/short-video/([0-9A-Za-z_-]+)")

PLATFORMS = ("douyin", "bilibili", "kuaishou")

CANDIDATE_FIELDS = [
    "person_id",
    "name_zh",
    "platform",
    "date",
    "rank",
    "item_id",
    "title",
    "source_url",
    "archive_source",
    "archive_file",
    "status",
]

COVERAGE_FIELDS = [
    "archive_source",
    "platform",
    "date",
    "reported_headlines",
    "total_headlines",
    "matched_candidates",
    "archive_file",
]


def canonicalize_url(url: str) -> str:
    """Drop query/fragment tracking or session params and keep clean public HTTPS URL."""
    u = urlsplit(url.strip())
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        return ""
    return urlunsplit((u.scheme, u.netloc, u.path, "", ""))


def extract_item_id(platform: str, canon_url: str, title: str, day: str) -> str:
    if platform == "bilibili":
        m = BILI_BV_RE.search(canon_url)
        if m:
            return m.group(1)
    if platform == "douyin":
        m = DOUYIN_HOT_ID_RE.search(canon_url)
        if m:
            return f"dyhot_{m.group(1)}"
    if platform == "kuaishou":
        m = KUAISHOU_ID_RE.search(canon_url)
        if m:
            return f"ks_{m.group(1)}"
    basis = canon_url if canon_url else f"{day}|{title}"
    digest = hashlib.sha1(f"{platform}|{basis}".encode("utf-8")).hexdigest()[:12]
    return f"{platform}_hot_{digest}"


def extract_markdown_section(md_text: str, heading: str) -> str:
    """Extract only lines under a specific `## <heading>` section (e.g. `## 抖音热榜`)."""
    lines = md_text.splitlines()
    in_section = False
    out: list[str] = []
    target = f"## {heading}"
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            if stripped == target:
                in_section = True
                continue
            if in_section:
                break
        if in_section:
            out.append(line)
    return "\n".join(out)


def parse_markdown_items(md_text: str) -> tuple[list[tuple[int, str, str]], str]:
    """Parse numbered Markdown links robustly even when titles contain nested `[...]`."""
    items: list[tuple[int, str, str]] = []
    reported = ""
    rank = 0
    for line in md_text.splitlines():
        s = line.strip()
        if not reported:
            dm = DECLARED_COUNT_RE.match(s)
            if dm:
                reported = dm.group(1)
                continue
        m = LIST_PREFIX_RE.match(line)
        if not m or not s.endswith(")"):
            continue
        # Split on the LAST `](` so nested brackets like `[青年]` inside titles stay intact
        inner = line[m.end():].rstrip()[:-1]
        sep = inner.rfind("](")
        if sep == -1:
            continue
        raw_title = inner[:sep]
        raw_url = inner[sep + 2:].strip()
        # Handle optional markdown link title or spaces
        if " " in raw_url:
            raw_url = raw_url.split(" ", 1)[0]
        canon = canonicalize_url(raw_url)
        title = clean_text(raw_title.replace(r"\[", "[").replace(r"\]", "]"))
        if not title or not canon:
            continue
        rank += 1
        items.append((rank, title, canon))
    return items, reported


def iter_candidate_sources(
    whh_dir: Path,
    dy_dir: Path,
    start_date: str,
    end_date: str,
):
    """Yield candidate (priority, archive_source, platform, day, rel_file, md_text, section_heading)."""
    # Priority 0: website-hot-hub directory files
    if whh_dir.exists():
        for plat in PLATFORMS:
            plat_dir = whh_dir / "archives" / plat
            if not plat_dir.exists():
                continue
            for md_path in sorted(plat_dir.glob("*.md")):
                m = DATE_FILE_RE.search(md_path.name)
                if not m:
                    continue
                day = m.group(1)
                if not (start_date <= day <= end_date):
                    continue
                yield (
                    0,
                    "cxyfreedom/website-hot-hub",
                    plat,
                    day,
                    f"archives/{plat}/{md_path.name}",
                    md_path.read_text(encoding="utf-8", errors="replace"),
                    None,
                )

        # Priority 1: website-hot-hub release zips
        zip_paths = sorted(list((whh_dir / "releases").glob("*.zip")) if (whh_dir / "releases").exists() else [])
        zip_paths += [p for p in sorted(whh_dir.glob("*.zip")) if p not in zip_paths]
        for zp in zip_paths:
            with zipfile.ZipFile(zp) as zf:
                for name in sorted(zf.namelist()):
                    norm = name.replace("\\", "/")
                    m = DATE_FILE_RE.search(norm)
                    if not m:
                        continue
                    day = m.group(1)
                    if not (start_date <= day <= end_date):
                        continue
                    parts = norm.split("/")
                    plat = next((p for p in PLATFORMS if p in parts), None)
                    if not plat:
                        continue
                    yield (
                        1,
                        f"cxyfreedom/website-hot-hub:{zp.name}",
                        plat,
                        day,
                        norm,
                        zf.read(name).decode("utf-8", errors="replace"),
                        None,
                    )

    # Priority 2: optional lonnyzhang423/douyin-hot-hub (filtered strictly to `## 抖音热榜`)
    if dy_dir.exists() and (dy_dir / "archives").exists():
        for md_path in sorted((dy_dir / "archives").glob("*.md")):
            m = DATE_FILE_RE.search(md_path.name)
            if not m:
                continue
            day = m.group(1)
            if not (start_date <= day <= end_date):
                continue
            yield (
                2,
                "lonnyzhang423/douyin-hot-hub",
                "douyin",
                day,
                f"archives/{md_path.name}",
                md_path.read_text(encoding="utf-8", errors="replace"),
                "抖音热榜",
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Parse local MIT Douyin/Bilibili/Kuaishou hot-list archives against 30 focus figures."
    )
    parser.add_argument("--website-hot-hub", type=Path, default=DEFAULT_WEBSITE_HOT_HUB)
    parser.add_argument("--douyin-hot-hub", type=Path, default=DEFAULT_DOUYIN_HOT_HUB)
    parser.add_argument("--start-date", default="2023-01-01", help="Inclusive start date YYYY-MM-DD (default: 2023-01-01)")
    parser.add_argument("--end-date", default="2026-12-31", help="Inclusive end date YYYY-MM-DD (default: 2026-12-31)")
    parser.add_argument("--out-candidates", type=Path, default=OUT_CANDIDATES)
    parser.add_argument("--out-coverage", type=Path, default=OUT_COVERAGE)
    args = parser.parse_args()

    if not args.website_hot_hub.exists() and not args.douyin_hot_hub.exists():
        print(
            "ERROR: No local archive repository found under data/raw/.\n"
            "Clone cxyfreedom/website-hot-hub into data/raw/website-hot-hub first:\n"
            "  git clone --depth 1 https://github.com/cxyfreedom/website-hot-hub.git data/raw/website-hot-hub",
            file=sys.stderr,
        )
        sys.exit(1)

    roster = focus_roster()
    all_pids = list(MATCH_RULES.keys())

    # Validate competing files per (platform, day) BEFORE choosing one, so empty files never mask valid ones
    best_per_day: dict[tuple[str, str], tuple[int, str, str, list[tuple[int, str, str]], str]] = {}
    for prio, src, plat, day, rel_file, md_text, heading in iter_candidate_sources(
        args.website_hot_hub, args.douyin_hot_hub, args.start_date, args.end_date
    ):
        scoped_text = extract_markdown_section(md_text, heading) if heading else md_text
        items, reported = parse_markdown_items(scoped_text)
        key = (plat, day)
        if key not in best_per_day:
            best_per_day[key] = (prio, src, rel_file, items, reported)
        else:
            cur_prio, _, _, cur_items, _ = best_per_day[key]
            # Replace if current winner is empty and challenger has items, or challenger has higher priority & items
            if (not cur_items and items) or (items and prio < cur_prio):
                best_per_day[key] = (prio, src, rel_file, items, reported)

    candidates: dict[tuple[str, str, str, str], dict] = {}
    coverage_rows: list[dict] = []
    total_scanned = 0
    mismatches = 0

    for (plat, day), (_, src, rel_file, items, reported) in sorted(best_per_day.items()):
        total_scanned += len(items)
        if reported and int(reported) != len(items):
            mismatches += 1
        day_matches = 0
        safe_src = clean_text(src)
        safe_rel = clean_text(rel_file)
        for rank, title, canon_url in items:
            for pid in all_pids:
                if not matches_person(pid, title):
                    continue
                item_id = extract_item_id(plat, canon_url, title, day)
                key = (pid, plat, day, item_id)
                if key in candidates:
                    continue
                candidates[key] = {
                    "person_id": pid,
                    "name_zh": roster[pid]["name_zh"],
                    "platform": plat,
                    "date": day,
                    "rank": str(rank),
                    "item_id": item_id,
                    "title": title[:120],
                    "source_url": canon_url,
                    "archive_source": safe_src,
                    "archive_file": safe_rel,
                    "status": "review",
                }
                day_matches += 1
        coverage_rows.append({
            "archive_source": safe_src,
            "platform": plat,
            "date": day,
            "reported_headlines": reported,
            "total_headlines": str(len(items)),
            "matched_candidates": str(day_matches),
            "archive_file": safe_rel,
        })

    sorted_cands = sorted(
        candidates.values(),
        key=lambda r: (r["platform"], r["date"], int(r["rank"]), r["person_id"]),
    )
    sorted_cov = sorted(coverage_rows, key=lambda r: (r["platform"], r["date"], r["archive_source"]))

    args.out_candidates.parent.mkdir(parents=True, exist_ok=True)
    with args.out_candidates.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CANDIDATE_FIELDS)
        w.writeheader()
        w.writerows(sorted_cands)

    with args.out_coverage.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COVERAGE_FIELDS)
        w.writeheader()
        w.writerows(sorted_cov)

    print(
        f"DONE: scanned {total_scanned:,} headlines across {len(sorted_cov):,} platform-days "
        f"(count_mismatches={mismatches}) -> {len(sorted_cands):,} matched candidates written to {args.out_candidates}",
        flush=True,
    )


if __name__ == "__main__":
    main()
