# LICENSE — LoRanger Tracker

SPDX-License-Identifier: CC-BY-SA-4.0

Copyright (c) 2026 KJ7NYE

This design is licensed under the Creative Commons Attribution-ShareAlike 4.0
International License (CC BY-SA 4.0). The full license text is in the
repository's root [LICENSE.md](../../LICENSE.md) and at
https://creativecommons.org/licenses/by-sa/4.0/legalcode.

This design is provided as-is, without warranty of any kind, under the
disclaimers of CC BY-SA 4.0.

Source location: https://github.com/KJ7NYE/LoRanger
(`Hardware/LoRanger/`)

## Scope

This file covers every file in this folder: schematic, PCB layout, libraries,
fabrication and assembly outputs, and the documents `TRACKER.md`,
`TRACKER_DESIGN.md` and `POWER.md`.

Third-party material in this folder stays under its owners' terms: vendor-
supplied symbols, footprints and 3D models (for example SamacSys / Component
Search Engine and JLCPCB/EasyEDA imports).

## Upstream work

This design is derived from the **SparkFun Thing Plus - ESP32-S3** (DEV-24408),
designed by **Nathan Seidle, SparkFun Electronics**, licensed under
CC BY-SA 4.0:

- Source: https://github.com/sparkfun/SparkFun_Thing_Plus_ESP32-S3

The SparkFun name and logo are used here for attribution only. LoRanger is not
affiliated with or endorsed by SparkFun Electronics.

## Modifications

Modified by KJ7NYE.

Retained from the upstream design: the ESP32-S3-WROOM-1 module and its reset,
boot and USB connections, and the microSD and Qwiic interfaces as a starting
point.

Changes from the upstream design:

- Custom form factor and layout, optimized for RF performance.
- Added an EBYTE E22-400M30S LoRa module (SX1268, 30 dBm) on SPI, with a
  load-switched, firmware-enabled supply.
- Added an ATGM336H-5N31 GPS with a W3011 chip antenna.
- Added an STK8328-C accelerometer for motion wake and inactivity detection.
- Replaced the power section entirely: removed the battery charger, fuel gauge
  and USB-C receptacle; a single regulated input from a power board; four
  isolated 3.3 V rails, with GPS, Qwiic and microSD firmware-switchable.
- Moved the Qwiic port and a 0.1" display header to their own I2C bus on the
  switched Qwiic rail.
- Replaced the board edge connectors with the LoRanger 2 × 8 power-board
  interface (J3), carrying power, USB data, I2C, a carrier ID, the power-on
  line, UART0, reset and boot.

| Date | Revision | Changes |
|---|---|---|
| 2026-10-12 | 2 | Power-board architecture: off-board power and USB, split rails, accelerometer |
| 2026-12-04 | 2.1 | J3 extended to 2 × 8 with UART0, reset and boot; separate expansion I2C bus; firmware-switched radio rail; status LED on IO8; CARRIER_ID and card-detect pull-ups on switched rails |
