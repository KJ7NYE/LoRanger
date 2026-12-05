# LoRanger Tracker Board

**Revision 2.1.** Mates with Rev 2 power boards. Not compatible with Rev 1
hardware, cables or firmware builds.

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
- Accepts add-on I2C sensors and displays on a Qwiic port and a 0.1" header, on
  their own I2C bus.
- Identifies the attached power board, reads its telemetry, and turns it on
  and off.
- Exposes its serial port, reset and boot lines on J3 for LoRanger Station.

| Function | Part |
|---|---|
| MCU | ESP32-S3-WROOM-1-N8 |
| Radio | EBYTE E22-400M30S (SX1268, 30 dBm) |
| GPS | ATGM336H-5N31, GPS + BeiDou, W3011 chip antenna |
| Accelerometer | Sensortek STK8328-C |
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

The radio has its own switched rail. Firmware turns it on at startup; it is off
through reset and boot, in deep sleep, and whenever the MCU is not running.

## GPS

The GPS uses the on-board W3011 chip antenna only. There is no external antenna
option. The chip antenna's omnidirectional pattern suits a tracker carried in
any orientation — on a runner's pack, in a boat, in a vehicle.

The GPS keeps its almanac and time while firmware has it powered down between
fixes, so it hot-starts on re-enable. This does not hold across a full power-off
of the tracker.

## Accelerometer

The STK8328-C accelerometer can wake the MCU from deep sleep on motion, and
signal inactivity so firmware can put the tracker to sleep. Its I2C address is
set by JP1.

---

## Connectors

| Ref | Connector | Purpose |
|---|---|---|
| J1 | Qwiic (JST-SH 1.0 mm, 4-pin) | Expansion I2C — add-on sensors and displays |
| J2 | 1 × 4, 0.1" header | Expansion I2C — display pinout |
| J3 | 2 × 8, 0.1" pin header | Power-board interface, serial port |
| Card1 | microSD socket | Logging |

### J3 — power-board interface

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | V_SYS (+5 V in) | 2 | V_SYS (+5 V in) |
| 3 | GND | 4 | GND |
| 5 | USB D+ | 6 | USB D− |
| 7 | GND | 8 | GND |
| 9 | SDA | 10 | SCL |
| 11 | CARRIER_ID | 12 | /QON (power button) |
| 13 | AUX_TX (UART0 TX out) | 14 | AUX_RX (UART0 RX in) |
| 15 | ESP_RST (EN) | 16 | USRBTN (IO0) |

The power board stacks directly onto J3, board to board. There is no cabled
option. Portable power boards use a 2 × 6 connector and mate on pins 1–12;
pins 13–16 are for LoRanger Station.

**Input: 5.0–5.3 V, 5.5 V absolute maximum, no reverse protection.** The
stacking hardware sets the orientation; never mate the boards rotated, and never
hand-wire V_SYS. Electrical limits are in
[POWER.md](POWER.md#input--j3-power-board-interface).

Program the ESP32-S3 and open its serial console through the power board's
USB-C receptacle.

Pins 13–16 let LoRanger Station run KISS over the tracker's UART0, reset it,
and put it into serial download mode to reflash it. For bench access to UART0
without a Station, connect a 3.3 V USB-serial adapter to pins 13/14 and a ground
pin.

### J1 / J2 — expansion I2C

| J1 (Qwiic) | Signal | J2 (0.1") | Signal |
|---|---|---|---|
| 1 | GND | 1 | GND |
| 2 | 3.3 V | 2 | 3.3 V |
| 3 | SDA | 3 | SCL |
| 4 | SCL | 4 | SDA |

J2 follows the common 0.96" OLED display pinout. J1 and J2 are the same bus,
separate from the tracker's main I2C bus. Chain off either.

Rules for anything connected here:

- **The tracker supplies the 3.3 V.** Nothing on J1 or J2 may power that rail.
- **Remove pull-ups from add-on boards** where you can. Several stacked pull-ups
  overload the bus.
- **State the board's bulk capacitance on the 3.3 V rail** if it carries more
  than a few microfarads.
- For long runs near the radio, use 100 kHz and keep the cable short.

When firmware turns the expansion rail off, everything on J1/J2 powers down and
the rest of the tracker carries on. A faulty add-on can hang only the expansion
bus, not the accelerometer or power-board telemetry.

### I2C addresses in use

Main bus (not reachable from J1/J2):

| Device | Location | Address |
|---|---|---|
| STK8328-C accelerometer | tracker | set by JP1 — see [TRACKER_DESIGN.md](TRACKER_DESIGN.md#accelerometer) |
| BQ25798 charger | 2S power board | 0x6B |

The expansion bus has no devices of its own. Add-on devices need only avoid each
other's addresses.

### Card1 — microSD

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
| JP1 | Accelerometer I2C address | 1–2 bridged (SA0 low) | cut 1–2 and bridge 2–3 for the other address |
| JP2 | D2 status LED enable | closed | cut to disable |
| JP3 | D3 GPS LED enable | closed | cut to disable |
| JP4 | GPS backup power | closed | cut to leave GPS backup unpowered |

Cut JP2 and JP3 for dark deployment.

Cutting JP4 gives up hot starts after firmware powers the GPS down.

---

## Indicators

| LED | Color | Meaning |
|---|---|---|
| D2 | Green | Status — driven by firmware to show on, low power and sleep; dark in deep sleep and with the MCU unpowered |
| D3 | Yellow | GPS 1PPS — blinks at 1 Hz once the GPS has a fix, dark otherwise |

Charge state is the power board's own STAT LED.

---

## Firmware

The tracker's GPS, radio, Qwiic and microSD rails are all firmware-enabled, so
the firmware build must use a board definition that raises them. The
[LoRa_FieldOps_APRS_Tracker](https://github.com/KJ7NYE/LoRa_FieldOps_APRS_Tracker)
fork of [LoRa_APRS_Tracker](https://github.com/richonguzman/LoRa_APRS_Tracker)
carries the LoRanger board definition, along with power-board support,
CARRIER_ID, the power-button sense, the status LED and the accelerometer. See
[README.md](../../README.md#firmware).
