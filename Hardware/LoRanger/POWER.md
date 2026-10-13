# LoRanger Power Architecture

This document describes the power path on the LoRanger tracker board, the
requirements it places on power boards, and the deliberate limitations of the
design.

Read this before connecting anything to J3.

**Status:** schematic netlisted. PCB layout is not complete. The tracker
carries no battery management, no USB-C receptacle and no input mux. See
[Why the power lives off-board](#why-the-power-lives-off-board).

**Ref designators move between netlist exports.** Connector, button, jumper and
LED refs below match the current netlist; verify any other ref against the
netlist before citing it in a build note or bringup script.

---

## Overview

```
J3 (2 × 6, from power board)
  pins 1/2 ── V_SYS ─┬─ TLV75733 ── 3.3V ──────┬─ ESP32-S3, LIS3DH
                     │                         ├─ main I2C pull-ups, TCA9517 VCCA
                     │                         ├─ CARRIER_ID and power-button pull-ups
                     │                         ├─ GPS VBAT (JP5)
                     │                         └─ D2
                     │
                     ├─ TLV75733 ── 3.3V_GPS ──┬─ ATGM336H
                     │                         └─ D3
                     │
                     ├─ TLV75733 ── 3.3V_QWIIC ┬─ J1 / J2 (expansion)
                     │                         └─ TCA9517 VCCB/EN, expansion pull-ups
                     │
                     ├─ TLV75733 ── SD_SWPWR ─── microSD (J4)
                     │
                     └─ SY6280 ── V_LORA ─────── E22-400M30S

  pins 5/6 ── USB D+/D− ─────────────────────── ESP32-S3 (IO20/IO19)
```

One input, five rails (MCU, GPS, Qwiic, microSD, radio). There is no battery, no
charger, no fuel gauge, no USB-C receptacle and no input mux on this board. All
of that is a power board's responsibility. V_SYS is the net `+5V` in the
schematic.

The power board is the tracker's only power source and its only USB port. USB
data passes through the power board unaltered to the ESP32-S3; USB power reaches
the tracker through the power board's own charger and regulator, as the same
5 V rail a pack supplies.

Power flows one way across J3. The tracker supplies nothing to the power board;
the power board powers its own telemetry.

The MCU rail is unconditionally enabled from V_SYS — there is no switch on the
tracker. GPS and Qwiic are independently firmware-switched (`EN_PWR1`/`EN_PWR2`
on IO36/IO37) for duty-cycling. The radio rail runs from V_SYS directly, not
from 3.3V, and follows the MCU rail with no separate enable.

### Why the power lives off-board

**The safety argument.** Protection functions are only meaningful when they
measure the thing they protect. A charger's thermistor on the tracker PCB reads
board temperature, not cells; a low-voltage cutoff behind connector and FET
resistance reads the wrong voltage. Energy storage lives on the power board, and
its protection lives with it.

**The radio argument.** The E22-400M30S requires 5 V for guaranteed 30 dBm
output, which a single cell cannot supply. The tracker feeds it from a regulated
system rail with one switch drop, and the 2S power board's ~5.17 V output puts
~5.1 V at the module pin (see [V_LORA](#v_lora)).

**The scope argument.** 2S packs, 12 V vehicles and solar are different power
designs. Solving them on the tracker means either a compromise or continuous
redesign. Solving them on power boards means the tracker has one input
specification, forever.

**The USB argument.** USB-C power with PD, charging and a battery all belong
together; a USB-C port on the tracker could only ever be a weak 5 V bench input
that cannot sustain transmit. With USB on the power board, one receptacle
charges the pack, powers the tracker through the charger's power path, and
carries programming data.

The cost is that a bare tracker is not a working device and cannot be
programmed. It needs a power board. See
[Known limitations](#known-limitations-and-accepted-risks).

---

## Input — J3, power-board interface

2 × 6, 0.1" shrouded and keyed box header. A stacked power board mates
directly; a cabled power board uses a 12-way IDC ribbon. The shroud prevents
reversed insertion.

| Pin | Signal | Direction | Pin | Signal | Direction |
|---|---|---|---|---|---|
| 1 | V_SYS (+5 V) | in | 2 | V_SYS (+5 V) | in |
| 3 | GND | — | 4 | GND | — |
| 5 | USB D+ | ↔ | 6 | USB D− | ↔ |
| 7 | GND | — | 8 | GND | — |
| 9 | SDA | ↔ | 10 | SCL | ↔ |
| 11 | CARRIER_ID | in | 12 | /QON | out (button) |

V_SYS uses two conductors because 28 AWG ribbon carries about 1 A per wire. D+
and D− are adjacent and guarded by GND on pins 3/4 and 7/8.

| Parameter | Value |
|---|---|
| Nominal | 5.0–5.3 V |
| Absolute maximum | 5.5 V |
| Minimum useful | ~4.5 V (below this the radio underperforms; below ~3.6 V the rails leave regulation) |
| Peak current | ~1 A |
| Input capacitance | 10 µF 25 V at J3, plus each regulator's local input capacitor |

The 5.5 V ceiling is enforced twice over: SY6280 operating maximum 5.5 V (6 V
absolute) and TLV75733 input maximum 5.5 V.

**There is no reverse-polarity or reverse-current protection on V_SYS.** The
shrouded, keyed header prevents a reversed ribbon or stacked board. A
hand-wired lead that reverses V_SYS destroys the regulators.

The 10 µF input capacitor damps hot-plug ringing: ribbon inductance resonating
with the power board's output capacitance overshoots on connection. **Place it
at J3**, not near the regulators.

Peak current budget:

| Load | Current |
|---|---|
| E22 transmit burst | 650 mA typ, 800 mA transient |
| MCU rail (WiFi AP config mode) | ~120 mA |
| GPS rail (acquisition peak) | 100 mA |
| Qwiic allowance | 100 mA |
| **Peak total** | **~1 A** |

### USB data

D+ and D− run from J3 pins 5/6 to the ESP32-S3's native USB (IO20/IO19) with no
component in between on either board. Programming, serial console and USB boot
all work through the power board's USB-C receptacle, whenever the power board is
supplying V_SYS.

There is no USB ESD protection on the tracker or on the 2S power board. A
damaged USB PHY typically still boots and still beacons, but can no longer be
flashed or reach the serial console.

### CARRIER_ID code table

The tracker fits a 10 kΩ 1 % pull-up from CARRIER_ID (IO3, ADC1) to the MCU 3.3 V
rail, plus 10 nF to ground at the pin. A power board identifies itself with one
resistor from J3 pin 11 to GND — no I2C, no negotiation. An absent power board
means an unpowered tracker, so the "no board" code exists only on a bench
supply.

| Code | R to GND | V at IO3 (10 kΩ pull-up, 3.3 V rail) | Power board |
|---|---|---|---|
| ID1 | 1.0 kΩ | 0.30 V | LoRanger 2S Power |
| ID2 | 2.0 kΩ | 0.55 V | 12 V vehicle |
| ID3 | 3.0 kΩ | 0.76 V | 1S pouch (reserved) |
| ID4 | 4.3 kΩ | 0.99 V | unassigned |
| ID5 | 5.6 kΩ | 1.18 V | unassigned |
| ID6 | 7.5 kΩ | 1.41 V | unassigned |
| ID7 | 10 kΩ | 1.65 V | unassigned |
| ID8 | 13 kΩ | 1.88 V | unassigned |
| ID9 | 18 kΩ | 2.12 V | unassigned |
| ID10 | 27 kΩ | 2.41 V | unassigned |
| — | open | 3.30 V (full scale) | none (bench supply) |

Resistor spacing widens at the high end deliberately — equal resistor steps
compress into shrinking voltage steps as R grows against a fixed pull-up, so the
ladder uses standard E24 values chosen to keep every code at least ~0.18 V from
its neighbors. Use 1 % ID resistors to hold that margin against the pull-up's own
1 % and ADC1 noise.

### Power-board telemetry

The power board's I2C devices sit on the tracker's main bus (pins 9/10), whose
2.2 kΩ pull-ups are on the tracker's MCU 3.3 V rail. The power board powers
those devices from its own supply and fits no pull-ups.

Because the bus is pulled up whenever the tracker runs, **power-board telemetry
must be powered whenever the power board's output is on.** A telemetry device
left unpowered while the tracker runs is back-fed through SDA/SCL. The reverse
case — telemetry powered, tracker off — is harmless: the bus has no pull-up
source and the devices are open-drain.

Telemetry is readable whenever the tracker runs. The Qwiic rail does not need to
be on.

### Power control — pin 12

There is no power switch on the tracker. On/off belongs to the power board.

Pin 12 is the power board's power-on input, active low. On the 2S power board it
is the charger's /QON, which brings the board out of ship mode; power-off is a
firmware command to the power board over I2C.

SW2, the power button, pulls pin 12 low through one half of D1, a BAT54C
common-cathode Schottky pair. The other half pulls `~PWRBTN` (IO4) low, so
firmware sees the press. IO4 has a 10 kΩ pull-up to the MCU rail and 1 µF to
ground; it is RTC-capable, so the button can wake the MCU from deep sleep.

**The tracker fits no pull-up and no capacitor on pin 12.** The power board's
own pull-up is the only one. A pull-up to the tracker's 3.3 V would hold /QON
low whenever the tracker is unpowered — which is exactly ship mode — and wake
the power board immediately after every power-off. D1 isolates pin 12 from the
tracker's rail and from IO4's pull-up when the button is released.

**Never drive pin 12 directly from a GPIO.** With the tracker unpowered, the
GPIO's ESD clamp holds the line low, and on the 2S power board a long-held /QON
triggers a system power reset.

---

## Rails

| Rail | Source | Loads |
|---|---|---|
| V_SYS (`+5V`) | J3 pins 1/2 | four LDOs, radio load switch |
| 3.3V | TLV75733 | ESP32-S3, LIS3DH, main I2C pull-ups, TCA9517 VCCA, CARRIER_ID and power-button pull-ups, GPS VBAT via JP5, D2 |
| 3.3V_GPS | TLV75733 | ATGM336H VCC and ON/OFF, D3 |
| 3.3V_QWIIC | TLV75733 | J1 / J2 (expansion), TCA9517 VCCB and EN, expansion I2C pull-ups |
| V_LORA | SY6280 from V_SYS | E22-400M30S |
| SD_SWPWR | TLV75733 from V_SYS | microSD socket (J4), SPI pull-ups, 10 kΩ bleeder |

**PS ref-to-rail mapping has shifted across netlist exports** — verify against
the current netlist before using one in a build note.

### Four 3.3 V rails

Splitting the 3.3 V supply buys three things (the fourth split, for microSD, is
covered under [SD_SWPWR](#sd_swpwr)):

**Isolation.** The GPS front end and the radio do not share a regulator with the
MCU's switching load.

**Fault containment.** The Qwiic rail leaves the board on cables to external
loads. A short or misbehaving sensor trips its own regulator's current limit and
thermal shutdown instead of browning out the ESP32 mid-beacon.

**Thermal.** At a 1.9 V drop, one regulator carrying everything would dissipate
up to 0.34 W in a SOT-23-5. Split, the MCU rail sees 0.11 W typical (0.23 W in
WiFi AP config mode) and the GPS rail 0.05 W typical, 0.19 W at the 100 mA
acquisition peak. Copper pour under each tab regardless.

The MCU rail is unconditionally enabled from V_SYS. GPS and Qwiic are
independently firmware-switched via `EN_PWR1` (IO36) and `EN_PWR2` (IO37), each
with a 100 kΩ pulldown so the rail is off until firmware raises it.

### Expansion bus isolation

J1 and J2 sit on a separate I2C segment behind a TCA9517 repeater. Its A side
is the main bus (VCCA on the MCU rail); its B side is the expansion segment
(VCCB and EN on 3.3V_QWIIC), with its own 2.2 kΩ pull-ups to the Qwiic rail.

The TCA9517's logic and I/O run from VCCB. When IO37 drops the Qwiic rail, the
whole repeater is unpowered, its pins go high-impedance, and the expansion
segment sits at 0 V with its devices. The main bus stays up for the LIS3DH and
the power board, and nothing back-feeds the expansion devices through SDA/SCL.
Firmware sees one bus on IO40/IO41 whenever the Qwiic rail is on.

### Rail-switching rules for firmware

Turning a rail off does not stop the ESP32 driving the signals into it. Any pin
held high into an unpowered rail powers the device through its ESD diodes.

- **GPS.** Before dropping `EN_PWR1`, set IO38 (ESP TX → GPS RXD) to input or
  drive it low. UART TX idles high and otherwise powers the ATGM336H through
  RXD.
- **microSD.** Before dropping IO18, set the SD SPI pins to input or drive them
  low. Otherwise the card and its pull-ups are fed through the bus, and the
  power cycle that recovers a hung card does not happen.
- **Qwiic.** No rule. The TCA9517 isolates the expansion segment in hardware.

Rail switching is fork-only code, so upstream firmware is unaffected.

**Output capacitance limits.** Verify effective COUT against the regulator
datasheet before changing bulk on any rail. The Qwiic rail is the one to watch:
it carries the tracker's own bulk and any daisy-chained sensor boards. **Sensor
boards must state their Qwiic-rail bulk capacitance.**

### V_LORA

**A load switch, not a regulator.** The E22 sees V_SYS minus one switch drop and
the interface's resistance.

| Source | At J3 | At the module pin |
|---|---|---|
| LoRanger 2S Power, ~5.17 V | ~5.15 V | **~5.1 V** |
| Power board at 5.0 V | ~4.98 V | **~4.93 V** |

Ebyte specifies ≥5 V for guaranteed 30 dBm. A power board regulating above
~5.07 V clears it; the 2S power board's ~5.17 V does, with ~100 mV of margin for
ribbon length and transmit sag. A power board at exactly 5.0 V lands short of
the guarantee.

The SY6280's 3.9 kΩ ISET resistor sets a nominal 1.74 A limit with ±25 %
tolerance, so 1.31–2.18 A. The low corner clears the module's transmit transient
with margin. Its enable is hardwired to 3.3 V: the radio rail follows the main
rail with no firmware involvement.

What the switch buys, given it never switches: a 1.74 A fault limit (the radio's
only over-current protection), inrush control into roughly 30 µF of local bulk,
and reverse blocking with no body diode so V_LORA cannot back-feed V_SYS on
shutdown. It costs 80 mΩ, or 52 mV at a 650 mA transmit burst.

### SD_SWPWR

A fourth TLV75733 instance, fed from V_SYS. Enable is IO18 with a 100 kΩ
pulldown, so the card is unpowered until firmware raises it. A 10 kΩ ×4 array
pulls up the four SD SPI lines to SD_SWPWR.

**SD cards lock up, and a power cycle is the only recovery.** Without
independent enable, a hung card takes the board down with it. A shorted or
counterfeit card relies on the LDO's internal foldback limit.

A 10 kΩ bleeder from SD_SWPWR to ground discharges the rail when disabled, with
a time constant of about 0.1 s against its 10 µF bulk. Hold the rail off for at
least 0.5 s before re-enabling. The bleeder draws 0.33 mA while the rail is on.

---

## Quiescent draw

With no power board the tracker is unpowered. The figures below are what a
power board supplies whenever its output is on and firmware has GPS, Qwiic and
microSD switched off:

| Load | Current at 5.17 V |
|---|---|
| MCU LDO active | 25 µA typ |
| GPS, Qwiic and microSD LDOs, all off | ~1 µA total |
| TCA9517 | 0 (unpowered with the Qwiic rail) |
| **Total** | **~26 µA** |

Roughly 0.6 mAh per day, excluding the ESP32-S3, GPS backup and E22 sleep
currents. Storage draw is a power-board concern: the 2S power board's ship mode
disconnects the pack and the tracker with it.

---

## Power board requirements

Any power board must meet these. Each is enforced by a part on the tracker or by
a failure mode that has no other mitigation.

### Electrical

| Requirement | Value | Why |
|---|---|---|
| Output voltage | 5.0–5.3 V | rated 30 dBm needs ≥5 V at the module pin, ~70 mV below the power board's output. Target ~5.1–5.2 V. |
| Absolute maximum | **5.5 V** | SY6280 and TLV75733 both stop there |
| Peak current | ≥1 A | transmit burst plus system plus Qwiic allowance |
| Transient response | 800 mA steps | E22 transmit is pulsed at packet rate |
| Local bulk | at the regulator output | the interface is inductance the tracker cannot damp |
| Connector | 2 × 6, 0.1", keyed (box header or IDC socket) | pinout as in [Input](#input--j3-power-board-interface) |

### Functional

- **USB.** The power board carries the system's USB-C receptacle and passes D+/D−
  straight to pins 5/6. It must supply V_SYS whenever USB is connected, so the
  tracker can always be programmed.
- **CARRIER_ID.** One 1 % resistor from pin 11 to GND, fitted on every build.
- **Power-on input.** Pin 12 turns the power board's output on when pulled low.
  The power board provides the line's only pull-up.
- **Telemetry supply.** Power telemetry devices from the power board's own
  supply, live whenever the output is on. See
  [Power-board telemetry](#power-board-telemetry).
- **I2C.** Fit no pull-ups. State any I2C addresses used.

### Safety

**Safety-critical functions must operate with the tracker's MCU dead, and must
not depend on I2C.** The tracker cannot protect cells it cannot measure, and it
will not try.

The power board owns, or requires of its pack: cell protection, over-current
limiting, low-voltage cutoff, and charge thermal qualification. The 2S power
board meets this with protected packs (PCM) and a strap-configured charger with
JEITA qualification.

### Intended power boards

**[LoRanger 2S Power](../PowerBoards/LoRanger_2S_Power/LoRanger_2S_Power.md)** (ID1). Protected 2S lithium-ion
pack, charged from USB-C PD (5–15 V) or an auxiliary DC or solar input, with a
fixed ~5.17 V output and ship-mode power control.

**12 V vehicle** (ID2). Buck from vehicle power with input protection sized for
load dump, a fuse and reverse protection, for sweep vehicles, safety boats and
jetboat race support.

Switching regulators are permitted on power boards and prohibited on the
tracker. A switcher on a separate, shielded board is a manageable noise problem;
one on the same PCB as a 70 cm receiver and a GPS front end is not.

---

## Known limitations and accepted risks

### The tracker is not a standalone device

Without a power board the tracker has no power and no USB. It cannot run or be
programmed on its own. Bench work needs a power board, or a 5 V bench supply on
J3 pins 1/2 with no USB.

### Hot-unplug is instant power loss

Disconnecting J3 kills the board immediately — no graceful shutdown, and the
microSD may be mounted. Hold-up capacitance is not a practical fix at these
currents.

**Mitigate in firmware:** flush and close after every microSD write rather than
holding the card open.

### No reverse protection on V_SYS

There is no blocking FET between J3 and the regulators. The keyed, shrouded
header is the protection; a hand-wired lead with V_SYS reversed destroys the
board.

### No on-board supply telemetry

No fuel gauge, no temperature sensor, no supply sense. The rail is always the
power board's regulated ~5 V; pack and input state come from the power board
over I2C. The LIS3DH accelerometer is the only on-board I2C device.

### No USB ESD protection

D+ and D− run from the power board's receptacle to the ESP32-S3 with no ESD
array on either board. This is consistent with the SparkFun Thing Plus lineage
this board derives from and with most ESP32 development boards. The risk is real
but low-consequence: a damaged PHY typically still boots and beacons.

### Expansion-bus restrictions

The TCA9517's B side holds a buffered low of about 0.5 V. It cannot drive
another static-offset buffer or a device with rise-time accelerators, so Qwiic
boards that carry their own I2C buffer, isolator or accelerator do not work on
J1/J2. Ordinary sensors and displays do.

### No switching regulators, so no direct solar or vehicle input

The tracker accepts only regulated 5 V. Solar and vehicle power belong on power
boards, where switchers are permitted — the 2S power board already accepts a
small solar panel on its auxiliary input, with MPPT.

---

## Bench verification

**Test points need to exist first — see [TRACKER.md](TRACKER_DESIGN.md#test-points).**
The current schematic has none placed, so every item below describes what to
measure, not where.

1. **Rails at idle.** 5.17 V on J3 pins 1/2. Confirm V_SYS, the 3.3 V rails
   (GPS, Qwiic and microSD only with their enables high), and V_LORA ≈ 5.1 V.
2. **Hot-plug ring.** Scope V_SYS at the regulators while connecting a power
   board through the longest intended ribbon. Overshoot must stay well under
   5.5 V.
3. **Hot-unplug.** Scope V_SYS while pulling J3 under load and confirm a clean
   decay with no ring.
4. **Radio rail under transmit.** Scope V_LORA during a transmit burst. Sag below
   ~5.0 V means the power board's transient response or the ribbon is
   inadequate, not the tracker.
5. **GPS rail isolation.** Confirm 3.3V_GPS holds during a transmit burst and
   during WiFi AP mode, with `EN_PWR1` high.
6. **GPS/Qwiic independent switching.** Confirm `EN_PWR1` and `EN_PWR2`
   independently gate their rails while the MCU rail stays up.
7. **Rail-off back-power.** With firmware's rail-off sequence, confirm 3.3V_GPS
   and SD_SWPWR fall to 0 V and stay there, and that D3 stays dark.
8. **USB through the power board.** Flash the ESP32-S3 and open the serial
   console through the power board's USB-C receptacle.
9. **Power-board telemetry.** Read the power board's I2C devices with the Qwiic
   rail off.
10. **Expansion isolation.** With the Qwiic rail off, confirm 3.3V_QWIIC and the
    J1/J2 SDA/SCL lines sit at 0 V while the main bus idles high. With it on,
    confirm a device on J1 enumerates and the B-side low is about 0.5 V.
11. **CARRIER_ID.** Confirm the IO3 reading decodes the fitted power board.
12. **Power button.** Confirm SW2 turns the power board on and IO4 reads the
    press. Command power-off and confirm the board stays off.

---

## Reference

### Key values

| Item | Value |
|---|---|
| Radio rail current limit | 3.9 kΩ → 1.74 A nominal, 1.31–2.18 A |
| microSD pull-ups | 10 kΩ ×4 array, on SD_SWPWR |
| microSD bleeder | 10 kΩ to GND |
| CARRIER_ID pull-up | 10 kΩ 1 %, to MCU 3.3 V, 10 nF at IO3 |
| Main I2C pull-ups | 2.2 kΩ, on MCU 3.3 V |
| Expansion I2C pull-ups | 2.2 kΩ, on 3.3V_QWIIC |
| Power-button sense | IO4, 10 kΩ to MCU 3.3 V, 1 µF |
| Rail enable pulldowns | 100 kΩ (GPS, Qwiic, microSD) |
| V_SYS input cap | 10 µF 25 V, at J3 |
