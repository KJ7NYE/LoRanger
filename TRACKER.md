# LoRanger Tracker Board

Board-level reference for the tracker: hardware summary, pin assignments,
connectors, jumpers, indicators, and test points.

Power architecture, rails, and carrier requirements are in [POWER.md](POWER.md).
Project scope and the tracker/carrier split are in [README.md](README.md).

**Revision 2.** Not interchangeable with Rev 1 — see
[Rev 1 compatibility](#rev-1-compatibility).

---

## Hardware summary

| Function | Part | Notes |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N8 | 8 MB flash, no PSRAM — IO35–IO37 committed (mux status, GPS/Qwiic enables) |
| Radio | EBYTE E22-400M30S | SX1268, 30 dBm (1 W), module U.FL antenna |
| GPS | ATGM336H-5N31 | UART, W3011 chip antenna |
| Input mux | TPS2117DRL | 2-input priority mux, 20 mΩ, 4 A |
| Regulators | 4 × TLV75733PDBVR | MCU, GPS, Qwiic, and microSD 3.3 V rails |
| Load switch | 1 × SY6280AAC | radio rail only |
| Accelerometer | LIS3DH(TR) | I2C, INT1→IO2, INT2→IO42, address set by JP2 |
| Storage | microSD | SPI, switched power |

Single-sided assembly — everything above is on the front; test points and solder
jumpers are on the back. Part count pending re-verification after the connector
changes below.

There is **no battery, charger, fuel gauge, or temperature sensor** on this
board. All of that lives on a carrier. The LIS3DH accelerometer is the only
on-board I2C device; everything else on the bus is expansion.

### Radio

The SX1268 is required rather than the LLCC68 used in E220-series modules,
because standard LoRa APRS uses SF12 and the LLCC68 only supports SF5–SF11.

The antenna connection is the **U.FL connector on the E22 module itself** — there
is no board-side RF connector. Source a U.FL to SMA pigtail accordingly.

The module sees roughly 4.93 V on either input. See [POWER.md](POWER.md).

### GPS

The ATGM336H uses the **W3011 chip antenna only**. There is no U.FL option and no
external antenna path. The chip antenna was chosen for its omnidirectional
pattern, which suits a tracker whose orientation is unpredictable — on a runner's
pack, in a boat, in a vehicle.

Antenna matching is provisioned as a pi network: a 0 Ω series resistor with two
DNP shunt capacitors, available for tuning at bringup. Ref designators on this
network shift between schematic exports — check the current netlist rather than
citing one here.

### Accelerometer

LIS3DH, on the shared I2C bus (SDA/IO40, SCL/IO41) alongside the Qwiic
connectors. INT1 (IO2) and INT2 (IO42) are wired for wake and inactivity
detection — IO2 is RTC-capable, so it can wake the MCU from deep sleep. SA0/SDO
address selection is JP2, a solder jumper on the back.

---

## ESP32-S3 GPIO assignments

| Function | GPIO | Module pin |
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
| **GPS (ATGM336H, UART)** | | |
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
| **Accelerometer (LIS3DH, I2C)** | | |
| INT1 (wake, RTC-capable) | IO2 | 38 |
| INT2 (inactivity) | IO42 | 35 |
| **Power switching** | | |
| GPS rail enable (`EN_PWR1`) | IO36 | 29 |
| Qwiic rail enable (`EN_PWR2`) | IO37 | 30 |
| **Other** | | |
| User / BOOT button | IO0 | 27 |
| Mux source status (`/Src`) | IO35 | 28 |
| System rail sense | IO1 | 39 |
| Carrier ID | IO3 | 15 |
| Reset | EN | 3 |

Unused and available: **IO4, IO5, IO8, IO45, IO46, TXD0, RXD0.**

IO45 and IO46 are strapping pins — avoid unless you understand the boot
implications.

Of the free pins, **IO4, IO5, and IO8 are ADC1 channels.** ADC2 shares hardware
with the WiFi radio and cannot be read while WiFi is active, so ADC1 pins are
the scarce resource. IO2 and IO3 were also ADC1 but are now spoken for by the
accelerometer interrupt and Carrier ID respectively.

Schematic and layout use PICO/POCI nomenclature. Firmware macros may retain the
legacy MOSI/MISO names internally.

### IO35 — mux source status

Open-drain output from the TPS2117, pulled up 100 kΩ to 3.3 V.

| State | Meaning |
|---|---|
| High | VIN1 selected — running on USB |
| Low | VIN1 not in use — running on carrier power, or both channels off |

Also pulled low during the mux's thermal shutdown, so a low reading with no
carrier attached is a fault indication rather than a source indication.

Upstream firmware does not read this pin.

### IO1 — system rail sense

A 200 kΩ / 200 kΩ divider from V_SYS with a 100 nF filter, so the ADC reads half
the system rail. **2.5 V at a 5.0 V system rail**, comfortably inside ADC1 range.

**This is not a battery voltage.** It reads the regulated rail downstream of the
mux, so it tells you the supply is present and roughly what it is — not the state
of charge of anything. Pack telemetry comes from the carrier over I2C.

### Carrier ID

A resistance-coded identifier read on IO3 (ADC1), so firmware can tell which
carrier is attached without I2C and without negotiation.

The tracker fits a **10 kΩ 1 % pull-up to the MCU 3.3 V rail** — not the Qwiic
rail, so ID works with only the power path connected — plus 10 nF to ground at
the ADC pin. The carrier fits one resistor to GND. Full code table in
[POWER.md](POWER.md).

An absent carrier reads full scale, which is a defined code rather than a float.

---

## Connectors

| Ref | Connector | Purpose |
|---|---|---|
| USB1 | USB-C | Programming and bench power |
| J1 | 5-pin, 0.1" header | Carrier power and ID — stacked path |
| J2 | JST-PH 2.0 mm, **5-pin** | Carrier power and ID — cabled path |
| J3 | Qwiic (JST-SH 1.0 mm, 4-pin) | I2C — cabled path |
| J4 | 4-pin, 0.1" header | I2C — stacked path / display |
| J5 | Qwiic (JST-SH 1.0 mm, 4-pin) | I2C — cabled path, addon sensors |
| J6 | microSD socket | Logging |

A carrier uses **either** the stacked pair (J1 + J4) **or** the cabled pair
(J2 + J3), never both. Two parallel conductor sets share current undefinedly and
form a ground loop. Nothing enforces this electrically; populate one path per
carrier. J5 is independent of that choice — a second cabled Qwiic port for
addon sensors regardless of which power path a carrier uses.

### J1 / J2 — carrier power and ID

Identical pinout on both.

| Pin | Net |
|---|---|
| 1 | GND |
| 2 | CARRIER_ID |
| 3 | **V_AUX** |
| 4 | RESERVED — no connect |
| 5 | GND |

**Power is on the centre pin on both connectors.**

On J2 the JST-PH housing key is centred on both the 3-pin and 5-pin parts, so a
smaller PH housing cannot enter a 5-pin header at any offset. Smaller pigtails are
mechanically excluded.

J1 (the 0.1" header) has no keying. Reversal maps 1↔5, 2↔4, 3↔3 — GND to GND,
V_AUX to V_AUX, and CARRIER_ID onto the reserved pin. A lost ID reading, not a
damaged part.

**Pin 4 stays fitted and unconnected.** A four-pin GND / ID / V_AUX / GND
arrangement would reverse V_AUX directly onto an ADC input, and on 0.1" would
share a pin count with the I2C header, making a cross-mate possible.

J1 and J2 accept **5.0 V nominal, 5.5 V absolute maximum.** There is no reverse
blocking on this input: a correctly-mated cable wired backwards destroys the mux.

### J3 / J4 / J5 — I2C

All connect to the same bus and the same rail (3.3V_QWIIC).

J3 is Qwiic for cabled carriers and sensor boards. J5 is a second, identical
cabled Qwiic port for addon sensors — chain off the far end of J3, or use J5
directly. J4 is the 0.1" stacked path, and its pin order is deliberately
**not** Qwiic order — it's wired to match the RAK Wireless OLED module's pinout
(VCC/GND swapped relative to J3/J5, SDA/SCL swapped too). The LilyGo L206 is
also confirmed pin-compatible. **Sourcing an AliExpress OLED clone instead of
one of these two is not safe to assume compatible** — check the specific
module's pin order against J4 before wiring one up; a mismatched clone will
short 3.3V to GND or swap the I2C lines.

**The Qwiic rail is supplied by the tracker.** A carrier passes it through and
must not source it, or two regulators fight on one rail.

Two Qwiic connectors (J3, J5) are fitted on the tracker itself, so a cabled
carrier no longer needs to provide a straight-through pair — J5 is already the
second port for chaining a display or sensor.

### I2C addresses

The LIS3DH accelerometer is the only on-board device; everything else on the
bus is expansion. Bus pull-ups are 2.2 kΩ on the Qwiic 3.3 V rail. **Resistor
ref designators on this net have moved between schematic revisions — verify
against the current netlist rather than citing one here.**

Qwiic peripherals frequently carry their own pull-ups; stacking several drops the
effective pull-up below what the bus wants. **Depopulate the pull-ups on carriers
and external Qwiic boards** rather than adding more. Carriers ship with theirs
depopulated by default and silkscreened to say so.

For off-board runs with a switching regulator and a pulsed 1 A conductor in the
same bundle, prefer 100 kHz over 400 kHz and keep the cable short.

---

## Buttons

| Ref | Function | Net |
|---|---|---|
| SW1 | Reset | EN, with 10 kΩ pull-up and 100 nF |
| SW2 | User / BOOT | IO0, with 10 kΩ pull-up and 100 nF |

Hold SW2 during reset to enter the bootloader. In normal operation IO0 is the
user button.

---

## Jumpers

All on the back side. Solder jumpers only — no headers, no assembly cost.

| Ref | Function | Default |
|---|---|---|
| JP1 | USB shell to ground bond | open (AC-coupled via C3, 1000 pF) |
| JP2 | LIS3DH SA0/SDO I2C address select | open |
| JP3 | D1 (3.3 V rail LED) disable | **closed** |
| JP4 | microSD shield to ground bond | open (AC-coupled via C21, 1000 pF) |
| JP5 | D2 (GPS 1PPS LED) disable | **closed** |
| JP6 | GPS VBAT tap, for hot-start retention | open |

**There is no on-tracker main power switch.** The MCU rail is unconditionally
enabled whenever V_SYS is present — from USB or from a carrier. The on/off
switch lives on the carrier (e.g. S1 on the 2S carrier, gating its own
converter's enable — see [CARRIER-2S.md](CARRIER-2S.md)), not here. GPS and
Qwiic are the only rails the tracker itself switches, via IO36 and IO37.

**JP6** ties the GPS module's VBAT pin to a tap point rather than leaving it
floating, for hot-start position retention across a power cycle — previously an
open item.

The two LED jumpers exist for dark deployment — cut to disable an indicator
permanently.

The shield jumpers let you bond the USB and microSD shells directly to ground if
the AC coupling proves inadequate in a particular enclosure. Default is
AC-coupled, which is the usual choice for a board that may be in a vehicle with
its own ground reference.

---

## Indicators

| LED | Color | Meaning | Series resistor | Disable jumper |
|---|---|---|---|---|
| D1 | Yellow | 3.3 V MCU rail present | R17, 1 kΩ | JP3 |
| D2 | Green | GPS 1PPS | R20, 1 kΩ | JP5 |

D2 is driven from the GPS rail and sinks through the module's PPS output, so it
blinks at 1 Hz once the GPS has a fix and is dark otherwise.

Neither LED tells you which input is supplying the board. That information is on
IO35, not on an indicator.

D1 tracks the MCU 3.3 V rail directly, which is on whenever V_SYS is present —
from USB or from a carrier. There's no tracker-side switch for it to reflect.

---

## Test points

**None are currently placed.** The latest schematic has no TP components at
all — the TP1–TP12 set previously documented here (and the bringup procedure in
[POWER.md](POWER.md) that scopes them) refers to an earlier revision. Test
points need to be re-added before the bench verification procedure is usable
again; treat that procedure as a template for what to measure, not a set of
existing ref designators.

**A stacked carrier will also cover the back of the board**, so wherever test
points land, either the mux verification set moves to the front face, or the
stack has to come apart for any measurement. Unresolved regardless of
numbering.

---

## Pending changes

Timely — boards are not ordered.

| Item | Status |
|---|---|
| Test points | **not placed** — none exist in the current schematic |
| Test point access on a stacked carrier | unresolved |
| PS5 (radio) enable to a switchable GPIO | **blocked** — IO36/IO37 are now spoken for by GPS/Qwiic enables |
| AliExpress OLED clones on J4 | verify pin order per module before wiring |
| Mounting hole pattern | now a shared interface with carriers; fix it |
| Antenna-versus-connector axis | GPS at one end, carrier connectors at the other, so carriers can truncate cleanly |

**PS5 enable is still hardwired to the 3.3 V MCU rail** — the radio rail comes
up whenever the MCU rail does, with no firmware control. The previous plan to
move it to a spare GPIO (IO36 or IO37) no longer has a home: both pins are now
committed to `EN_PWR1` (GPS) and `EN_PWR2` (Qwiic). Power-cycling a hung SX1268
or inhibiting transmit on a low rail needs a different pin, or stays
unavailable.

Resolved since the last pass: Carrier ID is assigned (IO3); J3/J5 duplication
is intentional, not a consolidation target, now that both are populated Qwiic
ports; J4's pin order is confirmed intentional (RAK OLED compatibility, not an
open question).

---

## Rev 1 compatibility

**Rev 1 and Rev 2 are different boards, not populate options.** Do not mix
hardware, cables, or firmware builds.

The changes that will silently misbehave rather than obviously fail:

- **J1 reversed direction.** Rev 1's J1 sourced pack voltage; Rev 2's sinks
  regulated 5.0 V. The connector is also a different pin count.
- **IO1 scale.** Rev 1 read a 3.0–4.2 V pack through a 2:1 divider; Rev 2 reads a
  5.0 V rail through the same divider. A Rev 1 build reports a nonsense battery
  voltage and treats a healthy board as overcharged.
- **Test point numbering was reused** on earlier Rev 2 schematics, so a Rev 1
  bringup procedure applied to one of those boards measured the wrong things.
  The current schematic has no test points placed at all — see
  [Test points](#test-points).
- **IO35 is now the mux status line**, and was free on Rev 1.

Rev 1's on-board charger, fuel gauge, temperature sensor, supervisor, protection
FETs, and pack fuse do not exist on Rev 2. The LIS3DH accelerometer is the only
I2C device on Rev 2; Rev 1 had none.
