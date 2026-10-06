# LoRanger Tracker Board — Design Notes

How the tracker is built and why: part configuration, GPIO assignments,
component values, layout and test points. What the board does and how to use it
is in [TRACKER.md](TRACKER.md). The power path, rails and power-board
requirements are in [POWER.md](POWER.md), along with bench verification.

**Ref designators move between netlist exports.** Refs below match the current
netlist; verify against the netlist before citing one in a build note or
bringup script.

---

## Hardware summary

| Function | Part | LCSC | Notes |
|---|---|---|---|
| MCU | ESP32-S3-WROOM-1-N8 | C2913198 | 8 MB flash, no PSRAM; hand-fitted |
| Radio | EBYTE E22-400M30S | C411292 | SX1268, 30 dBm, module U.FL; hand-fitted |
| GPS | ATGM336H-5N31 | C90770 | GPS + BDS, AT6558 |
| GPS antenna | Pulse W3011 | C6604735 | chip antenna |
| Regulators (×4) | TLV75733PDBVR | C485517 | MCU, GPS, Qwiic, microSD rails |
| Radio load switch | SY6280AAC | C55136 | V_LORA |
| Accelerometer | LIS3DHTR | C15134 | I2C |
| I2C repeater | TCA9517DR | C182421 | isolates the expansion segment |
| Power-button steering | BAT54C (Nexperia BAT54C-QR) | C7507567 | common cathode |
| microSD socket | Molex 503398-1892 | C428492 | push-push, card detect |
| Qwiic | JST SM04B-SRSS-TB | C160404 | right angle |
| Buttons (×3) | SHOU HAN TS24CA 250gf | C5373430 | right-angle SMD |

### Assembly

JLCPCB Economic PCBA, single-sided. All placed parts are on the front. Solder
jumpers are on the back.

DNP and hand-fitted after assembly: U1 (ESP32-S3), U4 (E22), J2 and J3
(through-hole headers). The GPS pi-network shunts C32/C33 are DNP. Test points
and solder jumpers are excluded from the BOM and position files.

Extended parts, one fee each per run regardless of instance count: TLV75733,
SY6280, TCA9517, LIS3DH, ATGM336H, W3011, Qwiic J1, microSD J4, TS24CA, BAT54C.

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
| **Accelerometer (LIS3DH)** | | |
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

EN has a 10 kΩ pull-up (R7) and 1 µF (C7) to ground, with SW1 to ground. IO0
has a 10 kΩ pull-up (R10) and 100 nF (C10), with SW3 to ground.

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
| VBAT | MCU 3.3 V through JP5 |
| TXD / RXD | IO39 / IO38 |
| 1PPS | D3 cathode |
| RF_IN | antenna pi network |
| VCC_RF | not connected (passive antenna) |
| nRESET, SDA, SCL, reserved, NC | not connected |

**Antenna.** The W3011 chip antenna only, chosen for its omnidirectional
pattern over gain. The match is provisioned as a pi network: R20 (0 Ω series)
with C32 and C33 as DNP shunts at the module and antenna sides, available for
tuning at bringup.

**Backup power.** JP5 feeds VBAT from the MCU 3.3 V rail, the way a coin cell
would. VBAT powers only the module's RTC and backup SRAM; the 1PPS output and
the rest of the module are in the VCC domain and go down with 3.3V_GPS.

**1PPS LED.** D3 (yellow) runs from 3.3V_GPS through JP4 and R19 (1 kΩ) and
sinks into the 1PPS output. It is in the GPS power domain, so it cannot
back-feed the rail when firmware has it off.

---

## Accelerometer

LIS3DH on the main I2C bus, powered from the MCU rail so it is reachable whether
or not the Qwiic rail is on.

| Pin | Connection |
|---|---|
| VDD, VDD_IO | MCU 3.3 V |
| CS/MODE | 10 kΩ (R3) to 3.3 V — I2C mode |
| SA0/SDO | 10 kΩ (R4) to 3.3 V; JP1 to ground |
| INT1 | IO2 (RTC-capable, deep-sleep wake) |
| INT2 | IO42 |
| RES (pin 10) | ground |
| ADC1–3 | not connected |

JP1 open gives 0x19; closed gives 0x18.

---

## Power-board interface — J3

2 × 6, 0.1" unshrouded pin header, through-hole, hand-fitted. The power board
stacks directly; there is no cabled build.

**Orientation comes from the mounting pattern.** There is no shroud or key, and
no reverse protection on V_SYS. Place the mounting holes asymmetrically so the
stack cannot be assembled rotated 180°.

C27 (10 µF 25 V) sits at J3 to damp hot-plug ringing. Place it at the connector,
not at the regulators.

### Carrier ID

A resistance-coded identifier read on IO3 (ADC1), so firmware can identify the
power board without I2C. R8 (10 kΩ 1 %) pulls up to the MCU 3.3 V rail — not
the Qwiic rail, so ID reads with the Qwiic rail off — with C8 (10 nF) to ground
at the pin. The power board fits one resistor to ground on pin 11. Code table in
[POWER.md](POWER.md#carrier_id-code-table).

### Power button

SW2 pulls the D1 common cathode to ground. One anode is J3 pin 12 (/QON), the
other is `~PWRBTN` (IO4), so a press turns the power board on and firmware sees
it. IO4 has a 10 kΩ pull-up (R9) to the MCU rail and 1 µF (C9) to ground, and is
RTC-capable, so a press wakes the MCU from deep sleep.

Pin 12 has no pull-up or capacitor on the tracker; the power board owns the
line. **Never drive pin 12 from a GPIO.** See
[POWER.md](POWER.md#power-control--pin-12).

---

## I2C

| Segment | Pull-ups | Rail | Devices |
|---|---|---|---|
| Main (IO40/IO41) | R2 SDA, R1 SCL, 2.2 kΩ | MCU 3.3 V | LIS3DH, power board, TCA9517 A side |
| Expansion | R6 SDA, R5 SCL, 2.2 kΩ | 3.3V_QWIIC | J1, J2, TCA9517 B side |

The TCA9517 has VCCA on the MCU rail and VCCB and EN on 3.3V_QWIIC. Its logic
runs from VCCB, so when IO37 drops the Qwiic rail the whole repeater is
unpowered, its pins go high-impedance, and the expansion segment sits at 0 V
with its devices while the main bus carries on. Firmware sees one bus whenever
the Qwiic rail is on.

The B side holds a buffered low of about 0.5 V, which is why expansion devices
with their own buffer or accelerator do not work.

Power boards fit no pull-ups; the 2S power board's devices sit on the main bus
at 0x6B and 0x40.

---

## microSD

Powered from SD_SWPWR (PS3), enabled by IO18 with a 100 kΩ pulldown (R14).

| Item | Value |
|---|---|
| SPI pull-ups | R12, 10 kΩ × 4 array, to SD_SWPWR |
| Rail bleeder | R17, 10 kΩ to ground |
| Card detect | DET_A to IO17 with 10 kΩ (R11) to MCU 3.3 V; DET_B to ground |
| DAT1, DAT2 | not connected |
| Shell | C25, 1000 pF to ground; JP3 to bond directly |

The pull-ups are on the switched rail so the card and its bus power down
together. Rail-off sequencing for firmware is in
[POWER.md](POWER.md#rail-switching-rules-for-firmware).

---

## Rails and switching

| Ref | Part | Rail | Enable |
|---|---|---|---|
| PS1 | TLV75733 | 3.3V (MCU) | tied to V_SYS |
| PS4 | TLV75733 | 3.3V_GPS | IO36 (`EN_PWR1`), R15 100 kΩ pulldown |
| PS2 | TLV75733 | 3.3V_QWIIC | IO37 (`EN_PWR2`), R13 100 kΩ pulldown |
| PS3 | TLV75733 | SD_SWPWR | IO18, R14 100 kΩ pulldown |
| PS5 | SY6280AAC | V_LORA | tied to MCU 3.3 V; ISET R18 3.9 kΩ |

Rail design, capacitance and current limits are in [POWER.md](POWER.md#rails).

---

## Indicators

| LED | Part | Driven by | Series resistor | Disable |
|---|---|---|---|---|
| D2 | KT-0805G green | MCU 3.3 V | R16, 1 kΩ | JP2 |
| D3 | KT-0805Y yellow | 3.3V_GPS, sinking into 1PPS | R19, 1 kΩ | JP4 |

---

## Jumpers

All on the back; solder jumpers only.

| Ref | Function | Default |
|---|---|---|
| JP1 | LIS3DH SA0 to ground | open (0x19) |
| JP2 | D2 enable | closed (trace) |
| JP3 | microSD shell to ground | open |
| JP4 | D3 enable | closed (trace) |
| JP5 | GPS VBAT to MCU 3.3 V | closed (trace) |

There is no on-tracker power switch. The MCU rail is enabled whenever V_SYS is
present.

---

## Test points

On the front: a stacked power board covers the back. 1.25 mm pads, excluded from
the BOM and position files.

| TP | Net | Place at |
|---|---|---|
| TP1 | +5V (V_SYS) | the regulator inputs, not J3 — hot-plug ringing is measured where the regulators see it |
| TP8 | V_LORA | the E22 VCC pins, out of the RF area |
| TP3 | 3.3V | PS1 output |
| TP5 | 3.3V_GPS | near IC1, outside the W3011 keepout |
| TP4 | 3.3V_QWIIC | near PS2 |
| TP7 | SD_SWPWR | near J4 |
| TP2, TP6, TP9 | GND | beside TP1, TP8 and TP5, for a scope spring tip |

The bench procedure using them is in
[POWER.md](POWER.md#bench-verification).

---

## Layout

- **GPS antenna** at the center of a board edge, with its copper keepout. The
  stacked power board is truncated short of it.
- **Regulators** get copper pour under each tab for heat.
- **C27** at J3.
- **E22 U.FL pigtail** needs mechanical clearance in the stack.
- **Mounting holes** asymmetric, to prevent a rotated stack.
- **Test points** on the front, placed as in the table above.
