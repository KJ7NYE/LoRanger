#!/usr/bin/env python3
"""
sd_log_stats.py - general statistics from merged LoRanger V2 microSD logs.

Run merge_sd_logs.py first, then point this at its output folder:

    python sd_log_stats.py merged
    python sd_log_stats.py merged --top 20 --report merged\\stats.txt

Reports, per channel present:
    overview  sessions, rows per channel, time span, rows with no GPS time
    tx        packet count, beacon interval, packet length, per session
    rx        packets, unique stations, direct vs digipeated, RSSI/SNR, top stations
    power     mode changes, wake causes, timer-wake outcomes
    battery   pack voltage, input/system rails, current, charge used, die temp, states, faults
    gps       fixes, satellites, HDOP, distance, speed, altitude, bounding box
    events    counts by source and event
    accel     samples, duration, magnitude, per activity tag

Standard library only.
"""

import argparse
import csv
import io
import math
import os
import statistics as st
import sys
from collections import Counter, OrderedDict, defaultdict
from datetime import datetime, timezone

CHANNELS = ["power", "tx", "rx", "events", "battery", "gps", "accel"]


# ---------- helpers ----------

def load(folder, ch):
    fp = os.path.join(folder, ch + ".csv")
    if not os.path.isfile(fp):
        return None
    with open(fp, newline="", encoding="utf-8", errors="replace") as f:
        return list(csv.DictReader(f))


def t(u):
    if not u:
        return None
    try:
        return datetime.strptime(u.strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def nums(rows, key):
    return [x for x in (num(r.get(key)) for r in rows) if x is not None]


def summ(vals, fmt="{:.2f}"):
    """min / mean / median / max as a short string."""
    if not vals:
        return "n/a"
    f = lambda x: fmt.format(x)
    return f"min {f(min(vals))}  mean {f(st.mean(vals))}  median {f(st.median(vals))}  max {f(max(vals))}"


def dur(seconds):
    if seconds is None:
        return "n/a"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m:02d}m {s:02d}s" if h else f"{m}m {s:02d}s"


def src_call(packet):
    return packet.split(">", 1)[0].strip() if ">" in packet else ""


def path_of(packet):
    if ">" not in packet or ":" not in packet:
        return ""
    return packet.split(">", 1)[1].split(":", 1)[0]


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def by_session(rows):
    d = OrderedDict()
    for r in rows:
        d.setdefault(r.get("session", ""), []).append(r)
    return d


def intervals(rows):
    """Seconds between consecutive rows that both carry utc, within a session."""
    out = []
    for rs in by_session(rows).values():
        prev = None
        for r in rs:
            cur = t(r.get("utc"))
            if cur and prev:
                d = (cur - prev).total_seconds()
                if d >= 0:
                    out.append(d)
            if cur:
                prev = cur
    return out


# ---------- sections ----------

def overview(data, w):
    w("OVERVIEW")
    sessions = []
    for rows in data.values():
        for r in rows or []:
            s = r.get("session", "")
            if s not in sessions:
                sessions.append(s)
    times = [x for rows in data.values() for x in (t(r.get("utc")) for r in rows or []) if x]
    w(f"  Sessions:  {len(sessions)}")
    if times:
        lo, hi = min(times), max(times)
        w(f"  GPS time:  {lo:%Y-%m-%d %H:%M:%S}Z to {hi:%Y-%m-%d %H:%M:%S}Z  ({dur((hi - lo).total_seconds())})")
    w(f"  {'channel':<9}{'rows':>10}{'no utc':>10}")
    for ch in CHANNELS:
        rows = data.get(ch)
        if rows is None:
            w(f"  {ch:<9}{'-':>10}{'-':>10}")
            continue
        nout = sum(1 for r in rows if not (r.get("utc") or "").strip())
        w(f"  {ch:<9}{len(rows):>10}{nout:>10}")

    w("")
    w(f"  {'session':<20}{'first utc':>22}{'span':>14}{'tx':>7}{'rx':>7}{'gps':>8}{'batt':>7}")
    for s in sessions:
        ts = []
        cnt = {}
        for ch in ("tx", "rx", "gps", "battery"):
            rs = [r for r in data.get(ch) or [] if r.get("session") == s]
            cnt[ch] = len(rs)
        for rows in data.values():
            ts += [x for x in (t(r.get("utc")) for r in rows or [] if r.get("session") == s) if x]
        first = f"{min(ts):%Y-%m-%d %H:%M:%S}" if ts else "(none)"
        span = dur((max(ts) - min(ts)).total_seconds()) if ts else "n/a"
        w(f"  {s:<20}{first:>22}{span:>14}{cnt['tx']:>7}{cnt['rx']:>7}{cnt['gps']:>8}{cnt['battery']:>7}")


def tx_stats(rows, w):
    w("TX")
    w(f"  Packets:            {len(rows)}")
    if not rows:
        return
    calls = Counter(src_call(r.get("packet", "")) for r in rows)
    w(f"  Source calls:       {', '.join(f'{c} ({n})' for c, n in calls.most_common())}")
    lens = [len(r.get("packet", "")) for r in rows]
    w(f"  Packet length (ch): {summ(lens, '{:.0f}')}")
    iv = intervals(rows)
    if iv:
        w(f"  Interval (s):       {summ(iv, '{:.0f}')}")
    kinds = Counter()
    for r in rows:
        p = r.get("packet", "")
        info = p.split(":", 1)[1] if ":" in p else ""
        kinds[info[:1] or "?"] += 1
    names = {"=": "position", "!": "position", "/": "position+time", "@": "position+time",
             ">": "status", ":": "message", "T": "telemetry", ";": "object", "`": "Mic-E", "'": "Mic-E"}
    w(f"  Types:              {', '.join(f'{names.get(k, k)} {n}' for k, n in kinds.most_common())}")


def rx_stats(rows, w, top):
    w("RX")
    w(f"  Packets:            {len(rows)}")
    if not rows:
        return
    calls = Counter(src_call(r.get("packet", "")) for r in rows)
    digi = sum(1 for r in rows if "*" in path_of(r.get("packet", "")))
    w(f"  Unique stations:    {len(calls)}")
    w(f"  Direct / digi'd:    {len(rows) - digi} / {digi}  (digi'd = a path element marked *)")
    w(f"  RSSI (dBm):         {summ(nums(rows, 'rssi'), '{:.1f}')}")
    w(f"  SNR (dB):           {summ(nums(rows, 'snr'), '{:.1f}')}")
    iv = intervals(rows)
    if iv:
        w(f"  Gap between RX (s): {summ(iv, '{:.0f}')}")
    w(f"  Top {top} stations:")
    w(f"    {'call':<14}{'pkts':>6}{'rssi avg':>10}{'rssi max':>10}{'snr avg':>9}{'snr min':>9}")
    per = defaultdict(list)
    for r in rows:
        per[src_call(r.get("packet", ""))].append(r)
    for c, n in calls.most_common(top):
        rs = per[c]
        ri, sn = nums(rs, "rssi"), nums(rs, "snr")
        fmt = lambda v: f"{v:.1f}" if v is not None else "-"
        w(f"    {c:<14}{n:>6}{fmt(st.mean(ri) if ri else None):>10}{fmt(max(ri) if ri else None):>10}"
          f"{fmt(st.mean(sn) if sn else None):>9}{fmt(min(sn) if sn else None):>9}")


def power_stats(rows, w):
    w("POWER")
    w(f"  Rows:               {len(rows)}")
    if not rows:
        return
    for ev in ("mode_change", "wake", "timer_wake_beacon", "timer_wake_cancel"):
        c = Counter(r.get("detail", "") for r in rows if r.get("event") == ev)
        if c:
            w(f"  {ev + ':':<20}{', '.join(f'{k} {n}' for k, n in c.most_common())}")
    other = Counter(r.get("event", "") for r in rows
                    if r.get("event") not in ("mode_change", "wake", "timer_wake_beacon", "timer_wake_cancel"))
    if other:
        w(f"  Other events:       {', '.join(f'{k} {n}' for k, n in other.most_common())}")


def battery_stats(rows, w):
    w("BATTERY")
    w(f"  Rows:               {len(rows)}  (one per minute while awake)")
    if not rows:
        return
    vb = nums(rows, "vbat")
    if vb:
        w(f"  VBAT (V):           first {vb[0]:.2f}  last {vb[-1]:.2f}  change {vb[-1] - vb[0]:+.2f}")
        w(f"                      {summ(vb)}")
    w(f"  VBUS (V):           {summ(nums(rows, 'vbus'))}")
    w(f"  VSYS (V):           {summ(nums(rows, 'vsys'))}")
    ib = nums(rows, "ibat_ma")
    w(f"  IBAT (mA, +chg):    {summ(ib, '{:.0f}')}")

    # Integrate current over the logged minutes. Use millis deltas inside an awake
    # window; a millis reset (deep-sleep wake) or a gap over 10 min counts as 60 s.
    chg = dis = 0.0
    for rs in by_session(rows).values():
        prev_ms = None
        for r in rs:
            i, ms = num(r.get("ibat_ma")), num(r.get("millis"))
            dt = 60.0
            if ms is not None and prev_ms is not None and 0 < ms - prev_ms <= 600000:
                dt = (ms - prev_ms) / 1000.0
            prev_ms = ms
            if i is None:
                continue
            mah = i * dt / 3600.0
            if mah >= 0:
                chg += mah
            else:
                dis += -mah
    w(f"  Charge in / out:    {chg:.0f} mAh / {dis:.0f} mAh  (awake time only; sleep draw is not logged)")
    w(f"  Die temp (C):       {summ(nums(rows, 'tdie_c'), '{:.1f}')}")
    states = Counter(r.get("state", "") for r in rows)
    w(f"  Charger states:     {', '.join(f'{k or (chr(34)*2)} {n}' for k, n in states.most_common())}")
    faults = Counter(r.get("faults", "") for r in rows if (r.get("faults") or "0x00").lower() not in ("0x00", "0", ""))
    w(f"  Fault rows:         {sum(faults.values())}" + (f"  ({', '.join(f'{k} x{n}' for k, n in faults.most_common())})" if faults else ""))
    ts = Counter(r.get("ts", "") for r in rows)
    if len(ts) > 1 or (ts and list(ts)[0] not in ("", "Normal", "normal")):
        w(f"  Thermistor (TS):    {', '.join(f'{k} {n}' for k, n in ts.most_common())}")


def gps_stats(rows, w):
    w("GPS")
    w(f"  Fixes:              {len(rows)}")
    if not rows:
        return
    w(f"  Satellites:         {summ(nums(rows, 'sats'), '{:.0f}')}")
    w(f"  HDOP:               {summ(nums(rows, 'hdop'))}")
    w(f"  Altitude (m):       {summ(nums(rows, 'alt_m'), '{:.1f}')}")
    sp = nums(rows, "speed_kph")
    w(f"  Speed (km/h):       {summ(sp)}")
    moving = sum(1 for s in sp if s >= 2.0)
    w(f"  Fixes moving >=2 km/h: {moving} of {len(sp)}")

    dist = 0.0
    skipped = 0
    for rs in by_session(rows).values():
        prev = None
        for r in rs:
            lat, lon, hd = num(r.get("lat")), num(r.get("lon")), num(r.get("hdop"))
            tt = t(r.get("utc"))
            if lat is None or lon is None or (lat == 0 and lon == 0):
                continue
            if hd is not None and hd > 5:
                skipped += 1
                continue
            if prev:
                d = haversine_m(prev[0], prev[1], lat, lon)
                secs = (tt - prev[2]).total_seconds() if tt and prev[2] else None
                if secs and secs > 0 and d / secs * 3.6 > 300:
                    skipped += 1          # jump faster than 300 km/h: bad fix
                    continue
                if d >= 3.0:              # ignore stationary jitter under 3 m
                    dist += d
            prev = (lat, lon, tt)
    w(f"  Distance:           {dist / 1000:.2f} km  ({skipped} fixes skipped: HDOP > 5 or jump > 300 km/h)")
    lats, lons = nums(rows, "lat"), nums(rows, "lon")
    lats = [x for x in lats if x != 0]
    lons = [x for x in lons if x != 0]
    if lats and lons:
        w(f"  Bounding box:       lat {min(lats):.5f} to {max(lats):.5f}, lon {min(lons):.5f} to {max(lons):.5f}")
    iv = intervals(rows)
    if iv:
        gaps = [x for x in iv if x > 10]
        w(f"  Fix interval (s):   median {st.median(iv):.0f}, gaps over 10 s: {len(gaps)}"
          + (f", longest {dur(max(gaps))}" if gaps else ""))


def events_stats(rows, w):
    w("EVENTS")
    w(f"  Rows:               {len(rows)}")
    c = Counter((r.get("source", ""), r.get("event", "")) for r in rows)
    for (s, e), n in c.most_common():
        w(f"    {s:<8}{e:<20}{n:>6}")


def accel_stats(rows, w):
    w("ACCEL")
    w(f"  Samples:            {len(rows)}")
    if not rows:
        return
    mag = []
    for r in rows:
        x, y, z = num(r.get("x_g")), num(r.get("y_g")), num(r.get("z_g"))
        if None not in (x, y, z):
            mag.append(math.sqrt(x * x + y * y + z * z))
    w(f"  |a| (g):            {summ(mag, '{:.3f}')}")
    if len(mag) > 1:
        w(f"  |a| std dev (g):    {st.pstdev(mag):.3f}")
    # duration from millis inside each awake window
    total_ms = 0
    for rs in by_session(rows).values():
        prev = None
        for r in rs:
            ms = num(r.get("millis"))
            if ms is not None and prev is not None and 0 < ms - prev <= 5000:
                total_ms += ms - prev
            prev = ms
    w(f"  Logged time:        {dur(total_ms / 1000)}")
    per = defaultdict(list)
    for r, m in zip(rows, mag):
        per[r.get("activity", "") or "(none)"].append(m)
    if per:
        w(f"    {'activity':<16}{'samples':>9}{'mean |a|':>10}{'std':>8}")
        for a, ms in sorted(per.items(), key=lambda kv: -len(kv[1])):
            sd = st.pstdev(ms) if len(ms) > 1 else 0.0
            w(f"    {a:<16}{len(ms):>9}{st.mean(ms):>10.3f}{sd:>8.3f}")


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description="Statistics from merged LoRanger V2 microSD logs.")
    ap.add_argument("folder", help="output folder of merge_sd_logs.py")
    ap.add_argument("--top", type=int, default=10, help="stations listed in the RX table (default 10)")
    ap.add_argument("--report", help="also write the report to this text file")
    args = ap.parse_args()

    if not os.path.isdir(args.folder):
        sys.exit(f"Not a folder: {args.folder}")
    data = {ch: load(args.folder, ch) for ch in CHANNELS}
    if all(v is None for v in data.values()):
        sys.exit(f"No merged channel files in {args.folder}. Run merge_sd_logs.py first.")
    if any(rows and "session" not in rows[0] for rows in data.values()):
        sys.exit("These files have no 'session' column. Point this at merge_sd_logs.py output, not a raw session folder.")

    buf = io.StringIO()
    w = lambda s="": print(s, file=buf)

    overview(data, w)
    sections = [("tx", lambda r: tx_stats(r, w)),
                ("rx", lambda r: rx_stats(r, w, args.top)),
                ("power", lambda r: power_stats(r, w)),
                ("battery", lambda r: battery_stats(r, w)),
                ("gps", lambda r: gps_stats(r, w)),
                ("events", lambda r: events_stats(r, w)),
                ("accel", lambda r: accel_stats(r, w))]
    for ch, fn in sections:
        if data.get(ch) is not None:
            w()
            fn(data[ch])

    text = buf.getvalue()
    print(text, end="")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"\nReport written to {os.path.abspath(args.report)}")


if __name__ == "__main__":
    main()
