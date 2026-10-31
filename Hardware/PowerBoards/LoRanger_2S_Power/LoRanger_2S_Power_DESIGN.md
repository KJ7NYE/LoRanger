# LoRanger 2S Power Board — Design Notes

**Carrier ID 1.** How the board is built and why: part configuration, component
values, layout rules and bench verification. What the board does and how to use
it is in [LoRanger_2S_Power.md](LoRanger_2S_Power.md). Origin and license are
stated there as well.

Schematic and PCB: the KiCad project in this folder.

Ref designators in this document match the 2026-10-31 netlist (REV1). They are
this board's own and unrelated to the tracker's.

| Ref | Function |
|---|---|
| J1 | USB-C receptacle |
| J2 | Auxiliary DC, JST-XH 2-pin, right-angle |
| J3 | Interface, 2 × 6 pin header |
| J4 | Pack, JST-XH 3-pin, right-angle |
| TH1 | Pack thermistor, 2-pin header |
| JP1 | USB shield to ground bond (solder jumper, open) |
| H1–H4 | M3 mounting holes, plated, on GND |
| H5 | Shield frame |

---

## Architecture

```
USB-C ─ TVS ─────────────────────────────── Q4/Q6 (ACFET/RBFET) ─┐
 (CC1/CC2 ─ CH224A, 15 V request)            (VAC1)              │
 (D+/D− ─────────────────────────────────────────── to interface)  ├─ BQ25798 ─ BAT ─ PACK+ ─ 2 A fuse ─ J4.1 ─┐
V_EXT ─ TVS ─────────────────────────────── Q5/Q7 (ACFET/RBFET) ─┘   │  (2S, 750 kHz)                          │ 2S pack
                                             (VAC2)                    │                HY2120-AB, BQ29209   J4.2 ─┤ mid-tap
                                                                      SYS ─ TPS62933F ─ 5.17 V ─ interface         │
                                                                            500 kHz FCCM     GND (P−) ─ Q1/Q2 ─ J4.3 ─┘
                                                                                                        (B−, PACK−)
```

The pack is assumed unprotected. Cell protection is on this board: an HY2120-AB
primary protector switching a low-side FET pair between the pack's negative
(B−) and board ground (P−), a BQ29209 secondary over-voltage monitor that also
balances, and a fuse in PACK+. See [Cell protection](#cell-protection).

Everything that keeps the pack safe — cell protection, charge voltage, charge
current, thermal qualification, balancing — is fixed in silicon or runs from pin
straps at power-on, and works with the tracker's MCU dead and with no I2C
traffic. I2C on this board is telemetry and power-off control, not a safety
path.

---

## Inputs

### USB-C — CH224A

U4, a CH224A, is a strap-configured USB PD sink. It handles CC only; it has no
switch in the power path and no connection to the I2C bus.

| Pin | Connection |
|---|---|
| VHV, VBUS | receptacle VBUS; C17 1 µF on VHV |
| CC1, CC2 | receptacle CC1/CC2, 330 pF each |
| CFG1 | R15, 56 kΩ to GND — 15 V request |
| CFG2, CFG3 | not connected (internal pull-ups) |
| DP, DM | not connected |
| PG | not connected |

**15 V** because nearly every PD charger offers 15 V, many skip 12 V, and 9 V
into an 8.4 V pack runs the charger in its buck-boost transition region. 15 V
is a clean buck into 2S with margin under the input TVS and the input capacitors
(25 V at the receptacle, 50 V at the charger's VBUS and PMID).

A single resistor on CFG1 selects the request voltage. In that mode the CH224A
also enables its I2C interface on CFG2/CFG3 (address 0x22/0x23). It is
deliberately left off the tracker's bus: the CH224A runs only from VBUS, so with
USB absent it would sit unpowered on a bus the tracker pulls up.

DP and DM are left open. USB D+ and D− run from the receptacle straight to the
interface connector and touch no part on this board. SBU1 and SBU2 are
unconnected.

There is no sink switch. The receptacle's VBUS goes directly to the Q4/Q6
ACFET/RBFET pair, so the charger sees 5 V first and 15 V once the contract is
made. VAC1 senses the receptacle side.

The input TVS (U1) sits on VBUS at the receptacle. Its job is hot-plug ringing:
cable inductance against the input capacitance overshoots toward twice the bus
voltage on insertion. Receptacle bulk is 4.7 µF 25 V plus 2 × 100 nF, with C17
(1 µF 50 V) at the CH224A.

**Shield.** The receptacle shell is AC-coupled to ground through C4, 1 nF 50 V.
JP1, a solder jumper on the shell, is open by default; close it to bond the
shell directly to ground if an enclosure needs it.

### Auxiliary DC — V_EXT

J2, a 2-pin JST-XH, 5–18 V, with its own input TVS (U3) and 4.7 µF 25 V +
2 × 100 nF. It feeds VAC2 through its own ACFET/RBFET pair.

The 18 V ceiling is set by the input TVS standoff: 18 V for the TVS1800, the
lower of the two permitted parts. Fitting the TVS2200 only (22 V standoff)
raises the ceiling to 20 V, which is then set by the 25 V input capacitors.
A solar panel's open-circuit voltage rises roughly 0.3 %/°C below 25 °C, so a
panel rated near 15.9 V Voc reaches about 18 V at −20 °C (about 17.5 V Voc for
the 20 V ceiling).

**Solar MPPT** is a BQ25798 feature controlled over I2C: with MPPT enabled, the
charger periodically pauses to sample the panel's open-circuit voltage and sets
its input-voltage regulation (VINDPM) to a fraction of it. It is disabled at
power-on, so it is a tracker firmware function; a register reset returns it to
disabled. With MPPT off, the panel still charges through the default VINDPM
behavior, which keeps the panel from collapsing but does not track its maximum
power point. Nothing safety-related depends on MPPT.

The input TVS is unidirectional, so a reversed V_EXT forward-biases it. That is
the only reverse-polarity element on this input.

### Dual-input selection

Each input has a back-to-back AON7544 pair: Q4/Q6 on USB, driven by ACDRV1
through R19; Q5/Q7 on V_EXT, driven by ACDRV2 through R20. Each pair has a 15 V
gate-clamp zener (D3, D4) and a 300 Ω gate resistor. VAC1 and VAC2 sense the
input side of each pair. The charger selects between them internally with no
host involvement.

---

## Charger — BQ25798

U6. Buck-boost, so the same part charges 2S from a negotiated 15 V (buck) or a
plain 5 V source (boost). Its integrated NVDC power path supplies SYS from the
input whenever one is present, which is how USB powers the tracker regardless of
pack state.

| Pin | Setting | Result |
|---|---|---|
| PROG | R28, 8.2 kΩ 1 % | 2S, 750 kHz |
| TS | R29 5.1 kΩ from REGN, R27 30 kΩ to GND, TH1 on the pack | JEITA charge qualification |
| BATP | R26, 100 Ω to BAT | battery sense |
| ILIM_HIZ | R24, 0 Ω to REGN (R25 open) | input-current clamp ≈ 5 A, so the 3 A POR default governs |
| /CE | R23 100 kΩ to GND; R17 100 kΩ from BQ29209 OUT | charging enabled unless the secondary over-voltage trips |
| /QON | interface pin 12 | ship-mode exit (see Power control) |
| STAT | D5, R30 1 kΩ from REGN | charge status |
| D+/D− | not connected | no BC1.2 detection |
| SDRV | C43, 1 nF | no external ship FET |
| /INT | not connected | |

PROG sets the power-on defaults for 2S: **1 A charge current, 8.4 V charge
voltage, 7 V minimum system voltage.** Any watchdog expiry or register reset
returns the charger to these defaults. With no host, the pack charges at 1 A to
8.4 V.

**1 A is also the ceiling.** All pack current runs through J4, an XH connector
whose contacts are rated 3 A and whose crimps take 22 AWG at most. Firmware must
not raise charge current above the default.

750 kHz requires the 2.2 µH inductor; the 1.5 MHz setting only works with 1 µH.

Input current limit is 3 A at power-on. On a 5 V source that cannot supply it,
the charger's input voltage regulation holds VBUS up by reducing current, so a
weak source charges slowly rather than browning out.

The **JEITA** window suspends charging below roughly 0 °C and above roughly
60 °C, with reduced current or voltage in the cool and warm bands. Its main job
here is cold-charge inhibit on outdoor fixed installs.

**TH1 is a leaded 103AT-2 NTC on a 2-pin 0.1" header**, taped against a cell
of the pack, so it measures the cells rather than the board. Both failure modes
block charging: an open thermistor leaves TS at about 85 % of REGN through the
divider, which reads as below the cold threshold, and a shorted one pulls TS to
ground, which reads as hot. Confirm both at bringup.

5.1 kΩ / 30 kΩ are standard values in place of TI's 5.24 kΩ / 30.31 kΩ. The JEITA
thresholds shift by about 1 °C at the cold end and under 1 °C at the hot end.

| Node | Capacitance | Rating |
|---|---|---|
| VBUS | 2 × 10 µF (0805) + 0.1 µF | 50 V |
| PMID | 3 × 10 µF (0805) + 0.1 µF | 50 V |
| SYS | 7 × 10 µF + 2 × 0.1 µF, shared with the TPS62933F input | 25 V (0.1 µF at 50 V) |
| BAT | 2 × 10 µF | 25 V |
| REGN | 4.7 µF | 16 V |
| BTST1, BTST2 | 47 nF each | 50 V |

---

## Cell protection

Three independent layers, none configurable and none dependent on I2C:

| Layer | Part | Senses | Acts by | Threshold |
|---|---|---|---|---|
| Charger | BQ25798 | pack | regulating | 8.4 V pack (4.20 V/cell matched) |
| Secondary | BQ29209 | each cell | OUT high → /CE high, charging suspended | 4.30 V ±10 mV, ~2 s delay |
| Primary | HY2120-AB | each cell, FET drop | opening the cell-path FETs | 4.35 V over-charge, 2.30 V over-discharge, short circuit |
| Fuse | 2 A, 3.0 A²s | pack current | opening | most over-current and short-circuit faults; protector or FET failure |

The BQ29209 trips before the HY2120-AB's 4.325 V minimum over-charge threshold,
so a drifting cell first suspends charging, with the FETs still closed and the
tracker still running. The HY2120-AB disconnects only if that fails.

### B− and P−

The HY2120-AB is a low-side protector. Its two AON7544 FETs sit in
common-drain between **PACK− (B−)**, the pack's negative at J4 pin 3, and
**GND (P−)**, the board ground. The discharge FET (Q1) has its source on B− and
is driven by OD; the charge FET (Q2) has its source on P− and is driven by OC.
Each gate has a 300 Ω series resistor and a 15 V zener (D1, D2) to its own
source.

Everything that measures the cells is referenced to B−: the HY2120-AB VSS and
both of its filter capacitors, and the BQ29209 GND, thermal pad, VC1 filter, VDD
and delay capacitors. With the FETs closed, B− and P− differ only by the FET
drop. With them open, the offset can reach several volts in either direction, so
only two signals cross between the domains, both through high-value resistors:
BQ29209 OUT to /CE, and REGN to the balance-enable FET's gate.

The BQ25798 is referenced to P−.

### HY2120-AB — primary

U2.

| Pin | Connection |
|---|---|
| VDD | R3 330 Ω from PACK+, C10 100 nF to B− |
| VC | R4 330 Ω from the mid-tap, C7 100 nF to B− |
| VSS | B− |
| CS | 2 kΩ (R7 + R8, 1 kΩ each) to P− |
| OD | discharge FET gate, R5 300 Ω |
| OC | charge FET gate, R6 300 Ω |

The AB variant was chosen for its 4.35 V over-charge (4.325 V minimum), which
leaves margin above the BQ29209 and the 4.20 V charge voltage, and its 2.30 V
over-discharge.

Over-current is detected as voltage across the FET pair. At about 12 mΩ the
short-circuit trip (1.0 V ±0.4 V) is roughly 50–115 A after 250 µs, and
discharge over-current trips after 10 ms. The fuse (3.0 A²s nominal) opens first
for most fault currents: the protector wins only below about 17 A in the
over-current band and between its short threshold and about 110 A. The protector
and fuse together clear a fault, and the fuse may not survive one. The HY2120-AB's
role here is cell voltage protection. Reusing the input FET avoids another part
number.

After an over-discharge trip, the HY2120-AB reconnects when a charger is
applied. Verify at bringup that the BQ25798 precharges a pack in this state.

### BQ29209 — secondary over-voltage and balancing

U5.

| Pin | Connection | Notes |
|---|---|---|
| VDD | R16 100 Ω from PACK+, C25 100 nF to B− | datasheet nominal |
| VC2 | R12 1 kΩ from PACK+, C22 100 nF to VC1 | input filter, datasheet nominal |
| VC1 | R13 1 kΩ from the mid-tap, C23 100 nF to B− | input filter, datasheet nominal |
| VC1_CB | R14 120 Ω from the mid-tap | sets balance current |
| CD | C24 220 nF to B− | delay ~2 s (9 s/µF nominal; 1.2–3.0 s over temperature) |
| OUT | R17 100 kΩ to /CE | /CE has R23 100 kΩ to P− |
| /CB_EN | R18 1 MΩ to PACK+; Q3 2N7002 to B− | see below |
| GND, EP | B− | |

**OUT → /CE.** OUT drives high to 6–9.5 V on an over-voltage trip. The
100 kΩ/100 kΩ divider puts about 4 V on /CE and draws about 40 µA, within OUT's
100 µA rating. Charging resumes once the cell falls by the 200–400 mV
hysteresis. Balancing continues while charging is suspended, so the high cell
keeps bleeding.

**Balance current.** Balancing runs through VC1_CB, not through the VC1 sense
filter, so the bleed does not disturb the measurement. 120 Ω gives 10 mA
nominal, 5–15 mA, the most the internal switch supports. It starts at a nominal
30 mV mismatch (17–45 mV) and stops at nominal 0 mV.

**Balance enable.** /CB_EN is active low. A 1 MΩ pull-up to PACK+ holds
balancing off. Q3, a 2N7002 with its source on B−, pulls it low, gated from REGN
through R21 10 kΩ with R22 100 kΩ gate-to-source. REGN exists only while an input
is present, so balancing runs only when the board is plugged in. It never runs on
battery, so it cannot drain a stored pack. The gate pulldown goes to the FET's
own source, not to P−, so it stays off regardless of the B−/P− offset.

TI recommends disabling balancing below VDD = 6 V. A deeply discharged pack on
precharge violates that briefly; this is accepted.

### Fuse

F1, AEM MF2410F2.000TM, 2410, 2 A, 250 V, 100 A interrupting, in PACK+ between
J4 pin 1 and the charger's BAT pins. Nominal I²t 3.0 A²s, cold resistance 38 mΩ.
Pack current is about 1 A worst case, discharging at the converter's ~6.1 V
cutoff or charging at the default.

The fuse is the only protection for faults the HY2120-AB cannot see: a short on
the cell side of the FETs, between PACK+ and B−, or the FET pair failing short.
For faults it can see, the fuse usually opens first (see
[HY2120-AB](#hy2120-ab--primary)). 100 A interrupting rating matters because an
RC pack can source well over 100 A into a short. It is soldered, not socketed:
any fault upstream of BAT is on-board copper or a failed part, so when the fuse
opens the board has already failed.

A pack hot-plug charging the BAT and SYS capacitance lets through about
0.06 A²s, far below the fuse's rating.

### Pack connector — J4

JST S3B-XH-A, right-angle: pin 1 PACK+, pin 2 mid-tap, pin 3 PACK−. Power and
sensing share the connector, so a missing lead cannot leave the protectors
blind. There is no reverse-polarity protection; the key and the pin order are
the protection.

**RC packs connect through an adapter harness**, not their balance lead alone.
RC balance wiring is 24–26 AWG sense wire. The harness takes PACK+ and PACK−
from the pack's main plug and only the mid-tap from its balance plug, and
terminates in a 3-pin XH plug with 22 AWG on the power conductors. The balance
plug's outer wires stay unconnected so the two paths are never paralleled; if
the balance plug comes loose, the mid-tap floats and the HY2120-AB holds the
FETs off. 18650 packs are built with a 22 AWG three-wire XH lead directly.

---

## Telemetry implementation

| Device | Address | Measures |
|---|---|---|
| BQ25798 | 0x6B | VBUS, IBUS, VBAT, IBAT, VSYS, TS, die temperature, charge state |

The BQ25798 is the only device on the bus. It runs from its own inputs and the
pack, so it is powered in every state in which SYS is up — and SYS is up in
every state in which the tracker is powered. The tracker's pull-ups therefore
never back-feed it through SDA/SCL.

The CH224A's I2C is not connected (see [USB-C — CH224A](#usb-c--ch224a)). This
board fits no I2C pull-ups and has no local 3.3 V rail.

---

## Output converter — TPS62933F

PS1. **The F suffix is mandatory.** The base TPS62933 has spread spectrum and
drops into PFM at light load. The F variant runs forced continuous conduction at
a fixed frequency across the whole load range, with no spread spectrum.

| Item | Value |
|---|---|
| Input | SYS |
| Frequency | 500 kHz, RT open |
| Inductor | L1, 8.2 µH |
| FB divider | R9 82 kΩ / R10 15 kΩ → ~5.17 V |
| EN divider | R1 43 kΩ / R2 10 kΩ → starts at ~6.4 V (6.75 V max), stops at ~6.1 V (5.74 V min) |
| CIN | on the shared SYS node (see the charger's capacitor table), 25 V |
| COUT | 3 × 47 µF 1206 10 V + 100 nF |
| CBST | 100 nF |
| CSS | 33 nF |

~5.17 V sits inside the tracker's 5.0–5.3 V window and puts the E22 above 5 V
at its supply pin after the tracker's two switch drops.

COUT is about 50–60 µF effective at 5.17 V bias. The converter also sees the
tracker's own bulk through the interface, roughly 40 µF more. The 100 nF sits
at the output for switch-node ringing.

EN has an internal 0.7 µA pull-up and a 1.4 µA hysteresis current, both
flowing through the upper resistor, and thresholds of 1.21 V rising (1.28 V
maximum) and 1.17 V falling (1.10 V minimum). With 43 kΩ / 10 kΩ:

- Start is 6.38 V typical and 6.75 V worst case, below the charger's 7 V
  minimum system voltage. With USB present SYS always clears it, so the tracker
  powers up from USB even with a flat pack.
- Stop is 6.11 V typical (about 3.05 V per cell) and 5.74 V worst case, so the
  converter shuts off while still in regulation.
- About 0.3 V of hysteresis exceeds what the pack recovers when the load drops,
  so the output does not cycle at cutoff.

The divider draws about 120 µA while SYS is up and nothing in ship mode. The
HY2120-AB's 2.30 V per cell over-discharge is the floor below the converter's
cutoff.

500 kHz rather than 1.2 MHz keeps maximum duty high enough that the converter
holds regulation down to roughly 5.4 V input without entering frequency
foldback.

---

## Power control implementation

There is no hardware power switch. Whenever SYS is above the EN threshold, the
output is on.

Off is the BQ25798's ship mode: an I2C command opens the internal BATFET, so
SYS and the TPS62933F input collapse together and the pack sees only ship-mode
leakage. /QON low or an input plug-in exits it. No latch, switch or always-on
rail is needed, and nothing on this board draws from the pack in the off state
except the charger and the two cell protectors (BQ29209 3 µA typical).

On the tracker side, /QON is driven by a button to GND through one half of a
Schottky pair, never directly by a GPIO. An unpowered GPIO's ESD clamp holds the
line low, and a long-held /QON triggers the charger's system power reset.

The BQ25798's internal pull-up is the line's only pull-up; neither board adds
one. A pull-up to a rail that dies in ship mode would hold /QON low whenever the
board is off and wake it straight back up.

---

## Interface implementation

J3: 2 × 6, 0.1" male pin header, vertical, hand-fitted.

See the pinout in [LoRanger_2S_Power.md](LoRanger_2S_Power.md#interface).

The output uses two pins to share the ~1 A peak.
D+ and D− are adjacent and guarded by GND.

**CARRIER_ID: R11, 1.0 kΩ 1 % from pin 11 to GND**, read against the tracker's
10 kΩ pull-up. Fitted on every build.

---

## Mechanical

Back-to-back with the tracker, 4-layer, maximum copper between. Inner planes are
near-transparent at the switching fundamental and good shields at 433 MHz and
1575 MHz, which is where harmonics land.

**Truncate this board short of the tracker's GPS antenna. Do not void it.** A
void ringed by plane is an aperture and still loads the antenna; truncation
removes the copper and the FR4, whose dielectric constant detunes a ceramic chip
antenna. Setback is the W3011 keepout plus stack height plus 10 mm. Stitch the
truncated edge through all four layers.

- Keep the TPS62933F input loop, switch node and output loop, and the BQ25798
  switch nodes, away from the truncated end.
- Place C18–C21 tight to L1 and the GND return, away from the FB node.
- Pack and auxiliary connectors at the far end from the GPS.
- **TH1 header at the pack end**, so the thermistor lead reaches the cells.
- **B− is its own copper.** Run PACK− from J4 to the FET pair and to the
  protectors' reference pins; it touches GND only through the FETs. Keep the
  protectors' filter capacitors at their pins, returned to B−.
- **Protection FETs and fuse sized for heat, not current.** About 1 A
  continuous; copper under the FET pair for the short-circuit transient.
- Standoffs close to the truncation line; the GPS end is cantilevered.
- The E22's U.FL pigtail needs mechanical clearance, not a copper void.
- Bond the two boards' grounds at multiple points through metal standoffs on
  H1–H4. A single bond makes the pair a dipole driven by the converters.

**Shield frame.** H5 is a Leader Tech SMS-457F two-piece shield frame,
27.2 × 33.1 mm and 6.0 mm tall, with all 22 pads on GND. The stack spacing
between the boards must clear its height plus the cover.

### Test points

| Ref | Net | Use |
|---|---|---|
| TP1 | USB_PWR_IN | receptacle VBUS — negotiated USB voltage |
| V_EXT1 | V_EXT | auxiliary input |
| GND1 | GND | scope and meter ground |

---

## Noise discipline

The tracker prohibits switching regulators; this board is where they live.

**Fixed frequency, no spread spectrum.** Spread trades a discrete spur for a
raised broadband floor. At SF8/BW62.5 a spur outside the passband costs nothing;
a raised floor costs sensitivity everywhere.

**Do not design around harmonic placement.** What reaches 433 MHz is
switch-node ringing, set by loop inductance and FET capacitance, and it does not
move with f_SW.

What actually attenuates, in order of effect:

1. **Input loop area** — CIN and the power-ground loop, for both converters.
   Wide, short, small.
2. **Switch node copper** — short, wide, minimum area.
3. The four-layer shield and the truncation setback.

**Reverse coupling.** A 1 W PA near the TPS62933F feedback node can rectify onto
FB and shift the setpoint during transmit. Keep the FB node small and out from
under the E22's footprint.

The BQ25798 switches only while charging. A tracker transmitting while on
charge sees both converters running.

---

## Bill of materials — key parts

| Function | Part | LCSC |
|---|---|---|
| Charger | BQ25798RQMR | C2876593 |
| PD sink | CH224A | C42459160 |
| Output converter | TPS62933FDRLR | C5219272 |
| Input and protection FETs | AON7544, Alpha & Omega | C315567 |
| Primary protector | HY2120-AB | C168776 |
| Secondary protector and balancer | BQ29209DRBR | C139352 |
| Balance-enable switch | 2N7002 | C8545 |
| Pack fuse | AEM MF2410F2.000TM, 2 A | C83797 |
| Pack connector | JST S3B-XH-A, right-angle | hand-fitted |
| Input TVS (U1, U3) | TVS2200DRVR or TVS1800DRVR, Texas Instruments only | C523793 / C2649846 |
| Gate clamps | BZT52C15 | C19077412 |
| Charger inductor | 2.2 µH, FXL0650-2R2-M | C475528 |
| Converter inductor | 8.2 µH, FXL0650-8R2-M | C475529 |
| Converter output capacitors | 47 µF 10 V 1206 | C96123 |
| ID resistor | 1.0 kΩ 1 % | C21190 |
| USB-C receptacle | TYPE-C-2MD-16P, 20 V, 3 A | C42418793 |
| STAT LED | 0805 | C2297 |
| Thermistor | Semitec 103AT-2, leaded, hand-fitted | |
| Shield frame (H5) | Leader Tech SMS-457F | none — Mouser 861-SMS-457F |

Use the Alpha & Omega AON7544 only; other manufacturers' parts listed under the
same number are not equivalents.

The input TVS is either TI part; both are the DRV package on the same footprint.
Part-number copies from other manufacturers (ElecSuper, Maxinmicro, Leiditech)
are not equivalents.

**Hand-fitted after assembly**, DNP in the assembly BOM: J2, J3, J4, TH1 and H5.

**Not fitted:** R25 (ILIM_HIZ position marked OPEN) and JP1 (solder jumper,
open).

---

## Bench verification

1. **PROG.** Before connecting a pack, power from USB and read REG0x0A CELL over
   I2C. It must report 2S.
2. **Charge with no tracker.** Confirm the pack charges at ~1 A to 8.4 V with
   nothing on the interface.
3. **USB sources.** Charge from a plain 5 V source, then a PD source offering
   15 V. Confirm 5 V fallback, then that 15 V is negotiated: TP1 reads 15 V and
   the BQ25798's VBUS reading agrees.
4. **V_EXT.** Charge from 12 V on V_EXT. With USB and V_EXT both present,
   confirm one pair conducts and the other blocks.
5. **Solar.** Charge from a panel on V_EXT with MPPT disabled, then enabled by
   the tracker; compare input power and confirm VINDPM follows the sampled
   open-circuit voltage.
6. **JEITA.** Cool and warm TH1 and confirm charge suspends outside the
   window. Unplug TH1, then short it, and confirm charging is blocked both
   ways.
7. **Flat-pack USB start.** With a pack below ~6.1 V (output off on battery),
   plug in USB and confirm the output comes up.
8. **Converter output.** ~5.17 V at pins 1/2 across pack voltage, no load and at
   1 A. With a bench supply in place of the pack, confirm the output stops near
   6.1 V and restarts near 6.4 V. Scope a 0 → 800 mA load step for ringing.
9. **Ship mode.** Command ship mode over I2C; confirm the output drops and
   measure pack drain. Confirm /QON and USB plug-in each restore it.
10. **Telemetry.** Read the BQ25798 at 0x6B with the tracker's Qwiic rail off;
    compare its IBAT with a bench meter in series with the pack. Confirm nothing
    answers at 0x22/0x23.
11. **USB data.** Program the tracker through this board's receptacle.
12. **Ripple and DC shift.** Scope the output during sustained transmit, on
    battery and on charge.
13. **Receiver floor.** Compare the tracker's noise floor on this board against
    a bench supply, on battery and while charging.
14. **Carrier ID.** Confirm the tracker decodes ID 1.
15. **J4 pin order.** Before first connection, meter each harness and pack lead
    against J4: pin 1 PACK+, pin 3 PACK−. On RC harnesses, also confirm pin 2
    is the balance mid-tap and that the balance plug's outer wires are not
    connected.
16. **Protection, on a cell simulator.** Replace the pack with two adjustable
    supplies in series (or a resistor-divider simulator) so each cell can be
    set independently:
    - Raise one cell to 4.30 V: OUT goes high after ~2 s and charging stops,
      FETs still closed. Lower it by 0.4 V: charging resumes.
    - Raise one cell to 4.35 V: the HY2120-AB opens the charge FET.
    - Lower one cell to 2.30 V: the discharge FET opens and the output drops.
      Apply USB and confirm the pack reconnects and precharges.
    - Confirm B− and P− separate when the FETs open.
17. **Balancing.** With a 50 mV mismatch and USB present, measure ~10 mA on the
    high cell's side; confirm it stops when the cells match. Remove all inputs
    and confirm the balance current is zero and /CB_EN sits high.
18. **Ship-mode drain.** Measure pack current in ship mode with both protectors
    fitted.
