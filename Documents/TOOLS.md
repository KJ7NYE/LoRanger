# Tools

Scripts for working with LoRanger data off the board. They live in [`Tools/`](../Tools/).

All scripts need Python 3.8 or newer and use only the standard library; nothing to install.

| Script | Does |
|---|---|
| [`merge_sd_logs.py`](../Tools/merge_sd_logs.py) | Combines every session on a microSD card into one CSV per log channel |
| [`sd_log_stats.py`](../Tools/sd_log_stats.py) | Prints general statistics from the merged files |

---

## microSD logs

The tracker writes one folder per power-on under `/log/` on the card, named
`boot-NNNNNN`, or `YYYYMMDD-HHMMSS` when GPS had a fix at boot. Each folder holds
up to seven CSV channels: `power`, `tx`, `rx`, `events`, `battery`, `gps` and
`accel`. Deep-sleep wakes append to the current folder; only a power-cycle or
reset starts a new one. The full column layout is in the firmware docs:
[microSD log format](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker/blob/main/docs/reference/v2-sd-logging.md).

Run `sd eject` from the serial CLI before pulling the card. Without it, the last
row of a file may be cut off, and `accel.csv` can lose up to a second of samples.
The merge script drops cut-off rows and counts them.

### Typical use

```
cd C:\GitHub\LoRanger\Tools
python merge_sd_logs.py E:\ -o C:\Logs\2026-12-04
python sd_log_stats.py C:\Logs\2026-12-04 --report C:\Logs\2026-12-04\stats.txt
```

`E:\` is the card. Copy the card's `log` folder somewhere first if you want to
keep the raw files; the scripts only read the source and never write to it.

### merge_sd_logs.py

```
python merge_sd_logs.py <source> [-o OUT] [--order utc|name]
```

| Argument | Meaning |
|---|---|
| `source` | Card root, its `log` folder, or a copy of either |
| `-o OUT` | Output folder, created if needed. Default `merged` in the current folder |
| `--order utc` | Default. Sessions in order of their earliest GPS time. Sessions with no GPS time at all go last, in boot-number order |
| `--order name` | Sessions in folder-name order: all `boot-NNNNNN` by number, then dated folders |

Output is one file per channel present, `power.csv` through `accel.csv`. Each has
the channel's own columns with two added in front:

| Column | Meaning |
|---|---|
| `session` | The session folder the row came from |
| `row` | Row number within that session's file, from 1 |

Rows keep their original order within a session. `millis` resets on every
deep-sleep wake, so it orders rows only within one awake period; use `utc`, or
`session` then `row`, to order across them.

If a channel's header differs between sessions (a firmware change added a
column), the merged file holds every column seen, matched by name, and leaves
the cell empty where a session didn't have it. The summary table flags this.

The script prints the session order it used and a table of rows, sessions and
dropped rows per channel. Check the order when the card mixes `boot-NNNNNN` and
dated folders: the two naming schemes don't sort against each other, which is
why `utc` order is the default.

### sd_log_stats.py

```
python sd_log_stats.py <merged folder> [--top N] [--report FILE]
```

| Argument | Meaning |
|---|---|
| `merged folder` | Output folder of `merge_sd_logs.py` |
| `--top N` | Stations listed in the RX table. Default 10 |
| `--report FILE` | Also write the report to a text file |

Sections appear for each channel present:

| Section | Reports |
|---|---|
| Overview | Sessions, overall GPS time span, rows and rows with no `utc` per channel, and a per-session table |
| TX | Packets, source calls, beacon interval, packet length, packet types |
| RX | Packets, unique stations, direct vs digipeated, RSSI and SNR, gap between packets, top stations with average and best RSSI/SNR |
| Power | Mode changes, wake causes, timer-wake outcomes |
| Battery | Pack voltage first/last/range, VBUS, VSYS, current, charge in and out, die temperature, charger states, fault rows, thermistor state |
| GPS | Fixes, satellites, HDOP, altitude, speed, distance travelled, bounding box, fix gaps over 10 s |
| Events | Count by source and event |
| Accel | Samples, logged time, acceleration magnitude, and per activity tag |

How the derived figures are worked out:

- **Intervals and gaps** use `utc` between consecutive rows in the same session.
  Rows with no `utc` are skipped.
- **Digipeated** means some path element in the received packet is marked `*`.
- **Charge in and out** integrates `ibat_ma` over the logged minutes. Battery
  rows are written only while awake, so sleep draw isn't counted; treat the
  discharge figure as a floor.
- **Distance** sums the steps between consecutive fixes in a session. It skips
  fixes with HDOP over 5, steps implying more than 300 km/h, and steps under
  3 m (stationary jitter).
- **Logged accel time** adds `millis` steps of 5 s or less, so pauses and sleeps
  aren't counted.
