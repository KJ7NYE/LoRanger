# LoRanger Power Architecture

This document describes the power path on the LoRanger tracker board, the requirements it places on carrier boards, and the deliberate limitations of the design.

Read this before connecting anything to J1 or J2.

**Status:** schematic complete and verified against netlist. PCB layout is not complete. **Revision 2** — the on-board battery management of Rev 1 has been removed entirely. See [What changed and why](#what-changed-and-why).

---

## Overview

```
USB-C (VBUS) ── V_USB ──┐
                        ├── TPS2117 ── V_SYS ─┬─ TLV75733 ── 3.3V ──────┬─ ESP32-S3
J1/J2 (carrier) ─ V_AUX ─┘     (mux)           │                         ├─ I2C pull-ups
                                              │                         └─ D1
                                              │
                                              ├─ TLV75733 ── 3.3V_GPS ──┬─ ATGM336H
                                              │                         └─ D2
                                              │
                                              ├─ TLV75733 ── 3.3V_QWIIC ┬─ J3 / J5 (Qwiic)
                                              │                         └─ J4 (header)
                                              │
                                              ├─ TLV75733 ── SD_SWPWR ─── microSD (J6)
                                              │
                                              └─ SY6280 ── V_LORA ─────── E22-400M30S
```

Two inputs, one mux, five rails (MCU, GPS, Qwiic, microSD, radio). There is no battery, no charger, no fuel gauge, no fuse, and no protection FET on this board. All of that is a carrier board's responsibility.

The MCU rail is unconditionally enabled from V_SYS — there's no switch on the tracker. GPS and Qwiic are independently firmware-switched (`EN_PWR1`/`EN_PWR2` on IO36/IO37) for duty-cycling. The radio rail runs from V_SYS directly, not from 3.3V, and follows the MCU rail with no separate enable.

### What changed and why

Rev 1 carried a BQ24073 charger, a MAX17048 fuel gauge, a TPS3839 supervisor, two protection FETs, a 2 A fuse, and a pack connector — roughly 30 parts. Rev 2 removed all of it.

**The safety argument.** Every protective function on Rev 1 measured the wrong thing. The charger's temperature qualification used a 0603 NTC on the PCB, which cannot reach a cell through a connector and reads board temperature instead. The low-voltage cutoff sat behind connector and FET resistance rather than at the cells. Moving cells off the board moves the sensing to them, where it can actually work.

**The radio argument.** The E22-400M30S requires 5 V for guaranteed 30 dBm output. On Rev 1 it saw V_LOAD — 4.4 V with USB present, or roughly 3.5 V on battery after the charger's BAT-to-OUT drop and the load switch. The board never reached rated power in any operating mode. Rev 2 feeds it from a regulated system rail instead — currently ~4.93 V at the module pin from either USB or the 2S carrier, still short of the 5 V guarantee at today's 5.0 V carrier target (see [V_LORA](#v_lora)). A carrier regulating higher, within the 5.5 V absolute maximum, would clear it.

**The scope argument.** 1S pouch, 2S 18650, and 12 V vehicle are three different power designs. Solving them on the tracker means either a compromise or continuous redesign. Solving them on carriers means the tracker has one input specification, forever.

The cost is that a bare tracker is no longer a working device. It needs a carrier, or a USB source good enough to sustain transmit. See [Known limitations](#known-limitations-and-accepted-risks).

---

## Inputs

### USB-C (USB1) — bench and programming

5 V nominal. CC1 and CC2 are terminated with 5.1 kΩ to ground (R1, R2), so the board presents as a standard sink. There is no PD negotiation and no CC sensing.

The CC pulldowns are load-bearing beyond enumeration: with no PD capability advertised, a compliant source can only ever put 5 V on VBUS. That, plus carriers you design yourself, is what bounds both inputs to the mux's 5.5 V recommended maximum. **Anyone forking this design and adding PD negotiation would destroy the mux without touching the power section.**

C4 (10 µF, 0805, 25 V) sits at the connector. Its job is hot-plug ring damping, not decoupling — cable inductance resonating with source capacitance overshoots well past nominal for a microsecond or two on insertion, and the TPS2117's absolute maximum is 6 V. **Place it physically at USB1**, not near the mux; inductance between the connector and the cap is part of the resonant loop it is supposed to damp.

The USB shell is tied to ground through C3 (1000 pF) with JP1 available to bond it directly.

### J1 / J2 — power and ID from a carrier

Two physical options, same signals: J1 is a 0.1" 5-pin header (stacked carriers), J2 is JST-PH 2.0mm 5-pin (cabled carriers). Both carry GND / CARRIER_ID / **V_AUX** / reserved / GND. Power on the centre pin. A carrier populates one path, not both — see [TRACKER.md](TRACKER.md#connectors) for the connector-level detail and keying differences between them.

| Parameter | Value |
|---|---|
| Nominal | 5.0 V |
| Absolute maximum | 5.5 V |
| Minimum useful | ~4.5 V (below this the radio underperforms; below ~3.6 V the rails leave regulation) |
| Peak current | ~1 A |
| Input capacitance | C5, 10 µF 0805 25 V, at the connector |

The 5.5 V ceiling is enforced three times over: TPS2117 recommended maximum 5.5 V (6 V absolute), SY6280 operating maximum 5.5 V (6 V absolute), TLV75733 input maximum 5.5 V. Exceeding it damages parts in that order.

**There is no reverse-polarity protection on either input.** J2's JST-PH keying makes accidental reversal difficult; J1's plain 0.1" header has no keying at all, so reversal there depends entirely on the cable being wired correctly. Either way, a reversed supply exceeds the mux's −0.3 V limit and destroys it.

Peak current budget:

| Load | Current |
|---|---|
| E22 transmit burst | 650 mA typ, 800 mA transient |
| MCU rail (WiFi AP config mode) | ~120 mA |
| GPS rail (acquisition peak) | 100 mA |
| Qwiic allowance | 100 mA |
| **Peak total** | **~1 A** |

That fits either connector's power pin at 2 A rating with 2× margin, which is why one power pin suffices and the other two circuits are ground.

---

## Input mux

A TPS2117DRL (U2) arbitrates between the two inputs. SOT-5X3, 2.1 × 1.6 mm.

| Parameter | Value |
|---|---|
| Input range | 1.6–5.5 V (6 V absolute maximum) |
| On-resistance | 20 mΩ typ, 33 mΩ max over temperature |
| Continuous current | 4 A |
| Quiescent | 1.32 µA typ |
| Switchover time | 16 µs at 5 V, break-before-make |
| Soft-start | 1.7 ms at 5 V |
| Reverse current blocking | VOUT > VIN by 42 mV, 2 µs response |
| Thermal shutdown | 170 °C, 20 °C hysteresis |

### Priority and threshold

**VIN1 is V_USB and takes priority. VIN2 is V_AUX.** MODE is tied to V_USB, which puts the device in priority mode.

PR1 is driven by a resistor divider from V_USB: three 100 kΩ resistors in series (300 kΩ total) over one 100 kΩ resistor to ground, so the threshold is 4 × VREF. Same ratio as a single 300 kΩ/100 kΩ pair, split across more parts on the current schematic. **Individual resistor ref designators on this divider have moved across every recent netlist export — verify against the current netlist before citing one in a build note.**

| VREF corner | Switchover threshold |
|---|---|
| Minimum (0.92 V) | 3.68 V |
| Typical (1.00 V) | **4.00 V** |
| Maximum (1.08 V) | 4.32 V |

The worst-case high corner sits 430 mV below the 4.75 V USB-C minimum, so a compliant port will not be spuriously rejected. Resistor tolerance contributes about ±1.5 % against VREF's ±8 %, so the divider parts do not need to be better than 1 %.

**USB takes priority deliberately.** A bench session with a cable plugged in should not drain a carrier's pack. USB data runs directly to the ESP32-S3 and never touches the mux, so programming works regardless of which input is supplying power.

### Behavior by input state

| V_USB | V_AUX | Result |
|---|---|---|
| > 4.0 V | any | USB supplies. Radio sees ~4.93 V. |
| < 4.0 V | present | Hands over to carrier. Radio sees ~5.13 V. |
| absent | present | MODE at 0 V drops the device into highest-wins; V_AUX passes through with no threshold and no cliff. |
| absent | absent | Board off. |

That third row matters. With MODE tied to V_USB, an absent cable means MODE is low, which takes the device out of priority mode entirely — so a carrier pack can sag all the way to LDO dropout without the mux ever trying to hand over to a dead channel. **Wiring the priority the other way round would shut the board off at 4.0 V with a perfectly usable carrier attached, then oscillate as MODE fell.**

### Status output

ST is open-drain, pulled up 100 kΩ to 3.3 V, landing on IO35 as `/Src`. High means VIN1 (USB) selected; low means V_AUX, both channels off, or thermal shutdown.

### Switchover behavior

Break-before-make: for 16 µs the output is genuinely unpowered. At ~750 mA into the ~12 µF effective on V_SYS that is roughly a 1 V dip. Survivable for the regulators; noticeable at the radio if it happens mid-packet.

The device also refuses to close the new channel until VOUT has fallen below the incoming supply, which prevents cross-conduction and reverse current during normal handover.

### Reverse current blocking, and why there is no bulk capacitor

The datasheet recommends clamping the output or fitting about 100 µF where reverse current blocking is expected, to absorb the inductive spike when a channel opens.

That guidance assumes meaningful output inductance. Here V_SYS goes only to three LDO inputs and one load switch, all local, over short traces — call it 10–20 nH. With a 2 µs turn-off at 1 A:

```
V = L · di/dt = 20 nH × 1 A / 2 µs ≈ 10 mV
```

Negligible. A 100 µF 1210 was fitted and then removed; at 6.3 V rating against a 5.0 V rail it would have derated to roughly 10–20 µF effective, delivering less than the distributed ceramics it was meant to supplement while consuming board area the design does not have.

**This is a layout requirement rather than a part.** Keep the V_SYS ceramics tight to U2 pins 2 and 7, and keep the trace from the mux output to the first bulk capacitor short and wide. Confirm at bringup by scoping V_SYS during an aux hot-unplug — see [Bench verification](#bench-verification).

The cable-inductance case that genuinely bites is on the *input* side when J1 is pulled, and C5 handles that.

---

## Rails

| Rail | Source | Loads |
|---|---|---|
| V_SYS | TPS2117 (U2) | four LDOs, radio load switch, sense divider |
| 3.3V | TLV75733 (PS1) | ESP32-S3, D1 |
| 3.3V_GPS | TLV75733 (PS4) | ATGM336H VCC and ON/OFF, D2 |
| 3.3V_QWIIC | TLV75733 (PS2) | J3 / J5 (Qwiic), J4 (header), I2C pull-ups |
| V_LORA | SY6280 (PS5) from V_SYS | E22-400M30S |
| SD_SWPWR | TLV75733 (PS3) from V_SYS | microSD socket (J6) |

**PS ref-to-rail mapping has shifted across recent netlist exports** (which physical regulator instance is "PS1" vs "PS3" isn't stable) — the assignments above match the active netlist as of this pass; re-verify before using them in a build note.

### Four 3.3 V rails

Rev 1 ran everything from one regulator. Splitting costs three extra parts and buys three things (the fourth split, for microSD, is covered separately under [SD_SWPWR](#sd_swpwr)):

**Isolation.** The GPS front end and the radio no longer share a regulator with the MCU's switching load. This is the reason the split exists.

**Fault containment.** The Qwiic rail leaves the board on a cable to an unknown external load. A short or a misbehaving sensor board trips its own regulator's current limit and thermal shutdown instead of browning out the ESP32 mid-beacon.

**Thermal.** At a 1.9 V drop, one regulator carrying everything would dissipate up to 0.34 W in a SOT-23-5. Split, the MCU rail sees 0.11 W typical (0.23 W in WiFi AP config mode) and the GPS rail 0.05 W typical, 0.19 W at the 100 mA acquisition peak. All comfortable. Copper pour under each tab regardless.

**There is no on-tracker main switch.** The MCU rail (PS1) is unconditionally enabled from V_SYS — on whenever USB or a carrier is present. GPS and Qwiic are independently firmware-switched via `EN_PWR1` (IO36) and `EN_PWR2` (IO37) for duty-cycling; they don't come up and down together, and either can be off while the MCU rail is up. The back-power risk this used to guard against — an external Qwiic board driving SDA/SCL through its ESD diodes while the Qwiic rail is off — is still real and is now firmware's problem to avoid, not a hardware guarantee.

**Output capacitance limits.** Verify the minimum and maximum effective COUT against the regulator datasheet before changing bulk on any rail. Effective ceramic capacitance runs roughly 50 % below nameplate at these bias voltages. The Qwiic rail is the one to watch — a carrier plus a daisy-chained sensor board each carrying 10 µF could exceed the regulator's maximum, so **carriers should state their Qwiic-rail bulk capacitance.**

### V_LORA

**A load switch, not a regulator.** The E22 sees V_SYS minus two switch drops.

| Source | V_SYS | At the module pin |
|---|---|---|
| 2S carrier at 5.0 V | 4.99 V | **4.93 V** |
| USB at 5.0 V | 4.99 V | **4.93 V** |

Ebyte specifies ≥5 V for guaranteed 30 dBm. Both the 2S carrier and USB land at ~4.93 V, roughly 70 mV short. **This is a property of the 2S carrier's specific output choice (5.0 V), not a tracker-wide guarantee** — the tracker accepts up to 5.5 V absolute maximum on J1/J2, so a different carrier regulating to, say, 5.2–5.3 V would clear 5 V at the module pin and actually reach guaranteed rated output. "Rated output power is a carrier-present capability" is true only for carriers that choose to regulate above ~5.07 V; it doesn't follow automatically from having a carrier at all, and it doesn't hold for the 2S carrier as currently spec'd at 5.0 V. See each carrier's own doc (e.g. [CARRIER-2S.md](CARRIER-2S.md)) for its actual output voltage.

PS5 (R19, 3.9 kΩ) sets a nominal 1.74 A limit with ±25 % tolerance, so 1.31–2.18 A. The low corner clears the module's transmit transient with margin, which is the failure mode that matters. Its enable is hardwired to 3.3 V: the radio rail follows the main rail with no firmware involvement, because a default-low GPIO would mean the radio never powers up.

What the switch buys, given it never switches: a 1.74 A fault limit (the mux has thermal shutdown but no current limit, so this is the radio's only over-current protection), inrush control into roughly 30 µF of local bulk, and reverse blocking with no body diode so V_LORA cannot back-feed V_SYS on shutdown. It costs 80 mΩ, or 52 mV at a 650 mA transmit burst.

### SD_SWPWR

PS4 is a fourth TLV75733 instance, fed from V_SYS like the MCU, GPS, and Qwiic rails — not a load switch off 3.3V. Enable is IO18 with a 100 kΩ pulldown (R20), so the card is unpowered until firmware raises it. R16, a 10 kΩ ×4 array, pulls up the four SD SPI lines (CS, SCK, PICO, POCI) to SD_SWPWR — it sets no current limit; that function moved off the board with the SY6280.

The switched rail earns its place for the same reason as before: **SD cards lock up, and a power cycle is the only recovery.** Without independent enable, a hung card takes the board down with it. What changed is the mechanism — an LDO with EN control instead of a dedicated load switch — which trades the SY6280's programmable current limit and automatic output discharge for reuse of a part already required elsewhere three times over (see [Manufacturing](README.md#manufacturing)). A shorted or counterfeit card now relies on the LDO's internal foldback limit rather than a set 680 mA ceiling, and there's no guaranteed active discharge on disable — re-initialization on the next enable should be re-verified at bringup rather than assumed.

### No on-tracker main switch

The MCU rail (PS1) has no enable control at all — it's wired straight to V_SYS, so it's live whenever USB or a carrier is supplying power. **The on/off switch lives on the carrier**, gating that carrier's own converter enable (e.g. S1 on the 2S carrier — see [CARRIER-2S.md](CARRIER-2S.md)), not anything on the tracker.

The only tracker-side power switching is GPS and Qwiic, independently, via `EN_PWR1`/`EN_PWR2` on IO36/IO37 — for duty-cycling those two loads, not for turning the board off.

**Plugging in USB always powers the board.** There's no switch to leave off for a bench session; USB presence alone brings up the MCU rail and lets it enumerate.

### System rail sense

R4 / R5, 200 kΩ each, with a 100 nF filter into IO1. Reads half of V_SYS — 2.5 V at a 5.0 V rail. Draws about 13 µA continuously. (R3 is now the CARRIER_ID pull-up, 10 kΩ — not part of this divider.)

This reads the regulated system rail, not a battery. Pack state of charge comes from the carrier over I2C.

---

## Quiescent draw

With no carrier and no USB, the board is genuinely off — there is no cell on it to drain, and no input means V_SYS itself isn't present. The figures below are what a **carrier** sees whenever it's connected — the MCU rail comes up unconditionally with it, there's no tracker-side switch to hold it off:

| Load | Current at 5.0 V |
|---|---|
| TPS2117 quiescent | 1.3 µA typ, 4.4 µA at 105 °C |
| V_SYS sense divider (400 kΩ) | 13 µA |
| MCU LDO (PS1) active — no shutdown state | 25 µA typ (TLV75733 low-IQ active current) |
| GPS + Qwiic LDOs in shutdown | ~1 µA total (two LDOs) |
| **Total** | **~40 µA** |

Recomputed now that PS1 (MCU) can't enter shutdown — it's always drawing its 25 µA active-mode IQ rather than a µA-scale shutdown current, so "the board at rest" is roughly 2.7× the old 15 µA figure.

The PR1 divider (400 kΩ from V_USB) adds another 12.5 µA, but only while USB is connected.

Roughly 1 mAh per day. Long-term storage draw is a carrier concern, not a tracker one.

---

## Carrier board requirements

Any carrier must meet these. They are not preferences; each one is enforced by a part on the tracker or by a failure mode that has no other mitigation.

### Electrical

| Requirement | Value | Why |
|---|---|---|
| Output voltage | 5.0–5.3 V | rated 30 dBm needs ≥5 V *at the module pin*, which is ~70 mV below whatever the carrier outputs (two switch drops). A carrier outputting exactly 5.0 V lands at ~4.93 V at the module — short of guaranteed rated power. Target the higher end of the range if guaranteed rated output matters for your deployment; 5.0 V is an acceptable choice if it doesn't. |
| Absolute maximum | **5.5 V** | TPS2117, SY6280, and TLV75733 all stop there |
| Peak current | ≥1 A | transmit burst plus system plus Qwiic allowance |
| Transient response | 800 mA steps | E22 transmit is pulsed at packet rate |
| Local bulk | at the regulator output | the interface cable is inductance the tracker cannot damp |
| Connector | JST-PH 2.0mm 5-pin (mates J2) *or* 0.1" 5-pin header (mates J1) | GND/CARRIER_ID/V+/reserved/GND, whichever path the carrier uses |

Keep the interface cable short. It carries pulsed current and its inductance is in series with everything.

### Safety

**Safety-critical functions must operate with the tracker's MCU dead, and must not depend on I2C.** The tracker cannot protect cells it cannot measure, and it will not try.

That means the carrier owns: cell protection, over-current limiting, low-voltage cutoff, thermal qualification with an NTC in contact with the cells, and reverse-insertion blocking. In parallel cell arrangements, per-cell reverse blocking is mandatory — a reversed cell in a parallel holder is a direct cell-to-cell short upstream of any output protection, and it destroys low-side protection ICs.

**The pack connector must not be JST-PH.** If the carrier uses the cabled path, J2 is PH, so the pack side must be a different family — JST-XH is the established choice on this project. (A carrier using the stacked path, J1, is a plain 0.1" header — pick a pack connector family that doesn't mate with 0.1" headers either.) Connector family separation is a safety feature, not a convenience.

Prefer a one-time chip fuse over a PPTC on the pack node. A 1206L200 PPTC derates to 1.5 A hold at 60 °C and nuisance-trips at a 3 A charge; usable capacity matters more here than field resetability, and a fast-acting chip fuse clears a hard fault in under a millisecond rather than tens.

### I2C

- **A carrier no longer needs to provide two Qwiic connectors.** The tracker now fits two (J3, J5), so a cabled carrier needing to pass a third device through only needs one Qwiic connector of its own, wired straight through to the tracker's second port.
- **Pull-ups depopulated by default**, and silkscreened to say so. The tracker carries 2.2 kΩ; stacking more drops the bus below what it wants.
- **Pass the 3.3 V rail through — do not source it.** It comes from the tracker's Qwiic regulator. A carrier sourcing it means two regulators fighting.
- **State your Qwiic-rail bulk capacitance**, so a full chain can be checked against the regulator's maximum output capacitance.

### Intended carriers

**2S 18650.** Two cells in series with balancing, a 2S protection AFE, per-cell reverse blocking, cell-contact NTC, and a buck to 5.0 V. 2S rather than 1S because 5.0 V from 7.4 V is a buck (~92 %) rather than a boost from 3.7 V (~88 %), and it draws half the input current for the same output power, so pack wiring and the interface cable both run cooler. The cost is balancing and a 2S AFE, both contained on the carrier.

**12 V vehicle.** Buck to 5.0 V with input protection sized for load dump and automotive transients, a fuse, and reverse protection. Intended for sweep vehicles, safety boats, and jetboat race support, where the tracker runs indefinitely from vehicle power.

Switching regulators are permitted on carriers and prohibited on the tracker. That asymmetry is a large part of why the split exists — a switcher 40 mm away with a filtered cable is a manageable noise problem, and one on the same PCB as a 70 cm receiver and a GPS front end is not.

---

## Known limitations and accepted risks

### The tracker is not a standalone device

Without a carrier, the board needs a USB source capable of sustaining transmit. It is not a working tracker on its own.

### USB cannot reliably sustain transmit

A transmit burst draws 650–800 mA. At SF8/BW62.5 an APRS packet is roughly 350 ms of airtime, about 0.23 As — there is no practical capacitance that rides that out, and with no battery on board there is nothing to supplement from. A 500 mA USB-A port will brown out mid-packet.

Most USB-C chargers advertise 1.5 A or 3 A and are fine. **But the board cannot tell the difference**, because there is no CC sensing (see below). **Treat USB as a programming and bench port.** Operating power comes from J1/J2.

### No CC sensing

R1 and R2 are plain 5.1 kΩ Rd pulldowns. The board cannot read the Rp value a source advertises, so it cannot distinguish a 500 mA port from a 3 A one and cannot refuse to transmit on an inadequate supply. Two dividers into ADC1 would fix this, but it is firmware upstream will never write, so the pins are left free instead.

### Hot-unplug is instant power loss

Losing J1 or J2 kills the board immediately — no graceful shutdown, and the microSD may be mounted. Hold-up capacitance is not a practical fix at these currents.

**Mitigate in firmware:** flush and close after every microSD write rather than holding the card open. This is fork work and replaces what hold-up capacitance would have bought.

### Break-before-make dip on source change

16 µs unpowered during handover, roughly a 1 V dip on V_SYS at 750 mA. Fine for the regulators; a source change mid-packet will corrupt that transmission.

### No reverse-polarity protection on J1/J2

J2's JST-PH centre-pin arrangement makes reversal difficult. J1, a plain 0.1" header, has no keying at all — a stacked carrier's header alignment is the only thing preventing reversal there, and nothing stops a miswired stacking board. Rev 2 has no blocking FET on either path. A reversed supply destroys the mux. Build carrier cables and headers carefully and key them where possible, especially J1.

### No on-board telemetry

No fuel gauge, no temperature sensor. Battery state and cell temperature come from the carrier or not at all. IO1 reads the system rail, which tells you a supply is present — not how much energy is behind it. (The LIS3DH accelerometer is the only on-board I2C device, and it isn't telemetry.)

### No USB ESD protection

D+ and D− run from the connector directly to the ESP32-S3 with no ESD array. This is an accepted cost decision consistent with the SparkFun Thing Plus lineage this board derives from and with most ESP32 development boards.

The risk is real but low-consequence: a damaged USB PHY typically still boots and still beacons, but can no longer be flashed or reach the serial console. Revisit if failures are observed.

### No solar input

Not supported on the tracker and will not be. Solar needs a switching buck-boost charger with MPPT, which puts a switching node and an inductor on a board whose purpose is a sensitive 70 cm receiver and a GPS front end sharing a small PCB.

Solar belongs on a carrier, where switchers are permitted. Regulate to 5.0 V (or higher, up to 5.5 V, for guaranteed rated radio output) and feed J1 or J2.

---

## Bench verification

**This procedure needs test points to exist first — see [TRACKER.md](TRACKER.md#test-points).** The current schematic has none placed, so every TP reference below describes what to measure, not where. Treat this as a checklist to re-anchor once test points are back on the board, not a ready-to-run procedure. There is also no S1 to switch on — the MCU rail comes up as soon as a supply is connected.

1. **Rails at idle.** 5.0 V on J1 or J2, no USB. Confirm V_SYS ≈ 4.99 V, the three switchable/always-on 3.3 V rails read 3.3 V (GPS and Qwiic only if their `EN` pins are driven high), and V_LORA ≈ 4.93 V.
2. **Switchover threshold.** Connect USB and a carrier-power supply together. Ramp the USB supply down while watching the `/V_PR` threshold node and V_SYS. Handover to V_AUX should occur as `/V_PR` crosses ~1.0 V, i.e. USB at roughly 4.0 V. Confirm against the divider rather than assuming the typical corner.
3. **Source status.** Confirm IO35 is high on USB and low on carrier power. This is the only indication of which input is live.
4. **Aux hot-unplug ring.** Scope V_SYS while pulling J1/J2 under load. **This is the measurement that validates deleting the bulk capacitor.** The calculated spike is around 10 mV; if the observed ring approaches a volt, the layout has more V_SYS inductance than assumed and a clamp or bulk is needed after all.
5. **Switchover dip.** Scope V_SYS during a source change under load. Expect roughly 1 V for 16 µs. Substantially worse means insufficient V_SYS ceramic or poor placement relative to U2 (the mux).
6. **Radio rail under transmit.** Scope V_LORA during a transmit burst. Sag below ~4.9 V means the carrier's transient response or the cable is inadequate, not the tracker.
7. **Degenerate case.** No USB at all, ramp the carrier supply down slowly. The board should run to LDO dropout without the mux attempting a handover. Any shutoff at ~4.0 V means MODE is mis-wired.
8. **GPS rail isolation.** Confirm 3.3V_GPS holds during a transmit burst and during WiFi AP mode — with `EN_PWR1` driven high first, since GPS no longer comes up automatically with the rest of the board. This is what the rail split exists for.
9. **GPS/Qwiic independent switching.** New check, not in the old S1-based procedure: confirm `EN_PWR1` and `EN_PWR2` independently gate the GPS and Qwiic rails while the MCU rail stays up regardless of either — this is the behavior that replaced the old all-three-together switching.

---

## Reference

### Test points

**None are currently placed on the schematic.** See [TRACKER.md](TRACKER.md#test-points). The table previously here (TP1–TP12 mapped to GND/V_SYS/rails/mux nodes) described an earlier revision and should be treated as a list of nets worth re-instrumenting, not a current ref-designator table.

### Key values

**Ref designators below are current as of the latest netlist but have moved on every recent export — verify before citing one in a build note or bringup script.**

| Item | Value |
|---|---|
| Mux priority | VIN1 = V_USB, VIN2 = V_AUX |
| Mux threshold divider | 300 kΩ (three 100 kΩ in series) / 100 kΩ, 1 % |
| Switchover threshold | 3.68 / 4.00 / 4.32 V (VREF corners) |
| Radio rail current limit | 3.9 kΩ → 1.74 A nominal, 1.31–2.18 A |
| microSD pull-ups | 10 kΩ ×4 array, on SD_SWPWR (no current limit — the SD rail is an LDO, not a load switch) |
| Sense divider | R4 / R5, 200 kΩ, 2:1, IO1 |
| Qwiic bus pull-ups | 2.2 kΩ, on 3.3V_QWIIC |
| V_USB / V_AUX input caps | C4 / C5, 10 µF 0805 25 V, at the connectors |
| V_SYS ceramic | ~21.8 µF nominal, ~12 µF effective |

### Rev 1 differences

Rev 1 documented a BQ24073 charger, jumper-selectable charge current, a 5000 mAh pack ceiling, a MAX17048 fuel gauge, a TPS3839 low-voltage cutoff, reverse-polarity FETs, and a 2 A pack fuse. **None of that exists on Rev 2.** J1's role changed from a 2-pin battery output to a 5-pin regulated power+ID input (now split across two physical connector options, J1 and J2). Test point numbering was reused on earlier Rev 2 schematics; the current schematic has no test points placed at all.

Do not apply a Rev 1 procedure, cable, or firmware build to a Rev 2 board. See [TRACKER.md](TRACKER.md) for the full comparison.
