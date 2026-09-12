# LoRanger

### KJ7NYE High-Power LoRa APRS Tracker

A lightweight, high-power LoRa APRS tracker designed for tracking personnel and vehicles at community events in areas beyond cellular coverage.

> **Status: work in progress.** The tracker schematic is complete and verified. **The PCB layout is not finished and no boards have been fabricated.** Carrier boards are not yet designed. Do not order from this repository yet.

---

## What this project is

LoRanger is an ESP32-S3 based APRS tracker built for real-world event support — tracking runners at ultra marathons, sweep vehicles, safety boats at jetboat races, and other scenarios where reliable position reporting matters and cell service doesn't exist.

It is a **hardware-only project**. The board runs the [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by CA2RXU, with some hardware features requiring the [LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker) fork.

As of Rev 2 the project is **two kinds of board**, not one:

**The tracker.** Radio, GPS, MCU, storage. No battery, no charger, no power management beyond an input mux and regulation. It accepts one regulated supply and does one job.

**Carrier boards.** Everything to do with energy: cells, charging, protection, thermal qualification, and whatever input the deployment happens to have. A carrier delivers regulated power (5.0 V nominal, up to 5.5 V absolute maximum) plus a resistance-coded ID to the tracker, over either a cabled 5-pin JST-PH connector or a stacked 5-pin 0.1" header, and reports telemetry over Qwiic.

That split is the central design decision of Rev 2. See [Architecture](#architecture) for why.

---

## Documentation

| Document | Covers |
|---|---|
| **README.md** (this file) | Project scope, architecture, licensing |
| [TRACKER.md](TRACKER.md) | Tracker board: pinout, connectors, jumpers, indicators, test points |
| [POWER.md](POWER.md) | Power architecture, input mux, rails, carrier requirements, bench verification |
| [CARRIER-2S.md](CARRIER-2S.md) | 2S 18650 carrier board: charger, protection, buck, telemetry |

---

## Why LoRanger?

**The problem.** Tracking participants and support staff at remote outdoor events has traditionally been difficult. Cellular GPS trackers fail in canyons, mountains, and rural areas. Traditional VHF APRS works well but costs $300+ per node once you count a radio, TNC, and antenna, which makes fleet deployment impractical.

**The approach.** LoRa APRS leverages existing amateur radio infrastructure — digipeaters and iGates — to get position data onto APRS-IS where it can be viewed on aprs.fi or any mapping tool.

**Why this design.**

- **No screen** — operators watch a central map, not each device. Removing the display removes cost, current draw, and a failure point.
- **Higher power** — most off-the-shelf LoRa APRS hardware stops at 22 dBm (~158 mW). This carries a 30 dBm (1 W) module. In a canyon or on a remote river, that is the difference between a position report landing and not.
- **Field serviceable** — hot-swappable carrier, onboard microSD logging, and safety functions that operate with the MCU dead.
- **Affordable fleets** — several trackers for the cost of one traditional VHF APRS setup.

## Target applications

- **Ultra marathons and trail races** — runners, sweep crews, aid station staff
- **Jetboat races and marine events** — boats on rivers beyond cell coverage
- **Search and rescue support** — volunteer teams in the field
- **Backcountry events** — anything needing position reporting without cellular infrastructure

---

## Architecture

### The split

Rev 1 put everything on one board: charger, fuel gauge, protection FETs, supervisor, fuse, pack connector. Rev 2 removed all of it — roughly 30 parts — and replaced it with a single power mux.

Three arguments drove that:

**Safety functions belong where the cells are.** Low-voltage protection, thermal qualification, and over-current limiting are only meaningful when they can measure the thing they protect. On Rev 1 the charger's NTC was a 0603 on the PCB, reading board temperature near a connector rather than cell temperature. Moving cells to a carrier moves the sensing to them.

**The radio wants more than a cell can give.** The E22-400M30S needs 5 V for rated 30 dBm output. On Rev 1 it saw roughly 3.5 V on battery and 4.3 V on USB, so the board never reached rated power in any mode. Rev 2 regulates the system rail off the board instead — the switching regulator that does it lives 40 mm away from the receiver, on the carrier, rather than on the same PCB. Whether a given carrier actually clears the 5 V-at-the-module threshold depends on that carrier's output voltage; see [POWER.md](POWER.md#v_lora).

**Input variability is unbounded.** 1S pouch, 2S 18650, 12 V vehicle, and whatever comes next are all different power designs. Solving them on the tracker means either a compromise or a permanent redesign treadmill. Solving them on carriers means the tracker has exactly one input specification and never changes.

### The interface

```
   ┌────────────────────┐            ┌──────────────────────────┐
   │   Carrier board    │            │        Tracker           │
   │                    │            │                          │
   │  cells / charger   │  5.0 V+ID  │  power mux ── rails       │
   │  protection / NTC  │═══════════▶│  ESP32-S3 / GPS / radio  │
   │  regulation        │ J1 (0.1")  │                          │
   │  on/off switch     │ or J2(JST) │                          │
   │                    │            │                          │
   │  telemetry ────────┼────────────┼─ Qwiic ×2 (3.3 V from    │
   │  (Qwiic)           │            │   tracker, passed through)│
   └────────────────────┘            └──────────────────────────┘
```

Power and a resistance-coded carrier ID share one 5-pin connector — either the cabled JST-PH (J2) or the stacked 0.1" header (J1), never both on the same carrier. Neither carries I2C; the connector families are chosen so a pack pigtail cannot mate with a supply port. The tracker itself carries two Qwiic ports, so a carrier no longer has to provide a straight-through pair. The tracker's own power-up is unconditional — the on/off switch lives on the carrier.

The tracker also accepts USB-C, which is a **programming and bench port**, not an operating input. See [POWER.md](POWER.md).

### Intended carriers

More are possible — the interface is deliberately generic — but two are planned:

**2S 18650.** Two cells in series with balancing, a 2S protection AFE, per-cell reverse-insertion blocking, an NTC in contact with the cells, and a buck down to 5.0 V. 2S is chosen over 1S because delivering 5.0 V becomes a buck rather than a boost — better efficiency, and half the input current for the same output power, so pack wiring and the interface cable both run cooler. See [CARRIER-2S.md](CARRIER-2S.md).

**12 V vehicle.** Buck from vehicle power to 5.0–5.3 V with input protection sized for load dump and transients. Intended for sweep vehicles, safety boats, and jetboat race support, where the tracker runs indefinitely off the vehicle rather than a pack. A higher output than the 2S carrier's, within the 5.5 V absolute maximum, would additionally clear the radio's guaranteed-30dBm threshold — see [POWER.md](POWER.md#v_lora).

---

## Status

| Item | State |
|---|---|
| Tracker schematic | Complete, verified against netlist (Rev 2) |
| Tracker PCB layout | **In progress — not complete** |
| Fabrication | Not started |
| Carrier boards | Not started |
| Firmware fork | Baseline, hardware support in progress |
| Enclosure | Not started |

### Rev 1 and Rev 2 are not compatible

**These are different boards.** Rev 2 is not a variant or a populate option — it is a different power architecture with a different connector meaning and a different firmware pin map. Do not mix hardware, cables, or firmware builds between them.

| | Rev 1 | Rev 2 |
|---|---|---|
| J1 | JST-PH 2-pin, **battery pack out** | 5-pin power+ID in — JST-PH cabled (J2) or 0.1" stacked header (J1), 5.0 V nominal |
| Power direction at J1 | board sources from pack | board sinks from carrier |
| Charger | BQ24073 on board | on carrier |
| Fuel gauge | MAX17048, I2C 0x36 | none |
| Temperature | TMP112, I2C 0x49 | none |
| On-board I2C devices | two | **one** — LIS3DH accelerometer; bus otherwise expansion only |
| IO1 | VBAT_SENSE, pack voltage 3.0–4.2 V | VSYS_SENSE, system rail 4.9–5.0 V |
| IO35 | free | mux source status (`/Src`) |
| 3.3 V rails | one | four (MCU, GPS, Qwiic, microSD) |
| Radio supply | V_LOAD, 3.5–4.4 V | V_SYS, ~4.9 V (up to 5.2 V+ on a carrier regulating higher) |

The connector change is deliberate and physical: a 2-pin JST-PH pack pigtail cannot mate with either Rev 2 power-connector option — the 5-pin JST-PH housing (J2) has a different pin count, and the 0.1" header (J1) is a different family entirely. Power is on the **centre** pin of both, with ground on the outer pins, so that even a forced partial insertion cannot short a pack.

The firmware variant header changes with it. A Rev 1 build flashed to a Rev 2 board will read the wrong scale on IO1 and will not know about IO35.

---

## Regulatory notes

Operation on amateur radio frequencies requires a valid amateur radio license. In the United States this includes compliance with FCC Part 97. The operator is responsible for identification, power limits, authorized frequency use, and emission bandwidth.

§97.307(f)(6) limits symbol rate and bandwidth on 70 cm. The commonly used LoRa APRS configuration of 125 kHz bandwidth exceeds the 100 kHz limit; a compliant configuration centers on 62.5 kHz bandwidth.

The 30 dBm module exceeds ISM band power limits and is intended for licensed amateur use only.

---

## Repository contents

```
/Hardware      - KiCad design files (schematic, PCB layout)
/Documents     - Datasheets, BOM, assembly notes
/Enclosure     - 3D printable enclosure files
README.md      - This file: project scope and architecture
TRACKER.md     - Tracker board reference
POWER.md       - Power architecture and carrier requirements
CARRIER-2S.md  - 2S 18650 carrier board reference
```

## Manufacturing

The board targets JLCPCB Economic PCBA in small batches, **single-sided assembly**. All placed components are on the front; test points and solder jumpers are on the back, where they cost nothing in assembly.

Component selection favors Basic and Preferred parts to minimize per-run extended part fees, which are charged once per unique part number per run.

Three parts on the board are JLCPCB Extended: the TPS2117 power mux, the TLV75733 LDO (used four times — MCU, GPS, Qwiic, and microSD rails), and the SY6280 load switch (used once, on the radio rail). All three are retained deliberately: the mux is the entire input-arbitration and reverse-blocking function in a 2.1 × 1.6 mm device, the LDO is reused four times so it only costs one fee regardless of instance count, and the SY6280 gives the radio rail its only over-current protection and reverse blocking. Extended fees are charged once per unique part number per run, not per instance, so reusing the same LDO across four rails is free beyond the first.

---

## Firmware

The board is compatible with the upstream [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by Ricardo Guzman (CA2RXU).

Rev 2 removes the fuel gauge and temperature sensor, so the hardware-specific firmware surface is smaller than Rev 1's, but it adds independent GPS/Qwiic rail control and an on-board accelerometer. What remains fork-only: switched-power microSD logging, the mux status line on IO35, the system-rail ADC scale on IO1, GPS/Qwiic rail enable via IO36/IO37, the CARRIER_ID reading on IO3, and LIS3DH support (wake/inactivity on IO2/IO42).

**Set an SD write policy.** With no battery on the tracker, losing the carrier connection is instant power loss. Flush and close after every write rather than holding the card mounted. There is no hold-up capacitance to ride out a disconnect.

Radio configuration, beaconing behavior, and firmware feature documentation live with the firmware project, not here.

---

## Design heritage

The microcontroller section derives from the [SparkFun Thing Plus - ESP32-S3](https://github.com/sparkfun/SparkFun_Thing_Plus_ESP32-S3) (DEV-24408) by Nathan Seidle.

Modifications from the SparkFun design:

- Custom form factor
- Added ATGM336H GPS with W3011 chip antenna
- Added E22-400M30S LoRa module (SPI)
- Replaced the power section entirely: TPS2117 input mux, four isolated 3.3 V rails (GPS and Qwiic independently firmware-switchable), a load-switched radio rail, and an LDO-switched microSD rail
- Removed on-board battery management in favor of the carrier architecture
- Optimized layout for RF performance

## License

### Hardware

Derived from the SparkFun Thing Plus - ESP32-S3, released under **Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)**. Under the ShareAlike provision this derived work is also released under **CC BY-SA 4.0**.

**You are free to** share (copy and redistribute in any medium or format) and adapt (remix, transform, and build upon, even commercially).

**Under the terms** of attribution — credit both SparkFun Electronics (original Thing Plus ESP32-S3 design) and KJ7NYE / LoRanger (this derived design) — and ShareAlike, distributing contributions under the same license.

Full license text: https://creativecommons.org/licenses/by-sa/4.0/

### Firmware

[LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) is licensed **GPL-3.0** by Ricardo Guzman (CA2RXU). The [LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker) fork inherits GPL-3.0.

## Acknowledgments

- **[SparkFun Electronics](https://www.sparkfun.com/)** — for the open source Thing Plus ESP32-S3 design
- **[Ricardo Guzman (CA2RXU)](https://github.com/richonguzman)** — for the LoRa_APRS_Tracker firmware
- **EBYTE** — for the E22 series LoRa modules
- The amateur radio and LoRa APRS community

## Contributing

Contributions are welcome. Please feel free to submit issues and pull requests.

## Contact

- **Callsign:** KJ7NYE
- **GitHub:** https://github.com/KJ7NYE

---

*73 de KJ7NYE*
