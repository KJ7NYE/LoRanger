# LoRanger

### KJ7NYE High-Power LoRa APRS Tracker

A lightweight, high-power LoRa APRS tracker designed for tracking personnel and vehicles at community events in areas beyond cellular coverage.

> **Status: work in progress.** The schematic is complete and verified. **The PCB layout is not finished and no boards have been fabricated.** Do not order from this repository yet. See [Status](#status).

## Overview

LoRanger is an ESP32-S3 based APRS tracker board built for real-world event support — tracking runners at ultra marathons, sweep vehicles, safety boats at jetboat races, and other scenarios where reliable position reporting matters and cell service doesn't exist.

This is a **hardware-only project**. The board runs the [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by CA2RXU, with some hardware features requiring the [LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker) fork — see [Firmware](#firmware).

## Status

| Item | State |
|---|---|
| Schematic | Complete, verified against netlist |
| PCB layout | **In progress — not complete** |
| Fabrication | Not started |
| Firmware fork | Baseline, hardware support in progress |
| Enclosure | Not started |

Current scope is a **standalone tracker powered by a single protected LiPo pack** on the JST-PH battery connector. Bare 18650 cells, higher-capacity packs, and external power sources are deferred to optional carrier boards, which are not yet designed.

## Why LoRanger?

**The Problem:** Tracking participants and support staff at remote outdoor events has traditionally been challenging. Cellular-based GPS trackers fail in canyons, mountains, and rural areas. Traditional VHF APRS works great but the cost of entry is high — a decent VHF radio, TNC, and proper antenna can easily run $300+ per tracker, making fleet deployment for events impractical.

**The Solution:** The advent of LoRa technology and projects like Meshtastic have demonstrated that affordable, long-range tracking is possible. LoRa APRS builds on this by leveraging existing amateur radio APRS infrastructure (digipeaters and iGates) to get position data onto APRS-IS where it can be viewed on aprs.fi or other mapping tools.

**Why This Design?**

- **No Screen Required** — Most commercial LoRa APRS trackers include displays, adding cost and complexity. For event tracking, operators view positions on a central map, not on each device.

- **Higher Power** — Most off-the-shelf LoRa APRS devices are limited to 22 dBm (~158 mW). When you're tracking a runner in a canyon or a boat on a remote stretch of river, more power means the difference between getting a position report through or not. This design carries a 30 dBm (1 W) module.

- **Field Serviceable** — Swappable pack on a standard connector, onboard microSD logging, and autonomous hardware battery protection that does not depend on firmware.

- **Affordable Fleet Deployment** — By keeping the design simple and leveraging inexpensive LoRa modules, multiple trackers can be built for the cost of a single traditional VHF APRS setup.

## Target Applications

- **Ultra Marathons & Trail Races** — Track runners, sweep crews, and aid station staff across remote courses
- **Jetboat Races & Marine Events** — Monitor boats on rivers and waterways beyond cell coverage
- **Search & Rescue Support** — Track volunteer teams in the field
- **Backcountry Events** — Any scenario requiring reliable position tracking without cellular infrastructure

## Hardware Summary

| Function | Part | Notes |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N8 | 8 MB flash, no PSRAM |
| Radio | EBYTE E22-400M30S | SX1268, 30 dBm (1 W), module U.FL antenna |
| GPS | ATGM336H-5N31 | UART, W3011 chip antenna |
| Charger | BQ24073 | linear, power path, jumper-selectable current |
| Fuel gauge | MAX17048 | I2C |
| Temperature | TMP112 | I2C |
| Storage | microSD | SPI, switched power |
| Supervisor | TPS3839L30 | 2.63 V hardware low-voltage cutoff |
| Pack fuse | Littelfuse 0466002 | 2 A very-fast-acting, 1206 |

The SX1268 is required rather than the LLCC68 used in E220-series modules, because standard LoRa APRS uses SF12 and the LLCC68 only supports SF5–SF11.

The antenna connection is the **U.FL connector on the E22 module itself** — there is no board-side RF connector. Source a U.FL to SMA pigtail accordingly.

### Power

**See [POWER.md](POWER.md) for the full power architecture, protection circuitry, limitations, and bench verification procedure.**

Key points before you connect anything:

- **USB-C is the only input.** There is no auxiliary jack. External power sources are deferred to future carrier boards.
- **Maximum pack size is 5000 mAh** at the default 890 mA charge setting. This is a charger safety-timer limit, not a connector limit — see [Battery pack sizing](#battery-pack-sizing).
- **Use a protected pack.** The board carries a 2 A fuse, hardware reverse-polarity protection, and a hardware low-voltage cutoff, but no cell-level protection IC. A pack with an integrated PCM covers over-current limiting and provides a second over-discharge layer.
- **Keep a pack connected during transmit.** USB input alone cannot supply the peak current of a 1 W transmit burst.
- **The slide switch must be ON to program over USB.** With it off, USB charges the pack but the ESP32 stays unpowered.
- **Configure a firmware low-battery cutoff.** The hardware cutoff at 2.63 V is a backstop, not an operating threshold — see [POWER.md](POWER.md).

### Battery pack sizing

The BQ24073 enforces a fixed fast-charge safety timer set by the TMR resistors. If a charge does not terminate inside that window the charger stops, whatever the pack's state of charge — so an oversized pack will appear to charge normally and simply stop short of full.

At the default JP9 setting:

```
tMAXCHG      = 10 × KTMR × RTMR = 10 × 48 s/kΩ × 61 kΩ = 8.13 hr
Pack ceiling = tMAXCHG × ICHG / 1.4 = 8.13 hr × 0.890 A / 1.4 = 5.17 Ah
```

| Jumper | Charge current | Pack ceiling |
|---|---|---|
| JP8 | 1.31 A | 7600 mAh — thermally limited, see below |
| JP9 (default) | 890 mA | **5000 mAh** |
| JP10 | 445 mA | 2500 mAh |

Assumptions: charge starts at VLOWV (3.0 V nominal) and terminates at VBAT(REG) (4.2 V nominal) when current falls to 10% of the programmed value; the 1.4 factor covers the constant-voltage taper; ambient at or below 25 °C with the tracker idle so the charger is not in thermal regulation; and system load plus charge current stays inside the 1.46 A input limit. Nominal device parameters throughout — worst-corner KTMR and KISET bring the default ceiling nearer 3400 mAh.

**JP8 does not reliably buy you a larger pack.** At 1.31 A the charger runs in thermal regulation for most of a cycle, reducing actual charge current against a timer that does not extend to match.

Packs arriving below 3.0 V run on a separate 48.8 minute pre-charge timer at 88 mA, delivering only about 72 mAh. Recover deeply discharged packs on a bench charger.

## Pinout

### ESP32-S3 GPIO Assignments

| Function | GPIO | Module Pin |
|---|---|---|
| **USB** | | |
| USB D− | IO19 | 13 |
| USB D+ | IO20 | 14 |
| **LoRa (E22-400M30S, SPI)** | | |
| SCK | IO14 | 22 |
| PICO (MOSI) | IO13 | 21 |
| POCI (MISO) | IO12 | 20 |
| NSS / CS | IO21 | 23 |
| BUSY | IO10 | 18 |
| RESET | IO11 | 19 |
| DIO1 | IO9 | 17 |
| RXEN | IO47 | 24 |
| TXEN | IO48 | 25 |
| **GPS (ATGM336H)** | | |
| GPS TX → ESP RX | IO39 | 32 |
| GPS RX ← ESP TX | IO38 | 31 |
| **microSD (SPI)** | | |
| SCK | IO7 | 7 |
| PICO | IO15 | 8 |
| POCI | IO6 | 6 |
| CS | IO16 | 9 |
| Card detect | IO17 | 10 |
| Power enable | IO18 | 11 |
| **I2C** | | |
| SDA | IO40 | 33 |
| SCL | IO41 | 34 |
| **Other** | | |
| User / BOOT button | IO0 | 27 |
| Battery sense ADC | IO1 | 39 |
| Reset | EN | 3 |

Unused and available: IO2, IO3, IO4, IO5, IO8, IO35, IO36, IO37, IO42, IO45, IO46, TXD0, RXD0.

IO45 and IO46 are strapping pins — avoid unless you understand the boot implications.

Schematic and layout use PICO/POCI nomenclature. Firmware macros may retain the legacy MOSI/MISO names internally.

### I2C addresses

| Device | Address |
|---|---|
| MAX17048 fuel gauge | 0x36 |
| TMP112 temperature | 0x49 (ADD0 tied to V+ via JP2) |

Bus pull-ups are 2.2 kΩ on this board. **Cut the pull-ups on any external Qwiic boards** rather than stacking additional ones.

### Connectors

| Ref | Connector | Purpose |
|---|---|---|
| USB1 | USB-C | Programming, charging |
| J1 | JST-PH 2.0 mm, 2-pin | Battery pack |
| J2 | 4-pin header, 2.54 mm | I2C breakout |
| J3 | Qwiic (JST-SH 1.0 mm, 4-pin) | I2C expansion |
| J4 | microSD socket | Logging |

J1 is the only 2-pin connector on the board. Future carrier boards will use a different connector family so a pack pigtail cannot be mated to an external supply port.

### Jumpers

| Ref | Function | Default |
|---|---|---|
| JP1 | USB shell to ground bond | open (AC-coupled via C3) |
| JP2 | TMP112 ADD0 select | 0x49 |
| JP3 | D1 (3.3 V rail LED) disable | closed |
| JP5 | D2 (GPS 1PPS LED) disable | closed |
| JP6 | D3 (PGOOD LED) disable | closed |
| JP7 | D4 (CHG LED) disable | closed |
| JP8 | Charge current 1.31 A | open |
| JP9 | Charge current 890 mA | **closed** |
| JP10 | Charge current 445 mA | open |

**Cut JP9 before bridging JP8 or JP10.** All three land on the same ISET node; closing two puts the resistors in parallel and programs a charge current above the device maximum.

The four LED jumpers exist for dark deployment — cut to disable an indicator.

### Indicators

| LED | Color | Meaning |
|---|---|---|
| D1 | Yellow | 3.3 V rail present (switch on) |
| D3 | Yellow | Input power good |
| D2 | Green | GPS 1PPS (blinks at 1 Hz with a fix) |
| D4 | Green | Charging in progress |

Only two colors are available in the JLCPCB Basic library. D1/D3 and D2/D4 are physically separated into two groups and silkscreened.

### Test points

| Ref | Net | Ref | Net |
|---|---|---|---|
| TP1–TP3 | GND | TP8 | V_LORA |
| TP4 | VBATT | TP9 | V_BAT_RAW |
| TP5 | V_PROT | TP10 | VBATT_FUSED |
| TP6 | V_LOAD | TP11 | V_SW |
| TP7 | 3.3V | TP12 | Q4 gate |
| | | TP13 | V_TRIG |

## Firmware

The board is compatible with the upstream [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by Ricardo Guzman (CA2RXU).

Some onboard hardware — the MAX17048 fuel gauge, the TMP112, and switched-power microSD logging — has no support upstream and requires the [LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker) fork. With upstream firmware the board still beacons normally and falls back to the ADC divider on IO1 for battery voltage.

**Configure a low-battery cutoff.** Upstream battery protection is disabled by default, is evaluated only at beacon time, and its shutdown is a deep sleep that leaves peripheral rails powered. Set a cutoff at 3.2–3.3 V so the board shuts down deliberately rather than reaching the hardware supervisor threshold, which chatters rather than latching. See [POWER.md](POWER.md).

Radio configuration, beaconing behavior, and firmware feature documentation live with the firmware project, not here.

## Regulatory Notes

Operation on amateur radio frequencies requires a valid amateur radio license. In the United States this includes compliance with FCC Part 97. The operator is responsible for identification, power limits, authorized frequency use, and emission bandwidth.

Note that §97.307(f)(6) limits symbol rate and bandwidth on 70 cm. The commonly used LoRa APRS configuration of 125 kHz bandwidth exceeds the 100 kHz limit; a compliant configuration centers on 62.5 kHz bandwidth.

The 30 dBm module exceeds ISM band power limits and is intended for licensed amateur use only.

## Repository Contents

```
/Hardware    - KiCad design files (schematic, PCB layout)
/Documents   - Datasheets, BOM, assembly notes
/Enclosure   - 3D printable enclosure files
POWER.md     - Power architecture and limitations
```

## Manufacturing

The board targets JLCPCB Economic PCBA in small batches. Component selection favors Basic and Preferred parts where possible to minimize per-run extended part fees, which are charged once per unique part number per run.

The fuse (Littelfuse 0466002.NRHF) is an extended part with no Basic or Preferred equivalent. It is retained deliberately — it is the only element on the board that bounds a hard short, and nothing else covers a fault on the system rail or a failed protection FET.

## Getting Started

> Boards are not yet available. This section documents intended procedure.

### Requirements

- LoRanger PCB (assembled)
- LiPo pack with integrated PCM, JST-PH 2.0 mm 2-pin, 5000 mAh maximum
- 70 cm antenna (420–450 MHz) and a U.FL pigtail
- USB-C cable

### First Power-Up

1. Check the charge current jumper. **JP9 (890 mA) is closed by default.** For a smaller pack, cut JP9 and close JP10 (445 mA). Exactly one must be closed — leaving all three open disables charging silently.
2. Connect the pack, observing polarity. If the board is completely dead on battery, check orientation — reverse protection blocks all current by design and does not blow the fuse.
3. Set the slide switch ON. The yellow 3.3 V LED should light.
4. Flash firmware over USB-C.
5. Configure a firmware low-battery cutoff at 3.2–3.3 V before field use.

Before deploying a newly assembled board, run the bench verification procedure in [POWER.md](POWER.md). The reverse-polarity-with-USB-connected test in particular cannot be validated any other way.

## Design Heritage

The microcontroller section is derived from the [SparkFun Thing Plus - ESP32-S3](https://github.com/sparkfun/SparkFun_Thing_Plus_ESP32-S3) (DEV-24408) by Nathan Seidle.

### Modifications from the SparkFun design

- Custom form factor
- Added ATGM336H GPS with W3011 chip antenna
- Added E22-400M30S LoRa module (SPI)
- Replaced the power section: BQ24073 charger, hardware low-voltage cutoff, reverse polarity protection, pack fuse
- Added MAX17048 fuel gauge and TMP112 temperature sensor
- Optimized layout for RF performance

## License Information

### Hardware

Derived from the SparkFun Thing Plus - ESP32-S3, released under **Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)**. In accordance with the ShareAlike provision, this derived work is also released under **CC BY-SA 4.0**.

**You are free to:**
- **Share** — copy and redistribute the material in any medium or format
- **Adapt** — remix, transform, and build upon the material for any purpose, even commercially

**Under the following terms:**
- **Attribution** — credit both SparkFun Electronics (original Thing Plus ESP32-S3 design) and KJ7NYE / LoRanger (this derived design)
- **ShareAlike** — distribute contributions under the same license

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
