# LoRanger Tracker Board

Board-level reference for the tracker: hardware summary, pin assignments,
connectors, jumpers, indicators, and test points.

Power architecture, rails, and power-board requirements are in
[POWER.md](POWER.md). Project scope and the tracker/power-board split are in
[README.md](README.md).

**Revision 2.** Not compatible with Rev 1 hardware, cables or firmware builds.

**Ref designators move between netlist exports.** Connector, button, jumper and
LED refs below match the current netlist; verify any other ref against the
netlist before citing it.

---

## Hardware summary

| Function | Part | Notes |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N8 | 8 MB flash, no PSRAM — IO36–IO37 committed (GPS/Qwiic enables) |
| Radio | EBYTE E22-400M30S | SX1268, 30 dBm (1 W), module U.FL antenna |
| GPS | ATGM336H-5N31 | UART, W3011 chip antenna |
| Regulators | 4 × TLV75733PDBVR | MCU, GPS, Qwiic, and microSD 3.3 V rails |
| Load switch | 1 × SY6280AAC | radio rail only |
| Accelerometer | LIS3DH(TR) | I2C, INT1→IO2, INT2→IO42, address set by JP1 |
| I2C repeater | TCA9517 | isolates the expansion ports when the Qwiic rail is off |
| Storage | microSD | SPI, switched power |
| Power-board interface | 2 × 6, 0.1" shrouded | power in, USB data, I2C, ID, power button |

Single-sided assembly — everything above is on the front; test points and solder
jumpers are on the back. **The ESP32-S3 module and the E22 are fitted by hand
after assembly**; both are DNP in the assembly BOM.

There is **no battery, charger, fuel gauge, temperature sensor, supply sense,
USB-C receptacle or input mux** on this board. All of that lives on a power
board, and the tracker does not run or program without one. The LIS3DH
accelerometer is the only on-board I2C device; everything else on the bus is the
power board or expansion.

### Radio

The SX1268 is required rather than the LLCC68 used in E220-series modules,
because standard LoRa APRS uses SF12 and the LLCC68 only supports SF5–SF11.

The antenna connection is the **U.FL connector on the E22 module itself** — there
is no board-side RF connector. Source a U.FL to SMA pigtail accordingly.

The module sees about 5.1 V from the LoRanger 2S Power board, above the 5 V
Ebyte specifies for guaranteed 30 dBm. See [POWER.md](POWER.md#v_lora).

### GPS

The ATGM336H uses the **W3011 chip antenna only**. There is no U.FL option and no
external antenna path. The chip antenna was chosen for its omnidirectional
pattern, which suits a tracker whose orientation is unpredictable — on a runner's
pack, in a boat, in a vehicle.

Antenna matching is provisioned as a pi network: a 0 Ω series resistor with two
DNP shunt capacitors, available for tuning at bringup.

GPS backup power (VBAT) comes from the MCU 3.3 V rail through JP5, so the module
keeps ephemeris and time while firmware has the GPS rail off. See
[Jumpers](#jumpers).

### Accelerometer

LIS3DH, on the main I2C bus (SDA/IO40, SCL/IO41) with the power board. It is
powered from the MCU rail, so it is reachable whether or not the Qwiic rail is
on. INT1 (IO2) and INT2 (IO42) are wired for wake and inactivity detection — IO2
is RTC-capable, so it can wake the MCU from deep sleep. SA0/SDO address
selection is JP1, a solder jumper on the back.

---

## ESP32-S3 GPIO assignments

| Function | GPIO | Module pin |
|---|---|---|
| **USB (from J3 pins 5/6)** | | |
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
| **I2C (main bus)** | | |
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
| Carrier ID | IO3 | 15 |
| Power button sense (`~PWRBTN`, RTC-capable) | IO4 | 4 |
| Reset | EN | 3 |

Unused and available: **IO1, IO5, IO8, IO35, IO45, IO46, TXD0, RXD0.**

IO45 and IO46 are strapping pins — avoid unless you understand the boot
implications.

Of the free pins, **IO1, IO5, and IO8 are ADC1 channels** and RTC-capable.
ADC2 shares hardware with the WiFi radio and cannot be read while WiFi is
active, so ADC1 pins are the scarce resource. IO2, IO3 and IO4 are also ADC1 but
are spoken for by the accelerometer interrupt, Carrier ID and the power button.

Schematic and layout use PICO/POCI nomenclature. Firmware macros may retain the
legacy MOSI/MISO names internally.

### Carrier ID

A resistance-coded identifier read on IO3 (ADC1), so firmware can tell which
power board is attached without I2C and without negotiation.

The tracker fits a **10 kΩ 1 % pull-up to the MCU 3.3 V rail** — not the Qwiic
rail, so ID reads with the Qwiic rail off — plus 10 nF to ground at the ADC
pin. The power board fits one resistor to GND on J3 pin 11. Full code table in
[POWER.md](POWER.md#carrier_id-code-table).

### Power button sense

SW2 pulls both J3 pin 12 (/QON) and IO4 low through D1, a BAT54C
common-cathode pair, so firmware sees every press. IO4 has a 10 kΩ pull-up to
the MCU rail and 1 µF to ground. It is RTC-capable, so a press can wake the MCU
from deep sleep. See [POWER.md](POWER.md#power-control--pin-12).

---

## Connectors

| Ref | Connector | Purpose |
|---|---|---|
| J1 | Qwiic (JST-SH 1.0 mm, 4-pin) | Expansion I2C — add-on sensors and displays |
| J2 | 1 × 4, 0.1" header | Expansion I2C — VCC / GND / SCL / SDA display pinout |
| J3 | 2 × 6, 0.1" shrouded box header | Power-board interface: power, USB, I2C, ID, power button |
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

A stacked power board mates directly; a cabled one uses a 12-way IDC ribbon. The
shroud and key prevent reversed insertion. Electrical limits are in
[POWER.md](POWER.md#input--j3-power-board-interface): **5.0–5.3 V, 5.5 V
absolute maximum, no reverse protection.**

USB D+/D− connect straight to the ESP32-S3's native USB. Program and use the
serial console through the power board's USB-C receptacle.

Pins 9/10 are the main I2C bus, shared with the LIS3DH. The power board powers
its own telemetry; nothing crosses J3 toward the power board except signals.

Pin 12 runs to SW2, the power button, through D1. **Never drive pin 12 from a
GPIO** — see [POWER.md](POWER.md#power-control--pin-12).

### J1 / J2 — expansion I2C

Both sit on the expansion segment: the B side of the TCA9517, powered from
3.3V_QWIIC. They are identical electrically; J1 is a cabled Qwiic port and J2 a
0.1" header in the common display pinout. Chain off either.

When firmware turns the Qwiic rail off (IO37), the repeater, the expansion
pull-ups and everything on J1/J2 lose power together, and the main bus carries
on for the LIS3DH and the power board. With the rail on, firmware sees a single
bus on IO40/IO41.

**The Qwiic rail is supplied by the tracker.** Nothing connected to J1 or J2
may source it, or two regulators fight on one rail.

The B side holds a buffered low of about 0.5 V, so it cannot be connected to
another static-offset buffer or a device with rise-time accelerators. Qwiic
boards that carry their own I2C buffer, isolator or accelerator do not work
here; ordinary sensors and displays do.

### I2C addresses

| Device | Location | Address |
|---|---|---|
| LIS3DH | tracker | 0x18 or 0x19 (JP1) |
| BQ25798 charger | 2S power board | 0x6B |
| INA226 pack monitor | 2S power board | 0x40 |

Pull-ups are 2.2 kΩ on each segment: the main bus to the MCU 3.3 V rail, the
expansion segment to 3.3V_QWIIC.

Qwiic peripherals frequently carry their own pull-ups; stacking several drops the
effective pull-up below what the bus wants. **Depopulate the pull-ups on power
boards and external Qwiic boards** rather than adding more. The 2S power board
fits none.

For off-board runs alongside a switching regulator and a pulsed 1 A conductor,
prefer 100 kHz over 400 kHz and keep the cable short.

---

## Buttons

| Ref | Function | Net |
|---|---|---|
| SW1 | Reset | EN, with 10 kΩ pull-up and 1 µF |
| SW2 | Power | J3 pin 12 and IO4, through D1 |
| SW3 | User / BOOT | IO0, with 10 kΩ pull-up and 100 nF |

Hold SW3 during reset to enter the bootloader. In normal operation IO0 is the
user button.

SW2 turns the power board on. On the 2S power board it brings the charger out of
ship mode; power-off is a firmware command to the power board over I2C. Pin 12
has no pull-up or capacitor on the tracker — the power board owns the line.

---

## Jumpers

All on the back side. Solder jumpers only — no headers, no assembly cost.

| Ref | Function | Default |
|---|---|---|
| JP1 | LIS3DH SA0/SDO I2C address select | open (0x19) |
| JP2 | D2 (3.3 V rail LED) disable | **closed** |
| JP3 | microSD shield to ground bond | open (AC-coupled, 1000 pF) |
| JP4 | D3 (GPS 1PPS LED) disable | **closed** |
| JP5 | GPS VBAT to MCU 3.3 V | **closed** |

**There is no on-tracker power switch.** The MCU rail is unconditionally enabled
whenever the power board supplies V_SYS. On/off belongs to the power board, with
SW2 as its power-on button. GPS, Qwiic and microSD are the rails the tracker
itself switches, via IO36, IO37 and IO18.

**JP5** feeds the GPS module's backup domain from the MCU rail, the way a coin
cell would. While firmware has the GPS rail off for duty-cycling, the module
keeps ephemeris and time and hot-starts on re-enable. It does not hold across a
full power-down, since the MCU rail goes with V_SYS. Cut JP5 to leave VBAT
floating.

The two LED jumpers exist for dark deployment — cut to disable an indicator
permanently.

The microSD shield jumper lets you bond the shell directly to ground if the AC
coupling proves inadequate in a particular enclosure. AC coupling is the
default, the usual choice for a board that may be in a vehicle with its own
ground reference. The USB shell and its bonding live on the power board.

---

## Indicators

| LED | Color | Meaning | Series resistor | Disable jumper |
|---|---|---|---|---|
| D2 | Green | 3.3 V MCU rail present | 1 kΩ | JP2 |
| D3 | Yellow | GPS 1PPS | 1 kΩ | JP4 |

D3 is driven from the GPS rail and sinks through the module's PPS output, so it
blinks at 1 Hz once the GPS has a fix and is dark otherwise.

D2 tracks the MCU 3.3 V rail, which is on whenever the power board supplies
V_SYS. Charge state is the power board's own STAT LED.

---

## Test points

**None are currently placed.** The latest schematic has no TP components. The
bench verification procedure in [POWER.md](POWER.md#bench-verification) is a list
of what to measure, not a set of existing ref designators. Test points need to
be added before it is usable.

**A stacked power board covers the back of the board**, so test points for V_SYS,
the rails and V_LORA either go on the front face, or the stack has to come apart
for any measurement.
