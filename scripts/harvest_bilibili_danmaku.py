"""Harvest public Bilibili danmaku XML for expanded video corpus.

Uses only documented public, zero-login Bilibili read-only XML endpoint:
- https://comment.bilibili.com/{cid}.xml

Privacy & Hygiene:
- No login cookies, no user profiles, no private data.
- Strips `user_crc32` (field 7 of `<d p="...">`) from all clean outputs and
  DOM-redacts it to `REDACTED` in tracked sample XMLs to prevent UID re-identification.
- Saves raw XML under gitignored `data/raw/bilibili_danmaku_xml/`.

Outputs (with --group A|B|C):
- data/raw/bilibili_danmaku_xml/{person_id}/{bvid}_{cid}.xml  (gitignored raw XML)
- data/clean/bilibili_danmaku_{group}.csv.gz                  (parsed, deduplicated, privacy-safe CSV.gz)
- data/clean/bilibili_danmaku_coverage_{group}.csv            (per-video XML harvest & date coverage)
- data/clean/bilibili_danmaku_summary_{group}.csv             (per-person summary table)
- data/pilot/bilibili_danmaku_xml_sample/{group}_*.xml        (4 DOM-redacted sample XML files)

Also supports `--verify-abc` for D's strict final acceptance across all three groups.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import gzip
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT / "data" / "clean"
RAW_XML_DIR = ROOT / "data" / "raw" / "bilibili_danmaku_xml"
SAMPLE_XML_DIR = ROOT / "data" / "pilot" / "bilibili_danmaku_xml_sample"

TZ = timezone(timedelta(hours=8))
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
HEADERS = {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}

DM_FIELDS = [
    "person_id",
    "bvid",
    "cid",
    "dmid",
    "send_ts",
    "send_date",
    "play_sec",
    "mode",
    "font_size",
    "color",
    "pool",
    "text",
]

COV_FIELDS = [
    "person_id",
    "name_zh",
    "bvid",
    "cid",
    "publish_date",
    "reported_danmaku",
    "fetched_xml_danmaku",
    "min_send_date",
    "max_send_date",
    "xml_bytes",
    "status",
]

SUM_FIELDS = [
    "person_id",
    "name_zh",
    "videos_total",
    "videos_with_danmaku_gt0",
    "videos_xml_ok",
    "total_reported_danmaku",
    "total_fetched_danmaku",
    "min_send_date",
    "max_send_date",
]

PLAY_SEC_RE = re.compile(r"^\d+(?:\.\d+)?$")
_rate_lock = threading.Lock()
_backoff_until = 0.0


def clean_dm_text(text: str | None) -> str:
    if not text:
        return ""
    s = re.sub(r"[\r\n\t\x00-\x08\x0b\x0c\x0e-\x1f]+", " ", text).strip()
    if s.startswith(("=", "+", "-", "@")):
        s = "'" + s
    return s


def decompress_xml(raw: bytes) -> str:
    for wbits in (-zlib.MAX_WBITS, zlib.MAX_WBITS, 16 + zlib.MAX_WBITS):
        try:
            return zlib.decompress(raw, wbits).decode("utf-8", errors="replace")
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace")


def is_valid_danmaku_xml(xml_text: str) -> bool:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return False
    if root.tag != "i":
        return False
    return root.find("chatid") is not None or root.find("d") is not None


def fetch_xml(cid: str, retries: int = 3) -> tuple[str | None, str]:
    global _backoff_until
    url = f"https://comment.bilibili.com/{cid}.xml"
    last_status = "network_error"
    for attempt in range(retries):
        with _rate_lock:
            now = time.monotonic()
            wait = _backoff_until - now
        if wait > 0:
            time.sleep(min(wait, 15.0))
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
            xml_text = decompress_xml(raw)
            if not is_valid_danmaku_xml(xml_text):
                return None, "invalid_xml_structure"
            return xml_text, "ok"
        except urllib.error.HTTPError as e:
            last_status = f"http_{e.code}"
            if e.code in (412, 429):
                with _rate_lock:
                    _backoff_until = max(_backoff_until, time.monotonic() + 4.0 * (attempt + 1))
                time.sleep(2.5 * (attempt + 1))
                continue
            if e.code in (404, 403):
                return None, last_status
            time.sleep(1.5 * (attempt + 1))
        except Exception:
            last_status = "network_error"
            time.sleep(1.5 * (attempt + 1))
    return None, last_status


def redact_xml_user_hash(xml_text: str) -> str:
    """DOM-redact field 7 (user_crc32) on every <d p="..."> element for tracked sample XMLs."""
    root = ET.fromstring(xml_text)
    if root.tag != "i":
        raise ValueError(f"Unexpected XML root tag: {root.tag}")
    for d in root.findall("d"):
        p_attr = d.attrib.get("p")
        if p_attr is None:
            continue
        parts = p_attr.split(",")
        if len(parts) >= 7:
            parts[6] = "REDACTED"
            d.attrib["p"] = ",".join(parts)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def parse_xml_file(xml_path: Path, person_id: str, bvid: str, cid: str) -> list[dict]:
    xml_text = xml_path.read_text(encoding="utf-8", errors="replace")
    root = ET.fromstring(xml_text)
    if root.tag != "i" or (root.find("chatid") is None and root.find("d") is None):
        raise ValueError(f"Invalid danmaku XML root in {xml_path}")
    rows: list[dict] = []
    seen_dmid: set[str] = set()
    for d in root.findall("d"):
        p_attr = d.attrib.get("p", "")
        parts = p_attr.split(",")
        if len(parts) < 8:
            continue
        text = clean_dm_text(d.text)
        if not text:
            continue
        play_sec = parts[0].strip()
        mode = parts[1].strip()
        font_size = parts[2].strip()
        color = parts[3].strip()
        send_ts_raw = parts[4].strip()
        pool = parts[5].strip()
        # parts[6] is user_crc32 -> intentionally omitted for privacy!
        dmid = parts[7].strip()
        if not (
            PLAY_SEC_RE.match(play_sec)
            and mode.isascii() and mode.isdigit()
            and font_size.isascii() and font_size.isdigit()
            and color.isascii() and color.isdigit()
            and send_ts_raw.isascii() and send_ts_raw.isdigit()
            and pool.isascii() and pool.isdigit()
            and dmid.isascii() and dmid.isdigit()
        ):
            continue
        if dmid in seen_dmid:
            continue
        send_ts = int(send_ts_raw)
        if send_ts <= 0:
            continue
        try:
            send_date = datetime.fromtimestamp(send_ts, TZ).date().isoformat()
        except Exception:
            continue
        seen_dmid.add(dmid)
        rows.append({
            "person_id": person_id,
            "bvid": bvid,
            "cid": cid,
            "dmid": dmid,
            "send_ts": str(send_ts),
            "send_date": send_date,
            "play_sec": play_sec,
            "mode": mode,
            "font_size": font_size,
            "color": color,
            "pool": pool,
            "text": text,
        })
    return rows


def load_videos(videos_csv: Path, people_filter: set[str] | None) -> list[dict]:
    with videos_csv.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if people_filter:
        rows = [r for r in rows if r["person_id"] in people_filter]
    return rows


def is_cached_xml_valid(xml_path: Path) -> bool:
    if not xml_path.exists() or xml_path.stat().st_size <= 20:
        return False
    try:
        return is_valid_danmaku_xml(xml_path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return False


def verify_all_abc_deliverables() -> int:
    """Strict D-stage acceptance gate: requires all A/B/C deliverables, checks privacy & cross-group BV overlap."""
    from expand_bilibili_videos import CLEAN_FIELDS as VIDEO_FIELDS, GROUPS, matches_person
    missing = []
    bvid_to_groups: dict[str, list[str]] = defaultdict(list)
    total_videos = 0
    total_dm = 0

    for grp in ("A", "B", "C"):
        req_files = [
            CLEAN_DIR / f"bilibili_videos_{grp}.csv",
            CLEAN_DIR / f"bilibili_expansion_log_{grp}.csv",
            CLEAN_DIR / f"bilibili_danmaku_{grp}.csv.gz",
            CLEAN_DIR / f"bilibili_danmaku_coverage_{grp}.csv",
            CLEAN_DIR / f"bilibili_danmaku_summary_{grp}.csv",
        ]
        for p in req_files:
            if not p.exists():
                missing.append(str(p.relative_to(ROOT)))
        samples = sorted(SAMPLE_XML_DIR.glob(f"{grp}_*.xml")) if SAMPLE_XML_DIR.exists() else []
        if not samples:
            missing.append(f"data/pilot/bilibili_danmaku_xml_sample/{grp}_*.xml")
    if missing:
        print("VERIFY FAILED — missing deliverables:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}", file=sys.stderr)
        return 1

    for grp in ("A", "B", "C"):
        with (CLEAN_DIR / f"bilibili_videos_{grp}.csv").open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == VIDEO_FIELDS, f"Bad header in bilibili_videos_{grp}.csv"
            for r in reader:
                assert r["person_id"] in GROUPS[grp], f"{r['person_id']} not in group {grp}"
                assert matches_person(r["person_id"], r["title"]), f"Title mismatch: {r['bvid']}"
                for v in r.values():
                    assert not v.startswith(("=", "+", "-", "@")), f"Formula prefix in {r['bvid']}"
                bvid_to_groups[r["bvid"]].append(f"{grp}:{r['person_id']}")
                total_videos += 1

        cov_total = 0
        with (CLEAN_DIR / f"bilibili_danmaku_coverage_{grp}.csv").open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == COV_FIELDS
            for r in reader:
                if r["fetched_xml_danmaku"]:
                    cov_total += int(r["fetched_xml_danmaku"])
        gz_total = 0
        with gzip.open(CLEAN_DIR / f"bilibili_danmaku_{grp}.csv.gz", "rt", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == DM_FIELDS and "user_crc32" not in reader.fieldnames
            for r in reader:
                for v in r.values():
                    assert not v.startswith(("=", "+", "-", "@")), f"Formula prefix in danmaku {r['bvid']}"
                gz_total += 1
        assert gz_total == cov_total, f"Group {grp}: gz_total={gz_total} != cov_total={cov_total}"
        total_dm += gz_total

        for p in sorted(SAMPLE_XML_DIR.glob(f"{grp}_*.xml")):
            root = ET.fromstring(p.read_text(encoding="utf-8"))
            assert root.tag == "i"
            for d in root.findall("d"):
                parts = d.attrib.get("p", "").split(",")
                assert len(parts) >= 8 and parts[6] == "REDACTED", f"Unredacted hash in {p}"

    cross_dups = {bv: owners for bv, owners in bvid_to_groups.items() if len(owners) > 1}
    print(
        f"VERIFY OK: groups=A,B,C | total_video_rows={total_videos:,} (unique_bvid={len(bvid_to_groups):,}, "
        f"cross_group_shared_bvid={len(cross_dups)}) | total_danmaku={total_dm:,}"
    )
    if cross_dups:
        print(
            "NOTE: Cross-group shared BV IDs detected (videos mentioning multiple figures). "
            "Deduplicate by bvid or assign shared BV IDs to a single fold before modeling."
        )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Harvest Bilibili public danmaku XML for expanded videos.")
    parser.add_argument("--group", choices=["A", "B", "C"], help="Assigned member group (conflict-free input/output files)")
    parser.add_argument("--people", help="Comma-separated person_ids (default: all in input video table)")
    parser.add_argument("--workers", type=int, default=1, help="Concurrent HTTP workers (default: 1 for polite pacing)")
    parser.add_argument("--delay", type=float, default=1.0, help="Polite per-worker delay seconds (default: 1.0)")
    parser.add_argument("--per-person-top", type=int, default=15, help="Stratified cap: top-K videos per person (default: 15; 0 = all)")
    parser.add_argument("--max-videos", type=int, default=0, help="Optional global cap on videos to fetch (0 = all)")
    parser.add_argument("--parse-only", action="store_true", help="Skip HTTP fetch; rebuild clean tables from cached XMLs")
    parser.add_argument("--verify-abc", action="store_true", help="Strict D-stage check requiring all A/B/C deliverables")
    args = parser.parse_args()

    if args.verify_abc:
        sys.exit(verify_all_abc_deliverables())

    suffix = f"_{args.group}" if args.group else ""
    videos_csv = CLEAN_DIR / (f"bilibili_videos_{args.group}.csv" if args.group else "bilibili_videos_expanded.csv")
    if not videos_csv.exists():
        hint = f"--group {args.group}" if args.group else ""
        print(
            f"ERROR: Missing input video table {videos_csv}.\n"
            f"Please run `python3 scripts/expand_bilibili_videos.py {hint}` first.",
            file=sys.stderr,
        )
        sys.exit(1)

    clean_dm_gz = CLEAN_DIR / f"bilibili_danmaku{suffix}.csv.gz"
    clean_cov_csv = CLEAN_DIR / f"bilibili_danmaku_coverage{suffix}.csv"
    clean_sum_csv = CLEAN_DIR / f"bilibili_danmaku_summary{suffix}.csv"
    sample_prefix = f"{args.group}_" if args.group else ""
    sample_limit = 4 if args.group else 10

    people_filter = {p.strip() for p in args.people.split(",") if p.strip()} if args.people else None
    videos = load_videos(videos_csv, people_filter)
    all_dm_positive = [v for v in videos if int(v.get("danmaku") or 0) > 0]
    all_dm_positive.sort(key=lambda r: int(r.get("danmaku") or 0), reverse=True)
    all_dm_candidates = [v for v in all_dm_positive if v.get("cid")]
    candidates = list(all_dm_candidates)

    if args.per_person_top > 0:
        by_pid: dict[str, list[dict]] = defaultdict(list)
        for v in candidates:
            by_pid[v["person_id"]].append(v)
        # Prioritize persons with fewest valid cached XMLs first so all figures get balanced coverage
        selected_bvids: set[str] = set()
        fetch_plan: list[dict] = []
        pid_order = sorted(
            by_pid.keys(),
            key=lambda pid: sum(
                1 for v in by_pid[pid]
                if is_cached_xml_valid(RAW_XML_DIR / pid / f"{v['bvid']}_{v['cid']}.xml")
            ),
        )
        for pid in pid_order:
            for v in by_pid[pid][: args.per_person_top]:
                selected_bvids.add(v["bvid"])
                fetch_plan.append(v)
        # Always retain all already-cached valid XMLs in candidates for clean parsing
        for v in candidates:
            out_path = RAW_XML_DIR / v["person_id"] / f"{v['bvid']}_{v['cid']}.xml"
            if is_cached_xml_valid(out_path) and v["bvid"] not in selected_bvids:
                selected_bvids.add(v["bvid"])
                fetch_plan.append(v)
        candidates = fetch_plan

    if args.max_videos > 0:
        candidates = candidates[:args.max_videos]

    print(
        f"Loaded {len(videos)} videos; {len(candidates)} selected with cid & danmaku>0 "
        f"(reported sum={sum(int(v.get('danmaku') or 0) for v in candidates):,})",
        flush=True,
    )

    status_by_bvid: dict[str, str] = {}

    if not args.parse_only:
        to_fetch = []
        cached_count = 0
        for v in candidates:
            out_path = RAW_XML_DIR / v["person_id"] / f"{v['bvid']}_{v['cid']}.xml"
            if is_cached_xml_valid(out_path):
                status_by_bvid[v["bvid"]] = "cached"
                cached_count += 1
            else:
                to_fetch.append((v, out_path))
        print(f"XML cache hits: {cached_count}, to fetch: {len(to_fetch)}", flush=True)

        done_count = 0
        ok_count = 0
        err_count = 0
        consec_throttle = 0
        stop_event = threading.Event()
        state_lock = threading.Lock()
        t0 = time.monotonic()

        if args.workers <= 1:
            for v, out_path in to_fetch:
                xml_text, st = fetch_xml(v["cid"], retries=2)
                status_by_bvid[v["bvid"]] = st
                done_count += 1
                if xml_text is not None:
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = out_path.with_suffix(".xml.part")
                    tmp.write_text(xml_text, encoding="utf-8")
                    tmp.replace(out_path)
                    ok_count += 1
                    consec_throttle = 0
                else:
                    err_count += 1
                    if st in ("http_412", "http_429"):
                        consec_throttle += 1
                        if consec_throttle >= 3:
                            print(
                                f"  Circuit-breaker triggered after {consec_throttle} consecutive rate-limit responses "
                                f"({st}) at {done_count}/{len(to_fetch)}; stopping politely.",
                                flush=True,
                            )
                            break
                    else:
                        consec_throttle = 0
                if done_count % 25 == 0 or done_count == len(to_fetch):
                    elapsed = time.monotonic() - t0
                    rate = done_count / max(elapsed, 0.1)
                    print(
                        f"  Fetched {done_count}/{len(to_fetch)} "
                        f"(ok={ok_count}, err={err_count}, {rate:.2f} req/s, {elapsed:.0f}s)",
                        flush=True,
                    )
                time.sleep(args.delay)
        else:
            def _worker(item: tuple[dict, Path]) -> tuple[str, str]:
                v, out_path = item
                if stop_event.is_set():
                    return v["bvid"], "aborted_circuit_breaker"
                xml_text, st = fetch_xml(v["cid"], retries=2)
                if xml_text is not None:
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = out_path.with_suffix(".xml.part")
                    tmp.write_text(xml_text, encoding="utf-8")
                    tmp.replace(out_path)
                time.sleep(args.delay)
                return v["bvid"], st

            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
                pending: set[concurrent.futures.Future] = set()
                it = iter(to_fetch)
                while True:
                    while len(pending) < args.workers * 2 and not stop_event.is_set():
                        try:
                            pending.add(ex.submit(_worker, next(it)))
                        except StopIteration:
                            break
                    if not pending:
                        break
                    done_futs, pending = concurrent.futures.wait(
                        pending, return_when=concurrent.futures.FIRST_COMPLETED
                    )
                    for fut in done_futs:
                        bvid, st = fut.result()
                        status_by_bvid[bvid] = st
                        with state_lock:
                            done_count += 1
                            if st == "ok":
                                ok_count += 1
                                consec_throttle = 0
                            elif st in ("http_412", "http_429"):
                                err_count += 1
                                consec_throttle += 1
                                if consec_throttle >= 3 and not stop_event.is_set():
                                    stop_event.set()
                                    print(
                                        f"  Circuit-breaker triggered after {consec_throttle} consecutive rate-limit "
                                        f"responses ({st}); stopping scheduling politely.",
                                        flush=True,
                                    )
                            else:
                                if st != "aborted_circuit_breaker":
                                    err_count += 1
                                    consec_throttle = 0
                        if done_count % 50 == 0 or done_count == len(to_fetch):
                            elapsed = time.monotonic() - t0
                            rate = done_count / max(elapsed, 0.1)
                            print(
                                f"  Fetched {done_count}/{len(to_fetch)} "
                                f"(ok={ok_count}, err={err_count}, {rate:.1f} req/s, {elapsed:.0f}s)",
                                flush=True,
                            )

    # Parse all available XML files into clean gzip CSV + coverage + summary
    print("Parsing XML files into clean datasets...", flush=True)
    cov_rows: list[dict] = []
    person_stats: dict[str, dict] = defaultdict(lambda: {
        "name_zh": "",
        "videos_total": 0,
        "videos_with_danmaku_gt0": 0,
        "videos_xml_ok": 0,
        "total_reported_danmaku": 0,
        "total_fetched_danmaku": 0,
        "min_send_date": "",
        "max_send_date": "",
    })

    for v in videos:
        ps = person_stats[v["person_id"]]
        ps["name_zh"] = v["name_zh"]
        ps["videos_total"] += 1
        dm_rep = int(v.get("danmaku") or 0)
        if dm_rep > 0:
            ps["videos_with_danmaku_gt0"] += 1
            ps["total_reported_danmaku"] += dm_rep

    total_danmaku_rows = 0
    sample_candidates: list[tuple[int, str, Path]] = []

    clean_dm_gz.parent.mkdir(parents=True, exist_ok=True)
    tmp_gz = clean_dm_gz.with_suffix(".gz.part")
    with gzip.open(tmp_gz, "wt", encoding="utf-8", newline="") as gz_f:
        dm_writer = csv.DictWriter(gz_f, fieldnames=DM_FIELDS)
        dm_writer.writeheader()

        for v in all_dm_positive:
            pid = v["person_id"]
            bvid = v["bvid"]
            cid = v.get("cid", "")
            if not cid:
                cov_rows.append({
                    "person_id": pid,
                    "name_zh": v["name_zh"],
                    "bvid": bvid,
                    "cid": "",
                    "publish_date": v["publish_date"],
                    "reported_danmaku": v["danmaku"],
                    "fetched_xml_danmaku": "",
                    "min_send_date": "",
                    "max_send_date": "",
                    "xml_bytes": "",
                    "status": "missing_cid",
                })
                continue
            xml_path = RAW_XML_DIR / pid / f"{bvid}_{cid}.xml"
            if not is_cached_xml_valid(xml_path):
                cov_rows.append({
                    "person_id": pid,
                    "name_zh": v["name_zh"],
                    "bvid": bvid,
                    "cid": cid,
                    "publish_date": v["publish_date"],
                    "reported_danmaku": v["danmaku"],
                    "fetched_xml_danmaku": "",
                    "min_send_date": "",
                    "max_send_date": "",
                    "xml_bytes": "",
                    "status": status_by_bvid.get(bvid, "not_sampled"),
                })
                continue

            try:
                parsed = parse_xml_file(xml_path, pid, bvid, cid)
            except Exception:
                cov_rows.append({
                    "person_id": pid,
                    "name_zh": v["name_zh"],
                    "bvid": bvid,
                    "cid": cid,
                    "publish_date": v["publish_date"],
                    "reported_danmaku": v["danmaku"],
                    "fetched_xml_danmaku": "",
                    "min_send_date": "",
                    "max_send_date": "",
                    "xml_bytes": str(xml_path.stat().st_size),
                    "status": "parse_error",
                })
                continue

            for r in parsed:
                dm_writer.writerow(r)
            n = len(parsed)
            total_danmaku_rows += n
            min_d = min((r["send_date"] for r in parsed), default="")
            max_d = max((r["send_date"] for r in parsed), default="")

            ps = person_stats[pid]
            ps["videos_xml_ok"] += 1
            ps["total_fetched_danmaku"] += n
            if min_d and (not ps["min_send_date"] or min_d < ps["min_send_date"]):
                ps["min_send_date"] = min_d
            if max_d and (not ps["max_send_date"] or max_d > ps["max_send_date"]):
                ps["max_send_date"] = max_d

            if n >= 50:
                sample_candidates.append((n, pid, xml_path))

            cov_rows.append({
                "person_id": pid,
                "name_zh": v["name_zh"],
                "bvid": bvid,
                "cid": cid,
                "publish_date": v["publish_date"],
                "reported_danmaku": v["danmaku"],
                "fetched_xml_danmaku": str(n),
                "min_send_date": min_d,
                "max_send_date": max_d,
                "xml_bytes": str(xml_path.stat().st_size),
                "status": "ok",
            })

    tmp_gz.replace(clean_dm_gz)

    with clean_cov_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COV_FIELDS)
        w.writeheader()
        w.writerows(cov_rows)

    sum_rows = []
    for pid in sorted(person_stats.keys()):
        ps = person_stats[pid]
        sum_rows.append({"person_id": pid, **ps})
    with clean_sum_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SUM_FIELDS)
        w.writeheader()
        w.writerows(sum_rows)

    # Save privacy-redacted sample XMLs across distinct figures in data/pilot/
    SAMPLE_XML_DIR.mkdir(parents=True, exist_ok=True)
    for old_f in SAMPLE_XML_DIR.glob(f"{sample_prefix}*.xml"):
        if not sample_prefix and old_f.name[:2] in ("A_", "B_", "C_"):
            continue
        old_f.unlink()
    seen_sample_pids: set[str] = set()
    sample_candidates.sort(key=lambda x: x[0], reverse=True)
    saved_samples = 0
    for n, pid, xml_path in sample_candidates:
        if pid in seen_sample_pids:
            continue
        seen_sample_pids.add(pid)
        raw_text = xml_path.read_text(encoding="utf-8", errors="replace")
        redacted = redact_xml_user_hash(raw_text)
        (SAMPLE_XML_DIR / f"{sample_prefix}{pid}_{xml_path.name}").write_text(redacted, encoding="utf-8")
        saved_samples += 1
        if saved_samples >= sample_limit:
            break

    gz_mb = clean_dm_gz.stat().st_size / (1024 * 1024)
    print(
        f"DONE: total_danmaku={total_danmaku_rows:,} across {sum(1 for r in cov_rows if r['status']=='ok')} XMLs "
        f"| {clean_dm_gz.name}={gz_mb:.2f} MB | {saved_samples} redacted XML samples saved",
        flush=True,
    )


if __name__ == "__main__":
    main()
