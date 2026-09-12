# LoRanger 2S Carrier — 18650, USB charged

**Carrier ID 1.**

Two 18650 cells in series, charged from USB-C at 5 V, delivering 5.0 V to a
LoRanger tracker. Intended as the default field carrier: ultra marathons, sweep
crews, jetboat support, SAR volunteers — anywhere the tracker runs for a day or
more without mains.

Tracker-side interface requirements are in [POWER.md](POWER.md). This document
covers only what is on this board.

**Status:** specified, not drawn. No boards fabricated.

---

## Architecture

```
USB-C 5 V ─ BQ25886 ─ 2S pack ─ HY2120-AB + FETs ─ VSYS ─ [S1 → EN] ─ TPS62933F ─ 5.0 V ─ J1
  D+/D− shorted        4.20 V/cell   ~150 mΩ        6.0–8.5 V         500 kHz FCCM
  ILIM ≈ 2.4 A                       ~2 A trip                        6.8 µH
                                                                       │
                          INA219 ──────────────────────────────────────┴──── Qwiic
                       (3.3 V from tracker)
```

Two cells in 18650 holders. **There is no pack connector** — cells are installed
directly, and nothing on this board mates with a balance lead or a pigtail.

Everything safety-critical operates with the tracker's MCU dead and without I2C.
Nothing on this board requires a host, a watchdog, or a configuration step.

### Why 2S rather than 1S

The output converter runs continuously in the field, feeding a cable to a board
mounted back-to-back with a 70 cm receiver and a GPS front end, while the PA
keys. A buck has continuous output current; a boost delivers charge in bursts at
the switching frequency. **Put the buck where the noise costs you.**

Independently: a buck holds regulation to the AFE's cutoff, so cell protection
sets the usable floor. At 1S the boost's low-input behaviour under load sets it
instead, and the pack sag from roughly double the input current at the bottom of
discharge ends the discharge early.

The cost is that a 5 V source cannot charge a 2S pack with a plain buck charger,
which is what the boost topology on the charge side resolves.

---

## Charger — BQ25886

Standalone boost charger, 5 V USB in to a 2S pack. LCSC C2765094, VQFN-24-EP
4 × 4 mm, Extended tier.

**No I2C and no watchdog.** It initiates and completes a charge cycle without
host involvement, which is what satisfies the MCU-dead constraint at the part
level. Integrated NVDC power path, so no external pass FET is needed and
termination still works with the tracker drawing load. Integrated JEITA and NTC
handling on the TS pin provides the required thermal qualification.

### Configuration

| Pin | Setting | Reason |
|---|---|---|
| VSET | populated for 8.4 V | 4.20 V/cell. **Do not float or short.** 39 kΩ selects 8.8 V, which is 4.4 V/cell |
| ICHGSET | populated | floating disables charge |
| ILIM | ceiling ≈ 2.4 A | **must not float** — an open ILIM limits input current to zero |
| D+/D− | **shorted at the receptacle** | forces DCP detection |
| OTG | tied low | buck mode runs only with no adapter present and would back-drive the receptacle |
| TS | 103AT-2 in contact with cells | JEITA qualification |

**D+/D− shorted is deliberate.** DCP is the only detection result that enables
the input current optimiser, which then probes the source and finds its real
capability instead of assuming one. Without it an unrecognised USB-C charger
enumerates as an unknown 5 V adapter and is held to 500 mA. The consequence is
that this receptacle is power-only — no data, ever.

**STAT LED is not optional.** Repeated poor-source faults latch the device into
HIZ until the adapter is re-plugged. Without an indicator that is a silent charge
failure with no other symptom.

### Charge rates, 3000 mAh cells

| Source | Charge current | Time |
|---|---|---|
| DCP, 3 A capable | ~1.9 A (2.2 A part cap) | ~1.8 h |
| CDP, 1.5 A | ~0.94 A | ~3.5 h |
| SDP or unrecognised, 500 mA | ~0.31 A | ~10 h |

The fail direction is slow, not zero. Any USB source charges this pack.

### Input limits

VBUS operating tops out at 6.2 V, with OVP rising at 6.2–6.6 V and 20 V absolute
maximum. **This is a 5 V-only board.** It cannot take a PD trigger, a 9 V supply,
or a vehicle input, and no fork of it should add one — see the separate vehicle
carrier instead. Over-voltage stops the converter rather than destroying it, so
the failure is safe.

---

## Protection — HY2120-AB

2S protection controller driving one dual-N FET package in the low-side return,
sized around 150 mΩ total for a trip near 2 A against a ~0.75 A working
discharge.

| | Value | Reason |
|---|---|---|
| Overcharge detect | 4.35 V/cell | 150 mV over the charger's 4.20 V target, so cell divergence does not nuisance-trip it |
| Overcharge release | 4.15 V/cell | |
| Overdischarge detect | 2.30 V/cell | well below the converter's working cutoff, so it is a true backstop |
| Overdischarge release | 3.00 V/cell | |
| VDIP | 300 mV | trip current set by FET R_DS(on), not by the controller |

**The AB suffix was chosen for overcharge headroom, not for its current
threshold.** With no balancing on this board, cells will diverge, and a
pack-level 8.4 V with 100 mV of divergence puts one cell at 4.25 V. Variants at
4.25 or 4.28 V leave too little margin and nuisance-trip a healthy pack.

The 300 mV VDIP is the coarsest in the family, which is acceptable because trip
current is VDIP divided by FET resistance and the FETs are the free variable. It
does put ~150 mΩ in series with the pack: at a ~1.3 A transmit peak that is
roughly 200 mV of additional sag, which is why the converter's UVLO divider must
sense on the **load side** of these FETs.

**One-time chip fuse on the pack node.** Not a PPTC — a 1206L200 derates to 1.5 A
hold at 60 °C and nuisance-trips on charge, and usable capacity matters more here
than field resetability.

### Threshold layering

Two deliberately separated tiers:

| Tier | Where | Value | Fires |
|---|---|---|---|
| Working cutoff | TPS62933F EN UVLO | 6.0 V (3.00 V/cell) | every normal deep discharge |
| Protection | HY2120-AB | 4.6 V (2.30 V/cell) | essentially never |

Setting both near the same value makes them race and the pack shuts off at an
unpredictable one of the two. The separation also means the AFE tripping is a
genuine fault indication rather than a routine event.

---

## Converter — TPS62933F

**The F suffix is mandatory.** The base TPS62933 carries frequency spread
spectrum and drops into PFM at light load. Together that is a variable-frequency
converter with a jittered centre, separated from a 70 cm receiver by nothing but
ground plane. The F variant is
FCCM — fixed frequency across the whole load range — and has no spread spectrum.

| Item | Value |
|---|---|
| Part | TPS62933FDRLR, SOT-5X3 DRL 8-pin, Extended tier |
| Frequency | 500 kHz, RT floating (no part fitted) |
| Inductor | 6.8 µH, ~3 A class |
| FB divider | 52.5 kΩ / 10.2 kΩ, 1 % |
| CIN | 2 × 10 µF + 100 nF at the VIN/GND pins |
| COUT | 2 × 22 µF 16 V (≈20 µF effective) |
| CBST | 100 nF |
| RBST | 0 Ω, footprint for ≤10 Ω |
| CSS | 33 nF — **6.8 nF minimum, must not float** |
| CFF | 10 pF, DNP |
| Input range seen | ~6.0–8.5 V |

### Frequency

500 kHz rather than 1.2 MHz for duty-cycle reasons, not noise reasons. Maximum
duty without foldback is 1 − t_OFF(min) × f_SW:

| f_SW | D_max | V_IN minimum for 5.0 V |
|---|---|---|
| 500 kHz | 0.93 | **5.38 V** |
| 1.2 MHz | 0.83 | **6.01 V** |

At 1.2 MHz the foldback threshold lands exactly at the 6.0 V pack floor, so the
converter would enter frequency foldback across the bottom of discharge —
reintroducing the variable frequency the F variant exists to avoid. 500 kHz
leaves ~600 mV of margin.

Do not increase the inductor for quieter ripple: below roughly 0.3 A peak-to-peak
the part is prone to subharmonic oscillation.

### EN and the master switch

The EN pin's divider sets a VIN UVLO with independent start and stop thresholds.
**Stop at 6.0 V**, sensed on the load side of the AFE FETs.

EN floats to *enable*, so the master switch must pull it down. The switch sits in
the lower leg of the UVLO divider — closed is off — and carries microamps, never
load current.

**The master switch is on this board, and it gates the converter only. It must
never gate the charger.** The pack has to charge with the tracker switched off.
The hierarchy cannot run the other way: the tracker's rails derive from what this
board supplies.

### Schottky VIN→VOUT

Anode on VOUT, cathode on VIN. When the AFE FETs open, the input collapses while
output capacitance plus the tracker's input capacitor hold 5 V, and the datasheet
warns against letting the input fall more than 0.3 V below the output. This is
not a hypothetical case — it is what happens every time the protection trips.

---

## Cells

Two 18650 in holders. **Matched cells, and silkscreen "REPLACE IN PAIRS."**

### No balancing

Every balancing part that integrates with a monitor is host-controlled, and this
board charges with the tracker switched off — which is exactly when balancing
would need to run. A standalone automatic balancer is the correct answer if
divergence proves real.

The HY2120-AB's 150 mV of overcharge headroom is what makes shipping without
balancing defensible. **Measure per-cell divergence after a season of real charge
cycles before deciding.** If it stays in the tens of millivolts, the decision was
right. If it reaches the low hundreds, add a standalone balancer on the respin —
with data behind it.

### NTC

103AT-2 in physical contact with the cells, feeding the BQ25886's TS pin. Not a
0603 on the PCB — the whole reason cells moved off the tracker was that a board
NTC measures the board.

---

## Monitoring — INA219

One INA219 on a **10 mΩ** high-side shunt, powered from the tracker's Qwiic 3.3 V
so it contributes nothing to standby drain and comes up and down with the
tracker's own rails.

10 mΩ, not 100 mΩ: there is already ~150 mΩ of AFE FET in series with the pack
and no reason to add to it. At 0.75 A the shunt sees 7.5 mV, 13 mV at transmit
peak — well inside range and comfortably above the LSB.

**This is the only path to pack state in the system.** The converter hides the
pack from the tracker's own rail sense, so without this there is no telemetry at
all.

Not a fuel gauge. No state of charge percentage. Turning volts and amps into
something a net control operator can use is firmware work in the tracker fork; if
that work is not going to happen, the part is decoration.

Set the address deliberately and document it. Carriers are the only path to a
third Qwiic device and an address collision is the tracker's problem to debug.

### Per-cell monitor footprint

Lay out a footprint for a per-cell monitor with its cell taps, sense resistor and
thermistor pads, and **leave it unpopulated.** Per-cell voltage is the one
measurement that would validate the no-balancing decision, and the only one that
cannot be retrofitted without a respin. The pads are free; the part, its Extended
fee, and its driver are not.

---

## Interface

One of two mutually exclusive paths, per [POWER.md](POWER.md). Populate one and
leave the other unfitted.

| | Path A — cabled | Path B — stacked |
|---|---|---|
| Power and ID | JST-PH 2.0 mm 5-pin | 5-pin, 0.1" |
| I2C and 3.3 V | 1 × Qwiic, straight through | 4-pin, 0.1" |

The tracker carries two on-board Qwiic ports now (J3 and J5), so a cabled carrier only needs one Qwiic connector of its own — it no longer has to provide a straight-through pair for a third device to chain off.

**ID resistor: 1.0 kΩ 1 % to GND.** This is mandatory on every build.

Qwiic rules: pull-ups depopulated by default and silkscreened to say so; pass the
tracker's 3.3 V through and never source it; state this board's Qwiic-rail bulk
capacitance so a full chain can be checked against the tracker's regulator.

On a cabled build, keep the run short. It carries pulsed current and its
inductance is in series with everything.

---

## Mechanical

Back-to-back with the tracker, 4-layer, maximum copper between. Inner planes are
near-transparent at the switching fundamental and excellent shields at 433 MHz
and 1575 MHz — which is the attenuation that matters, since harmonics are what
land in band.

**Truncate the carrier short of the tracker's GPS antenna. Do not void it.** A
void ringed by plane is an aperture and still loads the antenna; truncation
removes the copper *and* the FR4, whose dielectric constant detunes a ceramic
chip antenna. Setback is the W3011 keepout plus stack height, plus 10 mm of cheap
insurance. Stitch the truncated edge through all four layers.

- **Cells at the far end from the GPS.** A cell where the plane used to be
  defeats the truncation.
- **Keep the converter's input loop, switch node and output loop away from the
  truncated end entirely.**
- **Regulator away from the NTC.** Converter dissipation near a cell-contact
  thermistor biases JEITA qualification and can suspend charging on a warm day.
- Standoffs close to the truncation line — the GPS end is cantilevered. If a
  support post goes under the overhang, flank the antenna with two rather than
  one directly beneath.
- The E22's U.FL pigtail needs *mechanical* clearance — connector height, bend
  radius, strain relief — not a copper void. It is coax.
- **Bond the two grounds at multiple points via metal standoffs.** A single bond
  makes the pair a dipole driven by the converter.
- Mounting pattern shared with the tracker; connectors positioned to clear the
  tracker's own.

---

## Noise discipline

The tracker prohibits switching regulators; this board is where they are
permitted. That asymmetry is most of why the split exists, and it comes with
obligations.

**Fixed frequency, no spread spectrum.** Spread trades a discrete spur for a
raised broadband floor. At SF8/BW62.5 a spur outside the passband costs nothing;
a raised floor costs sensitivity everywhere.

**Do not design around harmonic placement.** 433 MHz is around the 868th harmonic
of 500 kHz. Nothing meaningful survives ordinary rolloff to harmonic 868 — what
reaches the band is the switch-node ring, set by loop inductance and FET
capacitance, and its frequency does not move when you change f_SW. RT floating is
specified 450–550 kHz, so the comb position is unknowable in any case.

What actually attenuates, in order of effect:

1. **Input loop area** — the CIN and power-ground loop is the dominant radiator.
   Wide, short, small.
2. **RBST** — a resistor under 10 Ω between BST and the bootstrap capacitor slows
   the high-side turn-on edge and directly reduces the switch-node spike. Fit the
   footprint even at 0 Ω; it is a bringup knob.
3. **Switch node copper** — short, wide, minimum area.
4. The four-layer shield and truncation setback above.

**Reverse coupling is underrated.** A 1 W PA near the converter's feedback node is
an RF ingress problem — rectification on FB shifts the setpoint during transmit.
Keep the FB node tiny and out from under the E22's footprint, and test for a DC
shift on the 5.0 V output during sustained transmit, not just ripple.

Consider a second-stage LC filter on the output, or at minimum lay a footprint
for one. It is the technique that attenuates in band rather than moving a comb
around, and retrofitting it after layout means moving the interface connector.

---

## Bill of materials — key parts

| Function | Part | Notes |
|---|---|---|
| Charger | BQ25886RGER | LCSC C2765094, VQFN-24-EP 4 × 4, **Extended** |
| Converter | TPS62933FDRLR | SOT-5X3 DRL, **Extended**, F suffix mandatory |
| Protection controller | HY2120-AB | verify LCSC availability of the AB suffix |
| Protection FETs | dual-N, ~150 mΩ total | one package; trip current is set here |
| Monitor | INA219 | Extended; DNP is a valid first-run choice |
| Fuse | one-time chip fuse | pack node, not PPTC |
| Inductor | 6.8 µH, ~3 A | |
| Shunt | 10 mΩ | |
| NTC | 103AT-2 | in contact with cells |
| ID resistor | 1.0 kΩ 1 % | mandatory |
| Cells | 2 × 18650 holder | matched cells |

Three Extended parts. Two are load-bearing and irreplaceable; the INA219 is the
one that can go DNP on the first run without losing anything except telemetry.

---

## Bench verification

1. **Charge with no tracker.** Confirm the pack charges with the master switch
   off. If it does not, the switch is gating the charger.
2. **Source detection.** Charge from a 3 A DCP brick, a 1.5 A source, and a laptop
   port. Confirm the input current settles at a sensible value for each and that
   the STAT LED behaves.
3. **Charge termination.** Confirm termination fires with the tracker attached and
   drawing load. This is what the NVDC power path is for; without it the safety
   timer eventually suspends charge instead.
4. **JEITA.** Warm and cool the NTC and confirm charge suspends outside range.
5. **Converter output.** 5.0 V ±2 % at the interface across a 6.0–8.4 V pack, no
   load and at 1 A.
6. **Working cutoff.** Discharge to 6.0 V and confirm the converter shuts off
   there, not the AFE. Verify the UVLO divider is sensing load-side by watching
   the cutoff hold steady during a transmit burst.
7. **AFE backstop.** Bench-supply the cell inputs down to 2.30 V/cell and confirm
   the FETs open. This should be the only time it ever happens.
8. **AFE trip under load.** Confirm the Schottky carries the output capacitance
   back and the converter does not misbehave.
9. **Ripple and DC shift.** Scope the 5.0 V output during sustained transmit. A DC
   setpoint shift is the RF ingress failure and is easy to miss if only ripple is
   measured.
10. **Receiver floor.** Compare the tracker's own received noise floor on this
    carrier against a bench supply. This is the measurement that decides whether
    the second-stage filter is needed.
11. **Standby.** Measure pack drain with the master switch off. Expect the
    charger's ~12–20 µA plus the converter's ~2 µA shutdown current.
12. **Carrier ID.** Confirm the tracker decodes ID 1.

---

## Open items

| Item | Status |
|---|---|
| BQ25886 VBAT_UVLO_RISING | not pulled — sets the converter's true input floor |
| BQ25886 charge voltage regulation accuracy | not pulled — goes against the AFE's 150 mV headroom |
| TPS62933F efficiency at 100 mA in FCCM | not read from the datasheet curve |
| INA219 IN+/IN− maximum with VS unpowered | not verified — 8.4 V sits there whenever the tracker is off |
| HY2120-AB LCSC availability | to confirm |
| EN UVLO divider values | not calculated |
| Floorplan | not started |
| Second-stage output filter | fit or footprint — not decided |
| Per-cell divergence after a season | the measurement that settles balancing |
