#!/usr/bin/env python3
"""
merge_sd_logs.py - combine LoRanger V2 microSD session logs into one file per channel.

The tracker writes one directory per power-on under /log/<session>/, each holding
up to seven CSV channels (power, tx, rx, events, battery, gps, accel). This script
walks every session, orders them, and writes one combined CSV per channel with two
columns added at the front:

    session   the session directory name the row came from
    row       1-based row number within that session's file

Usage:
    python merge_sd_logs.py E:\\                 (card root; finds E:\\log)
    python merge_sd_logs.py E:\\log -o merged
    python merge_sd_logs.py C:\\cardcopy\\log -o merged --order name

Output defaults to ./merged next to where you run it. Standard library only.

Log format reference: LoRa_FieldOps_APRS_Tracker/docs/reference/v2-sd-logging.md
"""

import argparse
import csv
import os
import re
import sys

CHANNELS = ["power", "tx", "rx", "events", "battery", "gps", "accel"]
SESSION_RE = re.compile(r"^(\d{8}-\d{6}|boot-\d+)$")


def find_log_dir(path):
    """Accept the card root, the /log dir, or a single session dir's parent."""
    if os.path.isdir(os.path.join(path, "log")):
        return os.path.join(path, "log")
    return path


def list_sessions(log_dir):
    out = []
    for name in os.listdir(log_dir):
        full = os.path.join(log_dir, name)
        if os.path.isdir(full) and SESSION_RE.match(name):
            out.append(name)
    return out


def first_utc(session_path):
    """Earliest non-empty utc value across the session's files, or None."""
    best = None
    for ch in CHANNELS:
        fp = os.path.join(session_path, ch + ".csv")
        if not os.path.isfile(fp):
            continue
        with open(fp, newline="", encoding="utf-8", errors="replace") as f:
            for row in csv.DictReader(f):
                u = (row.get("utc") or "").strip()
                if u:
                    if best is None or u < best:
                        best = u
                    break  # rows are appended in time order; first one is earliest
    return best


def session_name_key(name):
    """boot-NNNNNN by number, dated sessions by their timestamp text."""
    if name.startswith("boot-"):
        return (0, int(name[5:]), name)
    return (1, 0, name)


def order_sessions(log_dir, sessions, mode):
    if mode == "name":
        return sorted(sessions, key=session_name_key), {}
    # mode == "utc": anchor each session on its earliest GPS time. A dated session
    # name is itself a UTC time, so use that when the files hold no utc at all.
    anchors = {}
    for s in sessions:
        u = first_utc(os.path.join(log_dir, s))
        if u is None and not s.startswith("boot-"):
            d, t = s.split("-")
            u = f"{d[:4]}-{d[4:6]}-{d[6:]}T{t[:2]}:{t[2:4]}:{t[4:]}Z"
        anchors[s] = u
    timed = sorted([s for s in sessions if anchors[s]], key=lambda s: anchors[s])
    untimed = sorted([s for s in sessions if not anchors[s]], key=session_name_key)
    return timed + untimed, anchors


def merge_channel(log_dir, sessions, channel, out_dir):
    """Write <out_dir>/<channel>.csv. Returns (rows, bad_rows, sessions_with_file, header_changes)."""
    columns = []          # union of headers, in first-seen order
    per_session = []      # (session, header, rows)
    bad = 0
    header_sets = set()

    for s in sessions:
        fp = os.path.join(log_dir, s, channel + ".csv")
        if not os.path.isfile(fp) or os.path.getsize(fp) == 0:
            continue
        with open(fp, newline="", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            try:
                header = [h.strip() for h in next(reader)]
            except StopIteration:
                continue
            header_sets.add(tuple(header))
            for h in header:
                if h not in columns:
                    columns.append(h)
            rows = []
            for r in reader:
                if not r or (len(r) == 1 and not r[0].strip()):
                    continue
                if len(r) != len(header):
                    bad += 1          # torn row from a card pull or brown-out
                    continue
                rows.append(r)
        # Every row the firmware finishes ends in a newline. A file that doesn't
        # was cut mid-row (card pull or brown-out), so its last row is incomplete.
        with open(fp, "rb") as fb:
            fb.seek(-1, os.SEEK_END)
            if fb.read(1) not in (b"\n", b"\r") and rows:
                rows.pop()
                bad += 1
        per_session.append((s, header, rows))

    if not per_session:
        return 0, 0, 0, 0

    total = 0
    out_fp = os.path.join(out_dir, channel + ".csv")
    with open(out_fp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        w.writerow(["session", "row"] + columns)
        for s, header, rows in per_session:
            idx = [header.index(c) if c in header else None for c in columns]
            for n, r in enumerate(rows, 1):
                w.writerow([s, n] + [r[i] if i is not None else "" for i in idx])
                total += 1
    return total, bad, len(per_session), len(header_sets) - 1


def main():
    ap = argparse.ArgumentParser(description="Merge LoRanger V2 microSD logs into one CSV per channel.")
    ap.add_argument("source", help="SD card root, its log folder, or a copy of it")
    ap.add_argument("-o", "--out", default="merged", help="output folder (default: ./merged)")
    ap.add_argument("--order", choices=["utc", "name"], default="utc",
                    help="session order: earliest GPS time (default) or folder name")
    args = ap.parse_args()

    log_dir = find_log_dir(args.source)
    if not os.path.isdir(log_dir):
        sys.exit(f"Not a folder: {log_dir}")
    sessions = list_sessions(log_dir)
    if not sessions:
        sys.exit(f"No session folders (boot-NNNNNN or YYYYMMDD-HHMMSS) in {log_dir}")

    ordered, anchors = order_sessions(log_dir, sessions, args.order)
    os.makedirs(args.out, exist_ok=True)

    print(f"Log folder: {log_dir}")
    print(f"Sessions:   {len(ordered)} (order: {args.order})")
    for s in ordered:
        a = anchors.get(s)
        print(f"  {s:<20} {a or '(no GPS time)' if args.order == 'utc' else ''}")
    if args.order == "utc" and any(not anchors[s] for s in ordered):
        print("  Sessions with no GPS time are placed last, in boot-number order.")

    print()
    print(f"{'channel':<9}{'rows':>10}{'sessions':>10}{'torn':>7}")
    for ch in CHANNELS:
        rows, bad, nsess, hchg = merge_channel(log_dir, ordered, ch, args.out)
        if nsess == 0:
            print(f"{ch:<9}{'-':>10}{'-':>10}{'-':>7}")
            continue
        note = f"   header changed between sessions ({hchg + 1} versions); columns merged by name" if hchg else ""
        print(f"{ch:<9}{rows:>10}{nsess:>10}{bad:>7}{note}")

    print(f"\nWrote {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
