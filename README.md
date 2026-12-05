# LoRanger

### KJ7NYE High-Power LoRa APRS Tracker

A lightweight, high-power LoRa APRS tracker designed for tracking personnel and vehicles at community events in areas beyond cellular coverage.

> **Status: tracker Rev 2.1, 2S power board REV1.1.** Rev 2 trackers and REV1 power boards have been built and brought up; Rev 2.1 and REV1.1 carry the fixes from that bring-up.

---

## What this project is

LoRanger is an ESP32-S3 based APRS tracker built for real-world event support — tracking runners at ultra marathons, sweep vehicles, safety boats at jetboat races, and other scenarios where reliable position reporting matters and cell service doesn't exist.

It is a **hardware-only project**. The board runs the [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by CA2RXU, with some hardware features requiring the [LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker) fork.

The project is **two kinds of board**:

**The tracker.** Radio, GPS, MCU, storage. No battery, no charger, no USB-C receptacle, no power management beyond regulation. It accepts one regulated supply and does one job.

**Power boards.** Everything to do with energy and USB: the battery pack, charging, thermal qualification, the USB-C receptacle, and whatever other input the deployment happens to have. A power board delivers regulated power (5.0–5.3 V, 5.5 V absolute maximum), passes USB data through to the tracker, identifies itself with a resistance-coded ID, and reports telemetry over I2C from devices it powers itself — all on one 2 × 6 connector that mates with the tracker's J3.

That split is the central design decision. See [Architecture](#architecture) for why.

---

## Documentation

| Document | Covers |
|---|---|
| **README.md** (this file) | Project scope, architecture, licensing |
| [LICENSE.md](LICENSE.md) | Per-component licensing |
| [TRACKER.md](Hardware/LoRanger/TRACKER.md) | Tracker board: what it does, connectors, jumpers, indicators |
| [TRACKER_DESIGN.md](Hardware/LoRanger/TRACKER_DESIGN.md) | Tracker board: part configuration, GPIO, values, layout, test points |
| [POWER.md](Hardware/LoRanger/POWER.md) | Tracker power path, rails, power-board interface and requirements, bench verification |
| [LoRanger_2S_Power.md](Hardware/PowerBoards/LoRanger_2S_Power/LoRanger_2S_Power.md) | 2S power board: what it does, inputs, charging, power control, interface |
| [LoRanger_2S_Power_DESIGN.md](Hardware/PowerBoards/LoRanger_2S_Power/LoRanger_2S_Power_DESIGN.md) | 2S power board: part configuration, values, layout, bench verification |

---

## Why LoRanger?

**The problem.** Tracking participants and support staff at remote outdoor events has traditionally been difficult. Cellular GPS trackers fail in canyons, mountains, and rural areas. Traditional VHF APRS works well but costs $300+ per node once you count a radio, TNC, and antenna, which makes fleet deployment impractical.

**The approach.** LoRa APRS leverages existing amateur radio infrastructure — digipeaters and iGates — to get position data onto APRS-IS where it can be viewed on aprs.fi or any mapping tool.

**Why this design.**

- **No screen** — operators watch a central map, not each device. Removing the display removes cost, current draw, and a failure point.
- **Higher power** — most off-the-shelf LoRa APRS hardware stops at 22 dBm (~158 mW). This carries a 30 dBm (1 W) module. In a canyon or on a remote river, that is the difference between a position report landing and not.
- **Field serviceable** — swappable power board, onboard microSD logging, and safety functions that operate with the MCU dead.
- **Affordable fleets** — several trackers for the cost of one traditional VHF APRS setup.

## Target applications

- **Ultra marathons and trail races** — runners, sweep crews, aid station staff
- **Jetboat races and marine events** — boats on rivers beyond cell coverage
- **Search and rescue support** — volunteer teams in the field
- **Backcountry events** — anything needing position reporting without cellular infrastructure

---

## Architecture

### The split

The tracker carries no charger, fuel gauge, protection FETs, supervisor, fuse, pack connector or USB-C power input. It takes one regulated input from a power board.

Four arguments drive that:

**Safety functions belong with the energy.** Low-voltage protection, thermal qualification, and over-current limiting are only meaningful when they can measure the thing they protect. A charger thermistor on the tracker PCB would read board temperature near a connector, not cell temperature. With the pack and charger on a power board, their protection sits with them.

**The radio wants more than a cell can give.** The E22-400M30S needs 5 V for rated 30 dBm output. A single cell supplies roughly 3.5 V, and USB through a charger power path about 4.3 V; neither reaches rated power. The system rail is regulated off the board instead — the switching regulator that does it lives on the power board, not on the same PCB as the receiver. The 2S power board's ~5.17 V output puts about 5.1 V at the module, inside the guarantee; see [POWER.md](Hardware/LoRanger/POWER.md#v_lora).

**Input variability is unbounded.** 2S packs, 12 V vehicles, solar, USB PD and whatever comes next are all different power designs. Solving them on the tracker means either a compromise or a permanent redesign treadmill. Solving them on power boards means the tracker has exactly one input specification and never changes.

**USB belongs with the charger.** A USB-C port on the tracker could only ever be a weak 5 V bench input that cannot sustain transmit. On the power board, one receptacle negotiates USB PD, charges the pack, powers the tracker through the charger, and carries programming data through to the ESP32-S3.

### The interface

```
   ┌────────────────────────┐             ┌──────────────────────────┐
   │      Power board       │             │         Tracker          │
   │                        │   +5 V      │                          │
   │  USB-C (PD) ─ charger ─┼────────────▶│  rails                   │
   │  pack / aux / solar    │   USB D±    │  ESP32-S3 / GPS / radio  │
   │  regulation            │◀───────────▶│                          │
   │  power control         │   I2C, ID   │                          │
   │  telemetry ────────────┼◀───────────▶│                          │
   │                        │   /QON      │                          │
   │                        │◀────────────┼─ power button            │
   └────────────────────────┘  J3 (1–12)  └──────────────────────────┘
```

Everything crosses the tracker's J3, a 2 × 8 pin header. A power board uses pins 1–12: two pins of +5 V, ground, USB D+/D−, a resistance-coded ID, I2C and a power-button line. Power flows one way; the power board powers its own telemetry. The power board stacks directly onto it; the asymmetric mounting pattern sets the orientation. Pins 13–16 carry the tracker's serial port, reset and boot lines for LoRanger Station, a fixed-site backhaul board.

The tracker carries a Qwiic port and a 0.1" display header for add-on sensors and displays. They are on their own I2C bus, powered from the switched Qwiic rail, so a faulty add-on cannot hang the accelerometer or power-board telemetry on the main bus.

The tracker has no USB-C receptacle and no power switch. Its power-up is unconditional; on/off and USB both live on the power board. See [POWER.md](Hardware/LoRanger/POWER.md).

### Power boards

More are possible — the interface is deliberately generic — but two are planned:

**LoRanger 2S Power.** Protects, balances and charges an unprotected 2S lithium-ion or LiPo pack from USB-C PD (5–15 V) or an auxiliary DC or small solar input with MPPT, supplies ~5.17 V to the tracker, and powers off into ship mode on a firmware command. 2S is chosen over 1S because delivering 5 V becomes a buck rather than a boost — better efficiency, and half the input current for the same output power. See [LoRanger_2S_Power.md](Hardware/PowerBoards/LoRanger_2S_Power/LoRanger_2S_Power.md).

**12 V vehicle.** Buck from vehicle power to 5.0–5.3 V with input protection sized for load dump and transients. Intended for sweep vehicles, safety boats, and jetboat race support, where the tracker runs indefinitely off the vehicle rather than a pack.

---

## Status

| Item | State |
|---|---|
| Tracker schematic | Rev 2.1, review complete |
| Tracker PCB layout | Rev 2.1, complete |
| LoRanger 2S Power schematic | REV1.1, review complete |
| LoRanger 2S Power layout | REV1.1, complete |
| 12 V vehicle power board | Not started |
| Fabrication | Rev 2 / REV1 built and brought up |
| Firmware fork | Baseline, hardware support in progress |
| Enclosure | Not started |

Rev 2.1 trackers mate with REV1 and REV1.1 power boards. Rev 2 and later are not compatible with Rev 1 hardware, cables or firmware builds.

---

## Regulatory notes

Operation on amateur radio frequencies requires a valid amateur radio license. In the United States this includes compliance with FCC Part 97. The operator is responsible for identification, power limits, authorized frequency use, and emission bandwidth.

§97.307(f)(6) limits symbol rate and bandwidth on 70 cm. The commonly used LoRa APRS configuration of 125 kHz bandwidth exceeds the 100 kHz limit; a compliant configuration centers on 62.5 kHz bandwidth.

The 30 dBm module exceeds ISM band power limits and is intended for licensed amateur use only.

---

## Repository contents

```
README.md                         - This file: project scope and architecture
LICENSE.md                        - Per-component licensing; CC BY-SA 4.0 by default
/Hardware/LoRanger                - Tracker KiCad project (CC BY-SA 4.0)
    LICENSE.md                    - Tracker license and SparkFun attribution
    TRACKER.md                    - Tracker: what it does and how to use it
    TRACKER_DESIGN.md             - Tracker: design notes
    POWER.md                      - Tracker power path and power-board requirements
/Hardware/PowerBoards/LoRanger_2S_Power
                                  - 2S power board KiCad project (CERN-OHL-S-2.0)
    LICENSE.md                    - 2S license and Pocket Lab attribution
    LoRanger_2S_Power.md          - 2S power board: function
    LoRanger_2S_Power_DESIGN.md   - 2S power board: design notes
/Documents                        - Datasheets and reference schematics
    TOOLS.md                      - microSD log tools: usage and output
/Tools                            - Scripts for working with microSD logs
/Enclosures                       - 3D printable enclosure files
```

## Manufacturing

The board targets JLCPCB Economic PCBA in small batches, **single-sided assembly**. All placed components are on the front; test points and solder jumpers are on the back, where they cost nothing in assembly.

Component selection favors Basic and Preferred parts to minimize per-run extended part fees, which are charged once per unique part number per run.

The ESP32-S3 module and the E22 radio are fitted by hand after assembly and are DNP in the assembly BOM.

---

## Firmware

The board runs the [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by Ricardo Guzman (CA2RXU) through its [LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker) fork. Every rail except the MCU's — GPS, radio, Qwiic and microSD — is off until firmware raises its enable, so the build needs the fork's LoRanger board definition.

Fork-only hardware support: rail enables (GPS IO36, Qwiic IO37, radio IO35, microSD IO18), switched-power microSD logging, the expansion I2C bus on IO5/IO1, the CARRIER_ID reading on IO3, power-button sense on IO4, the status LED on IO8, STK8328-C accelerometer support (wake/inactivity on IO2/IO42), and UART0 on J3 for LoRanger Station.

Rail switching carries one rule: before turning a rail off, set the ESP32 pins that drive into it to input or low, or the device is powered through its ESD diodes. See [POWER.md](Hardware/LoRanger/POWER.md#rail-switching-rules-for-firmware).

Power-board support is also fork-only. For the 2S power board: reading pack, input and charge telemetry from the BQ25798 (0x6B); powering off by putting the charger into ship mode; and enabling solar MPPT when a panel is in use. Charging itself needs no firmware.

**Set an SD write policy.** With no battery on the tracker, losing the power-board connection is instant power loss. Flush and close after every write rather than holding the card mounted. There is no hold-up capacitance to ride out a disconnect.

Radio configuration, beaconing behavior, and firmware feature documentation live with the firmware project, not here.

---

## Design heritage

The microcontroller section derives from the [SparkFun Thing Plus - ESP32-S3](https://github.com/sparkfun/SparkFun_Thing_Plus_ESP32-S3) (DEV-24408) by Nathan Seidle.

Modifications from the SparkFun design:

- Custom form factor
- Added ATGM336H GPS with W3011 chip antenna
- Added E22-400M30S LoRa module (SPI)
- Replaced the power section entirely: a single regulated input from a power board, four isolated 3.3 V rails (GPS, Qwiic and microSD firmware-switchable), and a load-switched, firmware-switchable radio rail
- Moved the Qwiic ports to their own I2C bus on the switched Qwiic rail
- Removed on-board battery management and the USB-C receptacle in favor of the power-board architecture; USB data arrives through the power-board interface
- Optimized layout for RF performance

## License

LoRanger is licensed per component; see [LICENSE.md](LICENSE.md).

| Path | License |
|---|---|
| `Hardware/LoRanger/` — tracker | **CC BY-SA 4.0**, derived from the SparkFun Thing Plus - ESP32-S3. See [its LICENSE.md](Hardware/LoRanger/LICENSE.md). |
| `Hardware/PowerBoards/LoRanger_2S_Power/` — 2S power board | **CERN-OHL-S-2.0**, derived from the Pocket Lab Power Supply by BenMakesEverything. See [its LICENSE.md](Hardware/PowerBoards/LoRanger_2S_Power/LICENSE.md). |
| Everything else not in a folder with its own `LICENSE.md` | **CC BY-SA 4.0** |

Third-party datasheets and vendor-supplied library parts stay under their owners' terms.

When sharing or adapting a board, follow that board's license: credit its upstream authors and KJ7NYE / LoRanger, keep its notices, and release your version under the same license.

The firmware is not part of this repository. [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) is licensed **GPL-3.0** by Ricardo Guzman (CA2RXU); the [LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker) fork inherits GPL-3.0.

## Acknowledgments

- **[SparkFun Electronics](https://www.sparkfun.com/)** — for the open source Thing Plus ESP32-S3 design
- **[BenMakesEverything](https://github.com/BenMakesEverything)** — for the open source Pocket Lab Power Supply design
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
