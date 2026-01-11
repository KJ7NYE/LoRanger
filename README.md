# LoRanger

### KJ7NYE High-Power LoRa APRS Tracker

A lightweight, high-power LoRa APRS tracker designed for tracking personnel and vehicles at community events in areas beyond cellular coverage.

## Overview

LoRanger is an ESP32-S3 based APRS tracker board built for real-world event support — tracking runners at ultra marathons, sweep vehicles, safety boats at jetboat races, and other scenarios where reliable position reporting matters and cell service doesn't exist.

This is a **hardware-only project**. For firmware, this board is designed to be compatible with the excellent [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by CA2RXU.

## Why LoRanger?

**The Problem:** Tracking participants and support staff at remote outdoor events has traditionally been challenging. Cellular-based GPS trackers fail in canyons, mountains, and rural areas. Traditional VHF APRS works great but the cost of entry is high — a decent VHF radio, TNC, and proper antenna can easily run $300+ per tracker, making fleet deployment for events impractical.

**The Solution:** The advent of LoRa technology and projects like Meshtastic have demonstrated that affordable, long-range tracking is possible. LoRa APRS builds on this by leveraging existing amateur radio APRS infrastructure (digipeaters and iGates) to get position data onto APRS-IS where it can be viewed on aprs.fi or other mapping tools.

**Why This Design?**

- **No Screen Required** — Most commercial LoRa APRS trackers include displays, adding cost and complexity. For event tracking, operators view positions on a central map, not on each device.

- **Higher Power Options** — Most off-the-shelf LoRa APRS devices are limited to 22dBm (~158mW). When you're tracking a runner in a canyon or a boat on a remote stretch of river, more power means the difference between getting a position report through or not. This design supports up to 33dBm (2W) using amateur radio allocations.

- **Affordable Fleet Deployment** — By keeping the design simple and leveraging inexpensive LoRa modules, multiple trackers can be built for the cost of a single traditional VHF APRS setup.

## Target Applications

- **Ultra Marathons & Trail Races** — Track runners, sweep crews, and aid station staff across remote courses
- **Jetboat Races & Marine Events** — Monitor boats on rivers and waterways beyond cell coverage  
- **Search & Rescue Support** — Track volunteer teams in the field
- **Backcountry Events** — Any scenario requiring reliable position tracking without cellular infrastructure

## Supported Modules

This design supports EBYTE E22-400 series **SPI modules** (M-series) based on the Semtech SX1268 chipset:

| Module | Output Power | Approximate Range (LOS) | Interface |
|--------|--------------|------------------------|-----------|
| E22-400M22S | 22dBm (~158mW) | 5km | SPI |
| E22-400M30S | 30dBm (~1W) | 8km | SPI |
| E22-400M33S | 33dBm (~2W) | 16km | SPI |

*Higher power modules require a valid amateur radio license and compliance with FCC Part 97 regulations for operation on the 70cm band (420–450 MHz).*

## Features

- ESP32-S3 microcontroller with WiFi and Bluetooth 5 (LE)
- Onboard GPS module — **Quectel L76** (UART interface)
- Support for EBYTE E22-400 series LoRa modules via **SPI** (SX1268 chipset)
- Selectable TX power: 22dBm, 30dBm, or 33dBm based on module choice
- Full spreading factor support (SF5–SF12)
- USB-C for programming and charging
- LiPo battery support with onboard charging and I2C fuel gauge
- Battery voltage sensing via ADC (fallback when fuel gauge not configured)
- Compact custom form factor

## Pinout

### ESP32-S3 Pin Assignments

| Function | ESP32-S3 GPIO | Notes |
|----------|---------------|-------|
| **USB** |||
| USB D- | GPIO19 | USB data minus |
| USB D+ | GPIO20 | USB data plus |
| **LoRa Module (E22-400 SPI)** |||
| LoRa SCK | GPIOxx | SPI clock |
| LoRa MOSI | GPIOxx | SPI data to E22 |
| LoRa MISO | GPIOxx | SPI data from E22 |
| LoRa NSS | GPIOxx | SPI chip select |
| LoRa BUSY | GPIOxx | Status indicator (high = busy) |
| LoRa NRST | GPIOxx | Reset (active low) |
| LoRa DIO1 | GPIOxx | Interrupt (TX/RX done, timeout, etc.) |
| LoRa RXEN | GPIOxx | RF switch RX enable (active high) |
| LoRa TXEN | GPIOxx | RF switch TX enable (active high) |
| **GPS Module (Quectel L76)** |||
| GPS TX | GPIOxx | ESP32 RX ← L76 TX |
| GPS RX | GPIOxx | ESP32 TX → L76 RX |
| **I2C Bus** |||
| SDA | GPIO8 | Fuel gauge (MAX17048) |
| SCL | GPIO9 | Fuel gauge (MAX17048) |
| **User Interface** |||
| LED | GPIOxx | Status LED (optional) |
| Button | GPIOxx | User button (optional) |
| **Power Control** |||
| VBAT Sense | GPIOxx | Battery voltage ADC (used until fuel gauge configured) |

*Note: GPIO assignments shown as "xx" — update with actual pin numbers from schematic.*

### E22-400MxxS Module Pinout (SPI Version)

| Pin | Name | Direction | Description |
|-----|------|-----------|-------------|
| 1-4 | GND | — | Ground |
| 5 | DIO3 | I/O | Configurable GPIO (see SX1268 datasheet) |
| 6 | RXEN | Input | RF switch RX control (active high) |
| 7 | TXEN | Input | RF switch TX control (active high) |
| 8 | DIO2 | I/O | Configurable GPIO (can be tied to TXEN internally) |
| 9 | VCC | — | Power supply (1.8V–3.7V, recommend ≥3.3V) |
| 10-12 | GND | — | Ground |
| 13 | DIO1 | I/O | Configurable GPIO (typically used for IRQ) |
| 14 | BUSY | Output | Status indicator (high when processing) |
| 15 | NRST | Input | Reset (active low) |
| 16 | MISO | Output | SPI data output |
| 17 | MOSI | Input | SPI data input |
| 18 | SCK | Input | SPI clock |
| 19 | NSS | Input | SPI chip select (active low) |
| 20 | GND | — | Ground |
| 21 | ANT | — | RF antenna (stamp hole or IPEX) |
| 22 | GND | — | Ground |

**Module Dimensions:** 14mm × 20mm (SMD, 1.27mm pitch stamp holes)

**Important Notes:**
- SX1268 supports full spreading factor range SF5–SF12
- Communication level is 3.3V — do not use 5V logic directly
- TXEN can be controlled via DIO2 (configured in software) or driven by MCU GPIO
- Operating frequency: 410–493 MHz (70cm amateur band: 420–450 MHz)
- See [SX1268 datasheet](https://www.semtech.com/products/wireless-rf/lora-connect/sx1268) for detailed register programming

### Quectel L76 GPS Module

| Parameter | Value |
|-----------|-------|
| Dimensions | 10.1 × 9.7 × 2.5 mm |
| Constellations | GPS + GLONASS (L76-L: GPS only) |
| Interface | UART (default 9600 baud) |
| Update Rate | 1Hz (configurable to 5Hz/10Hz) |
| Supply Voltage | 2.8V–4.3V (typ. 3.3V) |
| Acquisition | Cold start ~30s, Hot start ~1s |
| Sensitivity | -148 dBm (tracking) |

**L76 UART Pins:**
| L76 Pin | Function | Connect To |
|---------|----------|------------|
| TX | Data out | ESP32 RX GPIO |
| RX | Data in | ESP32 TX GPIO |
| VCC | Power | 3.3V |
| GND | Ground | GND |
| V_BCKP | Backup battery | Optional (for hot start) |
| FORCE_ON | Force on control | Can tie to VCC or GPIO |

## Hardware

### Design Heritage

The microcontroller section of this board is derived from the [SparkFun Thing Plus - ESP32-S3](https://github.com/sparkfun/SparkFun_Thing_Plus_ESP32-S3) (DEV-24408). The original SparkFun design provided an excellent starting point for the ESP32-S3 integration and power management circuitry.

### Key Modifications from Original SparkFun Design

- Custom form factor (not Thing Plus footprint)
- Added onboard Quectel L76 GPS module with UART interface
- Added footprint/connections for EBYTE E22-400 LoRa module (SPI)
- Removed microSD card slot
- Optimized layout for RF performance

## Repository Contents

```
/Hardware    - KiCad design files (schematic, PCB layout)
/Documents   - Datasheets, BOM, assembly notes
/Enclosure   - 3D printable enclosure files (if applicable)
```

## Firmware

This board is designed to run the [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware by Ricardo Guzman (CA2RXU).

The firmware supports:
- Complete menu system
- Message send/receive
- Weather reporting
- SmartBeacon
- Bluetooth TNC mode (Android/iOS)
- And much more...

See the [LoRa_APRS_Tracker Wiki](https://github.com/richonguzman/LoRa_APRS_Tracker/wiki) for configuration and setup instructions.

### Board Variant

A custom board variant for this hardware will be contributed to the LoRa_APRS_Tracker firmware. This variant will include:
- Pin definitions for ESP32-S3 GPIO assignments
- I2C battery monitoring via fuel gauge IC
- E22-400 LoRa module configuration (SX1268)

Until the variant is merged upstream, check this repository for a working board definition.

## Getting Started

### Hardware Requirements

- LoRanger PCB (assembled)
- EBYTE E22-400MxxS LoRa module (SPI version, choose power level based on your needs)
- Appropriate antenna for 70cm band (433 MHz)
- LiPo battery (optional, for portable operation)
- USB-C cable for programming

### Firmware Installation

1. Visit the [LoRa_APRS_Tracker releases](https://github.com/richonguzman/LoRa_APRS_Tracker/releases) or use the [Web Flasher](https://richonguzman.github.io/lora-tracker-web-flasher/installer.html)
2. Select the appropriate board variant
3. Configure your callsign and settings via the web interface or config file
4. Flash the firmware

## License Information

### Hardware

This hardware design is derived from the [SparkFun Thing Plus - ESP32-S3](https://github.com/sparkfun/SparkFun_Thing_Plus_ESP32-S3), which is released under **Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)**.

In accordance with the ShareAlike provision, this derived work is also released under **CC BY-SA 4.0**.

**You are free to:**
- **Share** — copy and redistribute the material in any medium or format
- **Adapt** — remix, transform, and build upon the material for any purpose, even commercially

**Under the following terms:**
- **Attribution** — You must give appropriate credit to both:
  - SparkFun Electronics (original Thing Plus ESP32-S3 design)
  - KJ7NYE / LoRanger project (this derived APRS tracker design)
- **ShareAlike** — If you remix, transform, or build upon the material, you must distribute your contributions under the same license as the original

Full license text: https://creativecommons.org/licenses/by-sa/4.0/

### Firmware

The [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware is licensed under **GPL-3.0** by Ricardo Guzman (CA2RXU).

## Acknowledgments

- **[SparkFun Electronics](https://www.sparkfun.com/)** — For the open source Thing Plus ESP32-S3 design that served as the foundation for the MCU section of this project
- **[Ricardo Guzman (CA2RXU)](https://github.com/richonguzman)** — For the LoRa_APRS_Tracker firmware
- **EBYTE** — For the E22 series LoRa modules
- The amateur radio and LoRa APRS community

## Legal Notice

Operation of this device on amateur radio frequencies requires a valid amateur radio license. In the United States, this includes compliance with FCC Part 97 regulations. The operator is responsible for ensuring proper identification, power limits, and authorized frequency use.

Higher power LoRa modules (30dBm and 33dBm) exceed ISM band power limits and are intended for licensed amateur radio use only.

## Contributing

Contributions are welcome! Please feel free to submit issues and pull requests.

## Contact

- **Callsign:** KJ7NYE
- **GitHub:** [Your GitHub profile link]

---

*73 de KJ7NYE*
