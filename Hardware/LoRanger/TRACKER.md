# LoRanger Tracker Board

**Revision 2.** Not compatible with Rev 1 hardware, cables or firmware builds.

The tracker is the radio, GPS, MCU and storage half of LoRanger. It has no
battery, charger or USB-C receptacle; a power board supplies its power and its
USB port. This document covers what the tracker does and how to use it.

Part configuration, GPIO assignments, component values, layout and test points
are in [TRACKER_DESIGN.md](TRACKER_DESIGN.md). The power path and power-board
requirements are in [POWER.md](POWER.md). Project scope is in
[README.md](../../README.md).

---

## What it does

- Beacons position over LoRa APRS at up to 30 dBm (1 W) on 70 cm.
- Tracks GPS and BeiDou with an on-board chip antenna.
- Logs to microSD.
- Detects motion and stillness with an on-board accelerometer, so firmware can
  sleep when the tracker is not moving.
- Accepts add-on I2C sensors and displays on a Qwiic port and a 0.1" header.
- Identifies the attached power board, reads its telemetry, and turns it on
  and off.

| Function | Part |
|---|---|
| MCU | ESP32-S3-WROOM-1-N8 |
| Radio | EBYTE E22-400M30S (SX1268, 30 dBm) |
| GPS | ATGM336H-5N31, GPS + BeiDou, W3011 chip antenna |
| Accelerometer | LIS3DH |
| Storage | microSD |

The tracker **does not run or program without a power board.** There is no
on-tracker power switch; the power board turns it on and off.

---

## Radio

The antenna connects to the **U.FL connector on the E22 module itself**. There
is no board-side RF connector. Source a U.FL to SMA pigtail accordingly.

Never transmit without an antenna connected.

The SX1268 in the E22 supports SF12, which standard LoRa APRS uses. Rated 30 dBm
needs at least 5 V at the module; the LoRanger 2S Power board delivers about
5.1 V there. See [POWER.md](POWER.md#v_lora).

## GPS

The GPS uses the on-board W3011 chip antenna only. There is no external antenna
option. The chip antenna's omnidirectional pattern suits a tracker carried in
any orientation — on a runner's pack, in a boat, in a vehicle.

The GPS keeps its almanac and time while firmware has it powered down between
fixes, so it hot-starts on re-enable. This does not hold across a full power-off
of the tracker.

## Accelerometer

The LIS3DH can wake the MCU from deep sleep on motion, and signal inactivity so
firmware can put the tracker to sleep. Its I2C address is set by JP1.

---

## Connectors

| Ref | Connector | Purpose |
|---|---|---|
| J1 | Qwiic (JST-SH 1.0 mm, 4-pin) | Expansion I2C — add-on sensors and displays |
| J2 | 1 × 4, 0.1" header | Expansion I2C — display pinout |
| J3 | 2 × 6, 0.1" pin header | Power-board interface |
| J4 | microSD socket | Logging |

### J3 — power-board interface

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | V_SYS (+5 V in) | 2 | V_SYS (+5 V in) |
| 3 | GND | 4 | GND |
| 5 | USB D+ | 6 | USB D− |
| 7 | GND | 8 | GND |
| 9 | SDA | 10 | SCL |
| 11 | CARRIER_ID | 12 | /QON (power button) |

The power board stacks directly onto J3, board to board. There is no cabled
option.

**Input: 5.0–5.3 V, 5.5 V absolute maximum, no reverse protection.** The
stacking hardware sets the orientation; never mate the boards rotated, and never
hand-wire V_SYS. Electrical limits are in
[POWER.md](POWER.md#input--j3-power-board-interface).

Program the ESP32-S3 and open its serial console through the power board's
USB-C receptacle.

### J1 / J2 — expansion I2C

| J1 (Qwiic) | Signal | J2 (0.1") | Signal |
|---|---|---|---|
| 1 | GND | 1 | 3.3 V |
| 2 | 3.3 V | 2 | GND |
| 3 | SDA | 3 | SCL |
| 4 | SCL | 4 | SDA |

J1 and J2 are the same bus. Chain off either.

Rules for anything connected here:

- **The tracker supplies the 3.3 V.** Nothing on J1 or J2 may power that rail.
- **No boards with their own I2C buffer, isolator or rise-time accelerator.**
  They do not work behind the tracker's repeater. Ordinary sensors and
  displays do.
- **Remove pull-ups from add-on boards** where you can. Several stacked pull-ups
  overload the bus.
- **State the board's bulk capacitance on the 3.3 V rail** if it carries more
  than a few microfarads.
- For long runs near the radio, use 100 kHz and keep the cable short.

When firmware turns the expansion rail off, everything on J1/J2 powers down and
the rest of the tracker carries on.

### I2C addresses in use

| Device | Location | Address |
|---|---|---|
| LIS3DH | tracker | 0x19 (JP1 open) or 0x18 (JP1 closed) |
| BQ25798 charger | 2S power board | 0x6B |
| INA226 pack monitor | 2S power board | 0x40 |

Add-on devices must avoid these addresses.

### J4 — microSD

Firmware powers the card only while using it. With no battery on the tracker,
pulling the power board loses power instantly. Firmware should flush and close
the file after every write, so a disconnect loses at most the write in progress.

---

## Buttons

| Ref | Function |
|---|---|
| SW1 | Reset |
| SW2 | Power — turns the power board on |
| SW3 | User / BOOT |

Hold SW3 during reset to enter the bootloader. In normal operation SW3 is the
user button.

SW2 turns the power board on. Turning off is a firmware command to the power
board.

---

## Jumpers

Solder jumpers on the back of the board. Set them before stacking the power
board.

| Ref | Function | Default | Change |
|---|---|---|---|
| JP1 | LIS3DH I2C address | open (0x19) | bridge for 0x18 |
| JP2 | D2 power LED enable | closed | cut to disable |
| JP3 | microSD shell to ground | open (AC-coupled) | bridge to bond directly |
| JP4 | D3 GPS LED enable | closed | cut to disable |
| JP5 | GPS backup power | closed | cut to leave GPS backup unpowered |

Cut JP2 and JP4 for dark deployment.

Bridge JP3 only if the AC-coupled shell proves inadequate in a particular
enclosure. AC coupling is the right default for a tracker in a vehicle with its
own ground reference.

Cutting JP5 gives up hot starts after firmware powers the GPS down.

---

## Indicators

| LED | Color | Meaning |
|---|---|---|
| D2 | Green | 3.3 V MCU rail present — on whenever the power board supplies the tracker |
| D3 | Yellow | GPS 1PPS — blinks at 1 Hz once the GPS has a fix, dark otherwise |

Charge state is the power board's own STAT LED.

---

## Firmware

The tracker runs the upstream
[LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker) firmware.
Rail switching, power-board support, CARRIER_ID, the power-button sense and the
accelerometer need the
[LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker)
fork. See [README.md](../../README.md#firmware).
