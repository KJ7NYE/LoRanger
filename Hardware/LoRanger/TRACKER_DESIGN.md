# LoRanger Tracker Board — Design Notes

How the tracker is built and why: part configuration, GPIO assignments,
component values, layout and test points. What the board does and how to use it
is in [TRACKER.md](TRACKER.md). The power path, rails and power-board
requirements are in [POWER.md](POWER.md), along with bench verification.

**Ref designators move between netlist exports.** Refs below match the
2026-10-31 netlist; verify against the netlist before citing one in a build note
or bringup script.

---

## Hardware summary

| Function | Part | LCSC | Notes |
|---|---|---|---|
| MCU | ESP32-S3-WROOM-1-N8 | C2913198 | 8 MB flash, no PSRAM; hand-fitted |
| Radio | EBYTE E22-400M30S | C411292 | SX1268, 30 dBm, module U.FL; hand-fitted |
| GPS | ATGM336H-5N31 | C90770 | GPS + BDS, AT6558 |
| GPS antenna | Pulse W3011 | C6604735 | chip antenna |
| Regulators | TLV75733PDBVR | C485517 | MCU, GPS, Qwiic, microSD rails |
| Radio load switch | SY6280AAC | C55136 | V_LORA |
| Accelerometer | Sensortek STK8328-C | C49230199 | I2C |
| I2C repeater | TCA9517DR | C182421 | isolates the expansion segment |
| Power-button steering | BAT54C (Nexperia BAT54C-QR) | C7507567 | common cathode |
| microSD socket (Card1) | Hroparts TF-01A | C91145 | card detect |
| Qwiic | JST SM04B-SRSS-TB | C160404 | right angle |
| Buttons | SHOU HAN TS24CA | C393942 | SMD |

### Assembly

JLCPCB Economic PCBA, single-sided. All placed parts are on the front. Solder
jumpers are on the back.

DNP and hand-fitted after assembly: U1 (ESP32-S3), U4 (E22), J2 and J3
(through-hole headers). The GPS pi-network shunts C30/C31 are DNP. Test points
and solder jumpers are excluded from the BOM and position files.

**Every assembled part must be Economic-eligible.** Check the PCBA type on each
part's JLCPCB listing ("Economic and Standard"); the parts database does not
carry it. Many LGA sensors are listed Standard Only, which would move the
whole run to Standard PCBA.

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
| SCK | IO15 | 8 |
| PICO (CMD) | IO7 | 7 |
| POCI (DAT0) | IO16 | 9 |
| CS (DAT3) | IO6 | 6 |
| Card detect | IO17 | 10 |
| Power enable | IO18 | 11 |
| **I2C (main bus)** | | |
| SDA | IO40 | 33 |
| SCL | IO41 | 34 |
| **Accelerometer (STK8328-C)** | | |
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

Of the free pins, **IO1, IO5 and IO8 are ADC1 channels** and RTC-capable. ADC2
shares hardware with the WiFi radio and cannot be read while WiFi is active, so
ADC1 pins are the scarce resource. IO2, IO3 and IO4 are also ADC1 but are taken
by the accelerometer interrupt, Carrier ID and the power button.

Schematic and layout use PICO/POCI nomenclature. Firmware macros may retain the
legacy MOSI/MISO names internally.

### Reset and boot

EN has a 10 kΩ pull-up (R5) and 1 µF (C6) to ground, with SW1 to ground. IO0
has a 10 kΩ pull-up (R8) and 100 nF (C9), with SW3 to ground.

---

## Radio

The SX1268 is required rather than the LLCC68 used in E220-series modules,
because standard LoRa APRS uses SF12 and the LLCC68 only supports SF5–SF11.

TXEN and RXEN are driven from GPIO (IO48/IO47). DIO2 is not connected. The
module's ANT pad is not connected; the antenna is the module's own U.FL.

The module runs from V_LORA, a load-switched copy of V_SYS. See
[POWER.md](POWER.md#v_lora) for the switch, its current limit and the voltage at
the module pin.

---

## GPS

ATGM336H-5N31: AT6558, GPS + BeiDou concurrent. The English user manual covers
the ATGM336H-5N series.

| Pin | Connection |
|---|---|
| VCC, ON/OFF | 3.3V_GPS (ON/OFF tied high; the rail enable is the on/off control) |
| VBAT | MCU 3.3 V through JP4 |
| TXD / RXD | IO39 / IO38 |
| 1PPS | D3 cathode |
| RF_IN | antenna pi network |
| VCC_RF | not connected (passive antenna) |
| nRESET, SDA, SCL, reserved, NC | not connected |

**Antenna.** The W3011 chip antenna only, chosen for its omnidirectional
pattern over gain. The match is provisioned as a pi network: R18 (0 Ω series)
with C30 and C31 as DNP shunts at the module and antenna sides, available for
tuning at bringup.

**Backup power.** JP4 feeds VBAT from the MCU 3.3 V rail, the way a coin cell
would. VBAT powers only the module's RTC and backup SRAM; the 1PPS output and
the rest of the module are in the VCC domain and go down with 3.3V_GPS.

**1PPS LED.** D3 (yellow) runs from 3.3V_GPS through JP3 and R17 (1 kΩ) and
sinks into the 1PPS output. It is in the GPS power domain, so it cannot
back-feed the rail when firmware has it off.

---

## Accelerometer

Sensortek STK8328-C (U2) on the main I2C bus, powered from the MCU rail so it is
reachable whether or not the Qwiic rail is on.

| Pin | Connection |
|---|---|
| VS, VDDIO | MCU 3.3 V |
| CS# | MCU 3.3 V — I2C mode |
| SA0/SDO | JP1 common pin: ground (default) or 3.3 V |
| INT1 | IO2 (RTC-capable, deep-sleep wake) |
| INT2 | IO42 |
| GND, GNDIO, reserved (pin 7) | ground |
| NC (pin 5) | not connected |

SA0 is pulled to ground by default through JP1, a three-pad jumper bridged 1–2.
To select the other address, cut 1–2 and bridge 2–3. Take the two addresses
from the STK8328-C datasheet and confirm at bringup.

**Decoupling.** Place C4 (100 nF) at U2's VS/VDDIO pins, on the same side as
U2, with a short return to its ground pins.

### 6-DOF IMU — evaluated and deferred

A gyro (6-DOF IMU) was evaluated in October 2026 and deferred on cost. The
accelerometer covers the board's actual job: wake on motion and detect
stillness.

- **Most LGA-14 IMUs are Standard Only at JLCPCB**, so they cannot go on an
  Economic run. Confirmed Standard Only: LSM6DS3TR-C, LSM6DSL, LSM6DSOW,
  LSM6DSOX, LSM6DSR, LSM6DSM, BMI270, BMI323, ICM-42670-P, ICM-42670-L,
  ICM-42607-P, ICM-42688-V, QMI8658A.
- **Economic-eligible genuine parts** found were the MPU-6500 (C50278, QFN-24,
  Last Time Buy) and the ICM-42688-P (C1850418, about 4× the price).
- **The Tokmas "ICM-42688-P(TOKMAS)" (C54308212) is a different IMU**, not a
  TDK clone: different register map, CHIP_ID 0xA1, I2C address 0x36/0x37, and
  about 199 µA in accelerometer low-power mode. Unsuitable for always-on wake.
- **Where a gyro or 9-DOF is needed**, add a breakout on the Qwiic port (J1). It
  runs on the switched expansion rail and leaves the base board unchanged.

---

## Power-board interface — J3

2 × 6, 0.1" unshrouded pin header, through-hole, hand-fitted. The power board
stacks directly; there is no cabled build.

**Orientation comes from the mounting pattern.** There is no shroud or key, and
no reverse protection on V_SYS. Place the mounting holes asymmetrically so the
stack cannot be assembled rotated 180°.

C25 (10 µF 25 V) on V_SYS damps hot-plug ringing. Place it at J3, not at the
regulators.

### Carrier ID

A resistance-coded identifier read on IO3 (ADC1), so firmware can identify the
power board without I2C. R6 (10 kΩ 1 %) pulls up to the MCU 3.3 V rail — not
the Qwiic rail, so ID reads with the Qwiic rail off — with C7 (10 nF) to ground
at the pin. The power board fits one resistor to ground on pin 11. Code table in
[POWER.md](POWER.md#carrier_id-code-table).

### Power button

SW2 pulls the D1 common cathode to ground. One anode is J3 pin 12 (/QON), the
other is `~PWRBTN` (IO4), so a press turns the power board on and firmware sees
it. IO4 has a 10 kΩ pull-up (R7) to the MCU rail and 1 µF (C8) to ground, and is
RTC-capable, so a press wakes the MCU from deep sleep.

Pin 12 has no pull-up or capacitor on the tracker; the power board owns the
line. **Never drive pin 12 from a GPIO.** See
[POWER.md](POWER.md#power-control--pin-12).

---

## I2C

| Segment | Pull-ups | Rail | Devices |
|---|---|---|---|
| Main (IO40/IO41) | R2 SDA, R1 SCL, 2.2 kΩ | MCU 3.3 V | STK8328-C, power board, TCA9517 A side |
| Expansion | R4 SDA, R3 SCL, 2.2 kΩ | 3.3V_QWIIC | J1, J2, TCA9517 B side |

The TCA9517 (U3) has VCCA on the MCU rail and VCCB and EN on 3.3V_QWIIC. Its
logic runs from VCCB, so when IO37 drops the Qwiic rail the whole repeater is
unpowered, its pins go high-impedance, and the expansion segment sits at 0 V
with its devices while the main bus carries on. Firmware sees one bus whenever
the Qwiic rail is on.

The B side holds a buffered low of about 0.5 V, which is why expansion devices
with their own buffer or accelerator do not work.

Power boards fit no pull-ups. The 2S power board has one device on the main bus,
the BQ25798 charger at 0x6B.

---

## microSD

Powered from SD_SWPWR (PS3), enabled by IO18 with a 100 kΩ pulldown (R12).

| Item | Value |
|---|---|
| Socket | Card1, Hroparts TF-01A |
| SPI pull-ups | R10, 10 kΩ × 4 array, on CLK, CMD, DAT0 and DAT3, to SD_SWPWR |
| Rail bulk | C24 10 µF + C20 100 nF |
| Rail bleeder | R15, 10 kΩ to ground |
| Card detect | DET to IO17, 10 kΩ (R9) pull-up to MCU 3.3 V |
| DAT1, DAT2 | not connected |
| Shell | pads 10–13 tied directly to ground; no AC coupling, no bond jumper |

The pull-ups are on the switched rail so the card and its bus power down
together. Rail-off sequencing for firmware is in
[POWER.md](POWER.md#rail-switching-rules-for-firmware).

---

## Rails and switching

| Ref | Part | Rail | Enable |
|---|---|---|---|
| PS1 | TLV75733 | 3.3V (MCU) | tied to V_SYS |
| PS4 | TLV75733 | 3.3V_GPS | IO36 (`EN_PWR1`), R13 100 kΩ pulldown |
| PS2 | TLV75733 | 3.3V_QWIIC | IO37 (`EN_PWR2`), R11 100 kΩ pulldown |
| PS3 | TLV75733 | SD_SWPWR | IO18, R12 100 kΩ pulldown |
| PS5 | SY6280AAC | V_LORA | tied to MCU 3.3 V; ISET R16 3.9 kΩ |

Rail design, capacitance and current limits are in [POWER.md](POWER.md#rails).

---

## Indicators

| LED | Part | Driven by | Series resistor | Disable |
|---|---|---|---|---|
| D2 | KT-0805G green | MCU 3.3 V | R14, 1 kΩ | JP2 |
| D3 | KT-0805Y yellow | 3.3V_GPS, sinking into 1PPS | R17, 1 kΩ | JP3 |

---

## Jumpers

All on the back; solder jumpers only.

| Ref | Function | Default |
|---|---|---|
| JP1 | STK8328-C SA0: ground or 3.3 V | 1–2 bridged (ground) |
| JP2 | D2 enable | closed (trace) |
| JP3 | D3 enable | closed (trace) |
| JP4 | GPS VBAT to MCU 3.3 V | closed (trace) |

There is no on-tracker power switch. The MCU rail is enabled whenever V_SYS is
present.

---

## Test points

On the front: a stacked power board covers the back. 1.25 mm pads, excluded from
the BOM and position files.

| TP | Net |
|---|---|
| TP1 | GND |
| TP2 | +5V (V_SYS) |
| TP3 | 3.3V |
| TP4 | 3.3V_GPS |
| TP5 | 3.3V_QWIIC |
| TP6 | V_LORA |
| TP7 | SD_SWPWR |
| TP8, TP9 | GPS_TX, GPS_RX |
| TP10, TP11 | SCL, SDA (main I2C) |

The voltage test points (TP2–TP7) are grouped together beside TP1 (GND), so
every rail can be read against one ground with a meter.

The bench procedure using them is in
[POWER.md](POWER.md#bench-verification).

---

## Layout

- **GPS antenna** at the center of a board edge, with its copper keepout. The
  stacked power board is truncated short of it.
- **Regulators** get copper pour under each tab for heat.
- **C25** at J3.
- **C4** at U2's supply pins.
- **J2** uses the 0.96" 128 × 64 I2C display's footprint, so the board carries
  the display's mounting holes along with its 1 × 4 header.
- **E22 U.FL pigtail** needs mechanical clearance in the stack.
- **Mounting holes** H1–H4, plated, on GND, asymmetric to prevent a rotated
  stack. Metal standoffs bond the tracker and power-board grounds at each corner.
- **Test points** on the front, placed as in the table above.
