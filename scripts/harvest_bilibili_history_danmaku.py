"""Harvest longitudinal historical Bilibili danmaku snapshots (Protobuf) for landmark videos.

Intended strictly for low-frequency, personal-account academic sampling of a small set
of landmark videos (3-5 videos per group across key annual dates, ~15-25 requests total).

Endpoints used:
- https://api.bilibili.com/x/web-interface/view?bvid={bvid}           (public metadata -> cid)
- https://api.bilibili.com/x/v2/dm/web/history/seg.so?type=1&oid={cid}&date={YYYY-MM-DD}

Security & Privacy:
- Reads personal `BILI_SESSDATA` ONLY from environment variable (never CLI flags, never saved).
- Rejects HTTP redirects on authenticated requests so cookies can never leak cross-origin.
- Pure-Python Protobuf wire decoder for `DmSegMobileReply` / `DanmakuElem`.
- Intentionally discards field 6 (`midHash` / sender UID hash) before writing clean CSV.
- Raw `.so` files stay in gitignored `data/raw/bilibili_history_dm/`.
- Single-threaded polite pacing (min delay=1.5s, default=2.5s) across all endpoints,
  stopping immediately on HTTP 412/429 or `-101` (expired login).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from expand_bilibili_videos import GROUPS

RAW_HIST_DIR = ROOT / "data" / "raw" / "bilibili_history_dm"
CLEAN_DIR = ROOT / "data" / "clean"
DEFAULT_TARGETS_DIR = ROOT / "docs" / "expansion_tasks" / "templates"

TZ = timezone(timedelta(hours=8))
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
BVID_RE = re.compile(r"^BV[0-9A-Za-z]{10}$")

HIST_DM_FIELDS = [
    "person_id",
    "bvid",
    "cid",
    "snapshot_date",
    "dmid",
    "send_ts",
    "send_date",
    "play_sec",
    "mode",
    "font_size",
    "color",
    "pool",
    "weight",
    "text",
]

HIST_COV_FIELDS = [
    "person_id",
    "bvid",
    "cid",
    "snapshot_date",
    "fetched_danmaku",
    "min_send_date",
    "max_send_date",
    "raw_bytes",
    "status",
    "rationale",
]


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects on authenticated requests to guarantee Cookie never leaves origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, f"Redirect blocked ({msg})", headers, fp)


_AUTH_OPENER = urllib.request.build_opener(_NoRedirectHandler())


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    s = re.sub(r"[\r\n\t\x00-\x08\x0b\x0c\x0e-\x1f]+", " ", text).strip()
    if s.startswith(("=", "+", "-", "@")):
        s = "'" + s
    return s


def _to_signed32(val: int) -> int:
    val &= 0xFFFFFFFF
    return val - 0x100000000 if val >= 0x80000000 else val


def _to_signed64(val: int) -> int:
    val &= 0xFFFFFFFFFFFFFFFF
    return val - 0x10000000000000000 if val >= 0x8000000000000000 else val


def _read_varint(buf: bytes, pos: int) -> tuple[int, int]:
    result = 0
    shift = 0
    count = 0
    while pos < len(buf):
        b = buf[pos]
        pos += 1
        count += 1
        if count == 10 and b > 1:
            raise ValueError("Malformed protobuf varint (>64 bits)")
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, pos
        shift += 7
        if count >= 10:
            raise ValueError("Malformed protobuf varint (>10 bytes)")
    raise ValueError("Truncated protobuf varint")


def _skip_field(buf: bytes, pos: int, wire_type: int) -> int:
    if wire_type == 0:  # varint
        _, pos = _read_varint(buf, pos)
        return pos
    if wire_type == 1:  # 64-bit
        if pos + 8 > len(buf):
            raise ValueError("Truncated 64-bit field")
        return pos + 8
    if wire_type == 2:  # length-delimited
        length, pos = _read_varint(buf, pos)
        if pos + length > len(buf):
            raise ValueError("Truncated length-delimited field")
        return pos + length
    if wire_type == 5:  # 32-bit
        if pos + 4 > len(buf):
            raise ValueError("Truncated 32-bit field")
        return pos + 4
    raise ValueError(f"Unsupported protobuf wire type: {wire_type}")


def classify_json_error(raw: bytes) -> str | None:
    trimmed = raw.lstrip()
    if not trimmed.startswith(b"{"):
        return None
    try:
        err = json.loads(trimmed.decode("utf-8", errors="replace"))
        if isinstance(err, dict) and "code" in err:
            return f"api_code_{err.get('code')}"
    except json.JSONDecodeError:
        return None
    return None


def decode_danmaku_elem(buf: bytes) -> dict:
    """Decode a single `DanmakuElem` message, intentionally discarding field 6 (`midHash`)."""
    pos = 0
    end = len(buf)
    elem = {
        "id": 0,
        "idStr": "",
        "progress": 0,
        "mode": 0,
        "fontsize": 0,
        "color": 0,
        "content": "",
        "ctime": 0,
        "weight": 0,
        "pool": 0,
    }
    while pos < end:
        tag, pos = _read_varint(buf, pos)
        field_num = tag >> 3
        wire_type = tag & 0x07
        if field_num <= 0:
            raise ValueError("Invalid protobuf field number 0")
        if field_num == 1 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["id"] = _to_signed64(v)
        elif field_num == 2 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["progress"] = _to_signed32(v)
        elif field_num == 3 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["mode"] = _to_signed32(v)
        elif field_num == 4 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["fontsize"] = _to_signed32(v)
        elif field_num == 5 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["color"] = v & 0xFFFFFFFF
        elif field_num == 6 and wire_type == 2:
            # midHash (sender UID hash) -> intentionally skipped for privacy!
            pos = _skip_field(buf, pos, wire_type)
        elif field_num == 7 and wire_type == 2:
            length, pos = _read_varint(buf, pos)
            if pos + length > end:
                raise ValueError("Truncated content string")
            elem["content"] = buf[pos : pos + length].decode("utf-8", errors="replace")
            pos += length
        elif field_num == 8 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["ctime"] = _to_signed64(v)
        elif field_num == 9 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["weight"] = _to_signed32(v)
        elif field_num == 10 and wire_type == 2:
            # action metadata -> intentionally skipped
            pos = _skip_field(buf, pos, wire_type)
        elif field_num == 11 and wire_type == 0:
            v, pos = _read_varint(buf, pos)
            elem["pool"] = _to_signed32(v)
        elif field_num == 12 and wire_type == 2:
            length, pos = _read_varint(buf, pos)
            if pos + length > end:
                raise ValueError("Truncated idStr")
            elem["idStr"] = buf[pos : pos + length].decode("utf-8", errors="replace")
            pos += length
        else:
            pos = _skip_field(buf, pos, wire_type)
    return elem


def decode_dm_seg_reply(raw: bytes) -> tuple[list[dict], int]:
    """Decode `DmSegMobileReply` -> (elems, state). Raises RuntimeError on JSON API error."""
    json_err = classify_json_error(raw)
    if json_err:
        raise RuntimeError(json_err)
    pos = 0
    end = len(raw)
    elems: list[dict] = []
    state = 0
    while pos < end:
        tag, pos = _read_varint(raw, pos)
        field_num = tag >> 3
        wire_type = tag & 0x07
        if field_num <= 0:
            raise ValueError("Invalid protobuf field number 0 in DmSegMobileReply")
        if field_num == 1 and wire_type == 2:
            length, pos = _read_varint(raw, pos)
            if pos + length > end:
                raise ValueError("Truncated DanmakuElem message")
            elems.append(decode_danmaku_elem(raw[pos : pos + length]))
            pos += length
        elif field_num == 2 and wire_type == 0:
            v, pos = _read_varint(raw, pos)
            state = _to_signed32(v)
        else:
            pos = _skip_field(raw, pos, wire_type)
    return elems, state


def parse_so_bytes(
    raw: bytes,
    person_id: str,
    bvid: str,
    cid: str,
    snapshot_date: str,
) -> tuple[list[dict], int]:
    elems, state = decode_dm_seg_reply(raw)
    rows: list[dict] = []
    seen_dmid: set[str] = set()
    for e in elems:
        text = clean_text(e["content"])
        if not text:
            continue
        id_str = e["idStr"].strip()
        if id_str.isascii() and id_str.isdigit():
            dmid = id_str
        elif e["id"] > 0:
            dmid = str(e["id"])
        else:
            continue
        if dmid == "0" or dmid in seen_dmid:
            continue
        ctime = int(e["ctime"])
        if ctime <= 0:
            continue
        try:
            send_date = datetime.fromtimestamp(ctime, TZ).date().isoformat()
        except Exception:
            continue
        seen_dmid.add(dmid)
        play_sec = f"{max(0, int(e['progress'])) / 1000.0:.3f}"
        rows.append({
            "person_id": person_id,
            "bvid": bvid,
            "cid": cid,
            "snapshot_date": snapshot_date,
            "dmid": dmid,
            "send_ts": str(ctime),
            "send_date": send_date,
            "play_sec": play_sec,
            "mode": str(max(0, int(e["mode"]))),
            "font_size": str(max(0, int(e["fontsize"]))),
            "color": str(max(0, int(e["color"]))),
            "pool": str(max(0, int(e["pool"]))),
            "weight": str(max(0, int(e["weight"]))),
            "text": text,
        })
    return rows, state


def resolve_cid(bvid: str) -> tuple[str | None, str]:
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={urllib.parse.quote(bvid)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
        if data.get("code") == 0 and data.get("data", {}).get("cid"):
            cid = str(data["data"]["cid"])
            if cid.isascii() and cid.isdigit():
                return cid, "ok"
        return None, f"api_code_{data.get('code', 'unknown')}"
    except urllib.error.HTTPError as e:
        return None, f"http_{e.code}"
    except Exception:
        return None, "network_error"


def fetch_history_seg(cid: str, snap_date: str, sessdata: str) -> tuple[bytes | None, str]:
    q = urllib.parse.urlencode({"type": 1, "oid": cid, "date": snap_date})
    url = f"https://api.bilibili.com/x/v2/dm/web/history/seg.so?{q}"
    headers = {
        "User-Agent": UA,
        "Referer": "https://www.bilibili.com/",
        "Cookie": f"SESSDATA={sessdata}",
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with _AUTH_OPENER.open(req, timeout=20) as resp:
            raw = resp.read()
        json_err = classify_json_error(raw)
        if json_err:
            return None, json_err
        decode_dm_seg_reply(raw)
        return raw, "ok"
    except urllib.error.HTTPError as e:
        return None, f"http_{e.code}"
    except Exception:
        return None, "fetch_or_decode_error"


def recover_cached_cid(group: str, pid: str, bvid: str) -> str:
    pid_dir = RAW_HIST_DIR / group / pid
    if not pid_dir.exists():
        return ""
    cids = set()
    prefix = f"{bvid}_"
    for p in pid_dir.glob(f"{prefix}*.so"):
        parts = p.stem.split("_")
        if len(parts) >= 3 and parts[0] == bvid and parts[1].isascii() and parts[1].isdigit():
            cids.add(parts[1])
    return next(iter(cids)) if len(cids) == 1 else ""


def load_targets(targets_csv: Path, group: str) -> list[dict]:
    if not targets_csv.exists():
        print(f"ERROR: Missing targets file {targets_csv}", file=sys.stderr)
        sys.exit(1)
    allowed = set(GROUPS[group])
    targets: list[dict] = []
    with targets_csv.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            pid = (row.get("person_id") or "").strip()
            bvid = (row.get("bvid") or "").strip()
            if not pid or not bvid or bvid.startswith("BV_REPLACE"):
                continue
            if pid not in allowed:
                raise ValueError(f"person_id {pid!r} is not in group {group} ({targets_csv})")
            if not BVID_RE.match(bvid):
                raise ValueError(f"Invalid bvid in {targets_csv}: {bvid}")
            cid = (row.get("cid") or "").strip()
            if cid and not (cid.isascii() and cid.isdigit()):
                raise ValueError(f"Invalid numeric cid in {targets_csv}: {cid}")
            dates = [d.strip() for d in (row.get("snapshot_dates") or "").split("|") if d.strip()]
            for d in dates:
                date.fromisoformat(d)
            targets.append({
                "person_id": pid,
                "bvid": bvid,
                "cid": cid,
                "dates": dates,
                "rationale": clean_text(row.get("rationale", "")),
            })
    return targets


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Low-frequency longitudinal Bilibili historical danmaku fetcher (Protobuf)."
    )
    parser.add_argument("--group", choices=["A", "B"], required=True, help="Assigned group (A or B)")
    parser.add_argument(
        "--targets-csv",
        type=Path,
        help="CSV listing landmark videos & snapshot_dates (default: docs/expansion_tasks/templates/history_targets_<group>.csv)",
    )
    parser.add_argument("--delay", type=float, default=2.5, help="Polite delay seconds between requests (min 1.5, default 2.5)")
    parser.add_argument("--parse-only", action="store_true", help="Skip HTTP fetch; parse cached local .so files only")
    args = parser.parse_args()

    delay = max(1.5, args.delay)
    targets_csv = args.targets_csv or (DEFAULT_TARGETS_DIR / f"history_targets_{args.group}.csv")
    targets = load_targets(targets_csv, args.group)
    if not targets:
        print(
            f"No active BV targets found in {targets_csv}. "
            "Replace placeholder BV_REPLACE_* rows with real landmark BV IDs first.",
            file=sys.stderr,
        )
        sys.exit(1)

    sessdata = os.environ.get("BILI_SESSDATA", "").strip()
    if not args.parse_only and not sessdata:
        print(
            "ERROR: Environment variable BILI_SESSDATA is not set.\n"
            "Set it silently in your local shell session (never commit to Git):\n"
            "  read -rs -p 'BILI_SESSDATA: ' BILI_SESSDATA && echo && export BILI_SESSDATA",
            file=sys.stderr,
        )
        sys.exit(1)

    cid_cache: dict[str, str] = {}
    cov_rows: list[dict] = []
    all_dm_rows: list[dict] = []
    aborted = False

    for t in targets:
        pid = t["person_id"]
        bvid = t["bvid"]
        cid = t["cid"] or cid_cache.get(bvid, "") or recover_cached_cid(args.group, pid, bvid)
        if not cid and not args.parse_only and not aborted:
            resolved, cid_st = resolve_cid(bvid)
            time.sleep(delay)
            if cid_st in ("http_412", "http_429"):
                print(f"Stopping politely due to {cid_st} while resolving {bvid}.", file=sys.stderr)
                aborted = True
            elif resolved:
                cid = resolved
        if cid:
            cid_cache[bvid] = cid

        for snap_date in t["dates"]:
            if not cid:
                cov_rows.append({
                    "person_id": pid,
                    "bvid": bvid,
                    "cid": "",
                    "snapshot_date": snap_date,
                    "fetched_danmaku": "",
                    "min_send_date": "",
                    "max_send_date": "",
                    "raw_bytes": "",
                    "status": "missing_cid",
                    "rationale": t["rationale"],
                })
                continue

            so_path = RAW_HIST_DIR / args.group / pid / f"{bvid}_{cid}_{snap_date}.so"
            if not so_path.exists():
                if args.parse_only or aborted:
                    cov_rows.append({
                        "person_id": pid,
                        "bvid": bvid,
                        "cid": cid,
                        "snapshot_date": snap_date,
                        "fetched_danmaku": "",
                        "min_send_date": "",
                        "max_send_date": "",
                        "raw_bytes": "",
                        "status": "not_fetched",
                        "rationale": t["rationale"],
                    })
                    continue

                raw, status = fetch_history_seg(cid, snap_date, sessdata)
                time.sleep(delay)
                if raw is None:
                    cov_rows.append({
                        "person_id": pid,
                        "bvid": bvid,
                        "cid": cid,
                        "snapshot_date": snap_date,
                        "fetched_danmaku": "",
                        "min_send_date": "",
                        "max_send_date": "",
                        "raw_bytes": "",
                        "status": status,
                        "rationale": t["rationale"],
                    })
                    if status in ("http_412", "http_429", "api_code_-101"):
                        print(f"Stopping politely due to {status}.", file=sys.stderr)
                        aborted = True
                    continue
                so_path.parent.mkdir(parents=True, exist_ok=True)
                tmp = so_path.with_suffix(".so.part")
                tmp.write_bytes(raw)
                tmp.replace(so_path)

            try:
                raw_bytes = so_path.read_bytes()
                parsed, reply_state = parse_so_bytes(raw_bytes, pid, bvid, cid, snap_date)
            except Exception:
                cov_rows.append({
                    "person_id": pid,
                    "bvid": bvid,
                    "cid": cid,
                    "snapshot_date": snap_date,
                    "fetched_danmaku": "",
                    "min_send_date": "",
                    "max_send_date": "",
                    "raw_bytes": str(so_path.stat().st_size),
                    "status": "decode_error",
                    "rationale": t["rationale"],
                })
                continue

            all_dm_rows.extend(parsed)
            min_d = min((r["send_date"] for r in parsed), default="")
            max_d = max((r["send_date"] for r in parsed), default="")
            snap_status = "danmaku_closed" if (reply_state == 1 and not parsed) else "ok"
            cov_rows.append({
                "person_id": pid,
                "bvid": bvid,
                "cid": cid,
                "snapshot_date": snap_date,
                "fetched_danmaku": str(len(parsed)),
                "min_send_date": min_d,
                "max_send_date": max_d,
                "raw_bytes": str(len(raw_bytes)),
                "status": snap_status,
                "rationale": t["rationale"],
            })

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    out_gz = CLEAN_DIR / f"bilibili_history_danmaku_{args.group}.csv.gz"
    out_cov = CLEAN_DIR / f"bilibili_history_coverage_{args.group}.csv"

    tmp_gz = out_gz.with_suffix(".gz.part")
    with gzip.open(tmp_gz, "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HIST_DM_FIELDS)
        w.writeheader()
        w.writerows(all_dm_rows)
    tmp_gz.replace(out_gz)

    with out_cov.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HIST_COV_FIELDS)
        w.writeheader()
        w.writerows(cov_rows)

    print(
        f"DONE group={args.group}: {len(all_dm_rows):,} historical danmaku across "
        f"{sum(1 for r in cov_rows if r['status']=='ok')} snapshots -> {out_gz.name}",
        flush=True,
    )


if __name__ == "__main__":
    main()
