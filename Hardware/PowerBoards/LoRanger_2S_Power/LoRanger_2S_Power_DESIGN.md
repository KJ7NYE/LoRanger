# LoRanger 2S Power Board — Design Notes

**Carrier ID 1.** How the board is built and why: part configuration, component
values, layout rules and bench verification. What the board does and how to use
it is in [LoRanger_2S_Power.md](LoRanger_2S_Power.md). Origin and license are
stated there as well.

Schematic: `Hardware/PowerBoards/LoRanger_2S_Power/`.

---

## Architecture

```
USB-C ─ TVS2200 ─ TPS25730S sink ─ AON7544 ×2 ─ VBUS_SW ─ ACFET/RBFET ─┐
 (CC1/CC2)        5–15 V, ≤3 A     (common drain)          (VAC1)       │
 (D+/D− ──────────────────────────────────────────── to interface)     ├─ BQ25798 ─ BAT+ ─ 10 mΩ ─ PACK+ ─ protected 2S pack
V_EXT ─ TVS2200 ──────────────────────────────────── ACFET/RBFET ─────┘   │  (2S, 750 kHz)        (INA226)
                                                       (VAC2)              │
                                                                          SYS ─ TPS62933F ─ 5.17 V ─ interface
                                                                                500 kHz FCCM
```

Cell over-voltage, under-voltage and over-current protection belong to the
pack's own PCM; this board fits none.

Everything that keeps the pack safe while charging — charge voltage, charge
current, thermal qualification — runs from pin straps at power-on and works with
the tracker's MCU dead and with no I2C traffic. I2C on this board is telemetry
and power-off control, not a safety path.

---

## Inputs

### USB-C — TPS25730S

The TPS25730S is a strap-configured USB PD sink. It negotiates the highest
source voltage inside its window and falls back to plain 5 V from non-PD
sources. No firmware and no configuration load are involved.

| Strap | Divider (from LDO_3V3) | Decode | Setting |
|---|---|---|---|
| ADCIN1 | 0 Ω to GND | 0 | minimum 5 V |
| ADCIN2 | 10 kΩ / 47 kΩ | 5 | maximum 15 V |
| ADCIN3 | 0 Ω to GND | 0 | operating current 0 A |
| ADCIN4 | 82 kΩ / 10 kΩ | 1 | maximum current 3 A |

**15 V maximum** because nearly every PD charger offers 15 V, many skip 12 V, and
9 V into an 8.4 V pack runs the charger in its buck-boost transition region. 15 V
is a clean buck into 2S with margin under the TVS2200 and the 25 V input
capacitors.

**3 A maximum** because 5 A needs an e-marked cable, and 45 W is well above any
2S charge rate this board uses. **0 A operating current** means no capability
mismatch is ever flagged, so weak sources are still accepted.

The sink path is two AON7544 N-FETs in common-drain: one source on VBUS, driven
by GATE_VBUS; the other on VBUS_SW, driven by GATE_VSYS. Each gate has a 15 V
zener to its own source and a 300 Ω series resistor.

A TVS2200 sits on VBUS at the receptacle. Its job is hot-plug ringing: cable
inductance against the input capacitance overshoots toward twice the bus
voltage on insertion, which at a 15 V contract reaches the absolute maximum of
both the TPS25730 and BQ25798 VBUS pins.

CC1 and CC2 run directly to the TPS25730 with 330 pF each. D+ and D− do not
touch any part on this board; they run straight to the interface connector.

### Auxiliary DC — V_EXT

A 2-pin JST-XH or JST 2.0 mm input, 5–20 V, with its own TVS2200. It feeds
VAC2 through its own ACFET/RBFET pair.

The 20 V ceiling is set by the TVS2200's 22 V standoff and the 25 V input
capacitors. A solar panel's open-circuit voltage rises roughly 0.3 %/°C below
25 °C, so a panel rated near 17.5 V Voc reaches about 20 V at −20 °C.

**Solar MPPT** is a BQ25798 feature controlled over I2C: with MPPT enabled, the
charger periodically pauses to sample the panel's open-circuit voltage and sets
its input-voltage regulation (VINDPM) to a fraction of it. It is disabled at
power-on, so it is a tracker firmware function; a register reset returns it to
disabled. With MPPT off, the panel still charges through the default VINDPM
behavior, which keeps the panel from collapsing but does not track its maximum
power point. Nothing safety-related depends on MPPT.

The TVS2200 is unidirectional, so a reversed V_EXT forward-biases it. That is
the only reverse-polarity element on this input.

### Dual-input selection

Each input has a back-to-back AON7544 pair driven by the BQ25798's ACDRV1 and
ACDRV2, with a 15 V gate-clamp zener and 300 Ω gate resistor per pair. VAC1
senses the USB side (VBUS_SW) and VAC2 senses V_EXT, each on the input side of
its pair. The charger selects between them internally with no host involvement.

---

## Charger — BQ25798

Buck-boost, so the same part charges 2S from a negotiated 15 V (buck) or a plain
5 V fallback (boost). Its integrated NVDC power path supplies SYS from the input
whenever one is present, which is how USB powers the tracker regardless of pack
state.

| Pin | Setting | Result |
|---|---|---|
| PROG | 8.2 kΩ 1 % | 2S, 750 kHz |
| TS | 5.23 kΩ from REGN, 30.1 kΩ to GND, TH1 | JEITA charge qualification |
| BATP | 100 Ω to BAT+ | battery sense |
| ILIM_HIZ | 0 Ω to REGN | input-current clamp ≈ 5 A, so the 3 A POR default governs |
| /CE | GND | charge always enabled |
| /QON | interface pin 12 | ship-mode exit (see Power control) |
| STAT | LED, 1 kΩ from REGN | charge status |
| D+/D− | not connected | no BC1.2 detection |
| SDRV | 1 nF | no external ship FET |
| /INT | not connected | |

PROG sets the power-on defaults for 2S: **1 A charge current, 8.4 V charge
voltage, 7 V minimum system voltage.** The tracker can raise charge current over
I2C, but any watchdog expiry or register reset returns the charger to these
defaults. With no host, the pack charges at 1 A to 8.4 V.

750 kHz requires the 2.2 µH inductor; the 1.5 MHz setting only works with 1 µH.

Input current limit is 3 A at power-on. On a 5 V source that cannot supply it,
the charger's input voltage regulation holds VBUS up by reducing current, so a
weak source charges slowly rather than browning out.

The **JEITA** window suspends charging below roughly 0 °C and above roughly
60 °C, with reduced current or voltage in the cool and warm bands. Its main job
here is cold-charge inhibit on outdoor fixed installs.

**TH1 is a 103AT-2 class NTC mounted on this board**, so it measures ambient
air at the board, not the cells. On a pack sharing the enclosure that tracks
cell temperature slowly but closely enough for cold inhibit. Board heat biases
it warm: the BQ25798, its inductor and the TPS62933F all dissipate while
charging, and a TH1 that reads warmer than the cells can allow charging of a
pack that is still below 0 °C.

| Node | Capacitance | Rating |
|---|---|---|
| VBUS | 2 × 10 µF + 0.1 µF | 25 V |
| PMID | 3 × 10 µF + 0.1 µF | 25 V |
| SYS | 10 µF class bulk + 0.1 µF | 16 V |
| BAT | 2 × 10 µF | 16 V |
| REGN | 4.7 µF | 10 V |

---

## Telemetry implementation

| Device | Address | Measures |
|---|---|---|
| BQ25798 | 0x6B | VBUS, IBUS, VBAT, IBAT, VSYS, TS, die temperature, charge state |
| INA226 | 0x40 | pack current and voltage on a 10 mΩ high-side shunt between PACK+ and BAT+ |

**Local 3.3 V — TPS70933.** A TPS70933 runs from SYS with EN tied to its
input, so it is on whenever SYS is. Its output (3V3Low) powers the INA226, the
INA226 Alert pull-up and the TPS25730's VIN_3V3. Nothing crosses the interface
toward this board except signals.

The tracker's I2C pull-ups sit on the tracker's MCU rail. SYS is up in every
state in which the tracker is powered, so the telemetry devices are always
powered when the bus is pulled up and are never back-fed through SDA/SCL. The
reverse case — SYS up with the TPS62933F below its EN threshold and the tracker
off — leaves the bus with no pull-up source, which is harmless.

The TPS25730 also runs from VBUS through its own LDO whenever USB is present, so
PD negotiation works with the pack flat and SYS down.

The INA226 (A0 and A1 to GND) draws about 0.33 mA converting and about 2 µA in
power-down. In ship mode SYS collapses and the LDO and both telemetry devices go
with it. This board fits no I2C pull-ups.

---

## Output converter — TPS62933F

**The F suffix is mandatory.** The base TPS62933 has spread spectrum and drops
into PFM at light load. The F variant runs forced continuous conduction at a
fixed frequency across the whole load range, with no spread spectrum.

| Item | Value |
|---|---|
| Input | SYS |
| Frequency | 500 kHz, RT open |
| Inductor | 8.2 µH |
| FB divider | 82 kΩ / 15 kΩ → ~5.17 V |
| EN divider | 430 kΩ / 100 kΩ → starts at ~6.4 V |
| CIN | 2 × 10 µF + 100 nF, 16 V |
| COUT | 47 µF, 1206, 10 V minimum |
| CBST | 100 nF |
| CSS | 33 nF |

~5.17 V sits inside the tracker's 5.0–5.3 V window and puts the E22 above 5 V
at its supply pin after the tracker's two switch drops.

The EN start threshold of ~6.4 V is below the charger's 7 V minimum system
voltage, so with USB present SYS always clears it — the tracker powers up from
USB even with a flat pack. On battery alone, the converter starts once the pack
is above ~6.4 V; the pack's PCM sets the floor below that.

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
except the charger itself.

On the tracker side, /QON is driven by a button to GND through one half of a
Schottky pair, never directly by a GPIO. An unpowered GPIO's ESD clamp holds the
line low, and a long-held /QON triggers the charger's system power reset.

The BQ25798's internal pull-up is the line's only pull-up; neither board adds
one. A pull-up to a rail that dies in ship mode would hold /QON low whenever the
board is off and wake it straight back up.

---

## Interface implementation

2 × 6, 0.1" shrouded and keyed — a box header for stacked builds, or a 12-way
IDC ribbon for cabled builds. The shroud prevents reversed insertion.

See the pinout in [LoRanger_2S_Power.md](LoRanger_2S_Power.md#interface).

The output uses two conductors because 28 AWG ribbon carries about 1 A per wire.
D+ and D− are adjacent and guarded by GND.

**CARRIER_ID: 1.0 kΩ 1 % from pin 11 to GND**, read against the tracker's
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
- Pack and auxiliary connectors at the far end from the GPS.
- **TH1 away from heat.** Place it at a board edge, as far as possible from the
  BQ25798, both inductors and the TPS62933F, with no copper pour tying it to
  their thermal pads. A routed slot between TH1 and the power section helps.
  Nearest the pack is best.
- Standoffs close to the truncation line; the GPS end is cantilevered.
- The E22's U.FL pigtail needs mechanical clearance, not a copper void.
- Bond the two boards' grounds at multiple points through metal standoffs. A
  single bond makes the pair a dipole driven by the converters.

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
| Charger | BQ25798RQMR | C2862876 |
| PD sink | TPS25730SRSMR | C22390380 |
| Output converter | TPS62933FDRLR | C5219272 |
| Input FETs (×6) | AON7544, Alpha & Omega | C315567 |
| Input TVS (×2) | TVS2200DRV | C523793 |
| Pack monitor | INA226 | |
| Gate clamps (×4) | BZT52C15 | C19077412 |
| Charger inductor | 2.2 µH | C5349701 |
| Converter inductor | 8.2 µH, FXL0650-8R2-M | C475529 |
| Telemetry LDO | TPS70933DBVR | C89347 |
| Shunt | 10 mΩ, 2512 | C840621 |
| ID resistor | 1.0 kΩ 1 % | |

Use the Alpha & Omega AON7544 only; other manufacturers' parts listed under the
same number are not equivalents.

---

## Bench verification

1. **PROG.** Before connecting a pack, power from USB and read REG0x0A CELL over
   I2C. It must report 2S.
2. **Charge with no tracker.** Confirm the pack charges at ~1 A to 8.4 V with
   nothing on the interface.
3. **USB sources.** Charge from a plain 5 V source, then a PD source offering
   15 V. Confirm 5 V fallback, then that 15 V is negotiated and delivered at
   VBUS_SW.
4. **V_EXT.** Charge from 12 V on V_EXT. With USB and V_EXT both present,
   confirm one pair conducts and the other blocks.
5. **Solar.** Charge from a panel on V_EXT with MPPT disabled, then enabled by
   the tracker; compare input power and confirm VINDPM follows the sampled
   open-circuit voltage.
6. **JEITA.** Cool and warm TH1 and confirm charge suspends outside the
   window. Then charge at 1 A in a cold chamber or freezer near 0 °C and
   compare TH1's reading (BQ25798 TS ADC) with a probe on the pack, to measure
   how far board self-heating biases it.
7. **Flat-pack USB start.** With a pack below 6.4 V, plug in USB and confirm the
   output comes up.
8. **Converter output.** ~5.17 V at pins 1/2 across pack voltage, no load and at
   1 A.
9. **Ship mode.** Command ship mode over I2C; confirm the output drops and
   measure pack drain. Confirm /QON and USB plug-in each restore it.
10. **Telemetry.** Read both devices at 0x6B and 0x40 with the tracker's Qwiic
    rail off; compare INA226 pack current with the BQ25798's IBAT. Confirm
    3V3Low is up with the tracker removed.
11. **USB data.** Program the tracker through this board's receptacle.
12. **Ripple and DC shift.** Scope the output during sustained transmit, on
    battery and on charge.
13. **Receiver floor.** Compare the tracker's noise floor on this board against
    a bench supply, on battery and while charging.
14. **Carrier ID.** Confirm the tracker decodes ID 1.
