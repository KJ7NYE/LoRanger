# LoRanger Power Architecture

This document describes the power path, charging, and protection circuitry on the LoRanger board, and the deliberate limitations of that design.

Read this before installing a pack.

**Status:** schematic complete and verified against netlist. PCB layout is not complete. This revision targets a single protected LiPo pack on J1 — see [Battery](#battery).

---

## Overview

```
USB-C (VBUS) ── V_USB ── BQ24073 ── V_LOAD ─┬─ TLV75733 ── 3.3V ─┬─ ESP32-S3
                            │               │                    ├─ GPS
                            │               │                    ├─ I2C / Qwiic
                            │               │                    └─ SY6280 ── microSD
                            │               │
                            │               └─ SY6280 ── V_LORA ── E22-400M30S
                          V_PROT
                            │
                       LVP FET (Q4)
                            │
                         VBATT ── fuel gauge, supervisor
                            │
                     Reverse FET (Q2)
                            │
                      VBATT_FUSED
                            │
                          F1 (2 A)
                            │
                      V_BAT_RAW ── J1 (pack)
```

Three elements sit between the pack and the charger: a fuse, and two FETs in series with opposite orientations. All three are required — see [Battery Protection](#battery-protection).

Note that `VBATT_FUSED` is the node between the fuse and Q2's drain. It is the fused pack terminal, upstream of `VBATT`, not a fused version of it.

There is a single input. Earlier revisions carried a TPS2116 dual-input mux and an auxiliary 5 V jack; both were removed. External power sources will be handled by optional carrier boards rather than by additional inputs on the tracker.

---

## Input

### USB-C (USB1)

The only input. 5 V nominal, used for both charging and programming.

CC1 and CC2 are terminated with 5.1 kΩ to ground (R1, R2), so the board presents as a standard sink. There is no PD negotiation and no CC sensing — the board draws up to its configured input current limit regardless of what the source advertises.

The USB shell is tied to ground through C3 (1000 pF) with JP1 available to bond it directly.

| Parameter | Value | Source |
|---|---|---|
| Operating range | 4.35–6.4 V | BQ24073 recommended operating conditions |
| Overvoltage protection | 6.4 V min / 6.6 V typ / 6.8 V max | charging suspends above this |
| Survives without damage | 28 V | absolute maximum on IN |
| Input capacitance | C26, 4.7 µF | datasheet requires under 10 µF |

Note the distinction between the 6.4 V operating maximum and the 6.6 V typical OVP threshold. Between those two figures behavior is undefined by specification; above OVP the charger shuts off cleanly and reconnects OUT to the battery.

C26 is deliberately 4.7 µF rather than 10 µF. The BQ24073 does not current-limit the charge into its own input capacitance, and the USB-IF inrush ceiling of 50 µC requires under 10 µF at the device.

### Weak sources

The charger is configured for resistor-programmed input current (EN2 high, EN1 low). In that mode the BQ24073 does **not** implement VIN-DPM — input voltage foldback is active only in the USB100 and USB500 modes. The board will demand its full programmed input current until a weak source collapses to the 3.3 V UVLO, at which point the charger drops out and retries.

In practice this means a marginal power bank, a long thin cable, or an underrated vehicle adapter may hiccup rather than charge steadily. Use a source rated for at least 2 A.

---

## Charging

A BQ24073 (IC2) handles charging and power path management. It is a linear charger with dynamic power path, so the system runs from the input while the battery charges independently.

Note the part is the **BQ24073**, not the BQ24075. Pin 15 is TD (termination disable), not SYSOFF, and the OUT regulation voltage is 4.4 V rather than 5.5 V. There is no internal means of disconnecting the battery from the system output; that function is Q4's.

| Parameter | Configuration | Value |
|---|---|---|
| System output (V_LOAD) | fixed | 4.4 V typ (4.3–4.5 V) with input present |
| Input current limit | R22 + R27 = 1.1 kΩ on ILIM | 1.46 A typ (1.36–1.56 A) |
| Charge current | jumper selectable | see below |
| Pre-charge timer | R18 + R19 = 61 kΩ on TMR | 48.8 min |
| Fast charge safety timer | R18 + R19 = 61 kΩ on TMR | 8.13 hr |
| Battery regulation | fixed | 4.2 V (4.16–4.23 V) |
| Fast-charge entry (VLOWV) | fixed | 3.0 V (2.9–3.1 V) |
| Termination | TD grounded | enabled, at 10% of programmed charge current |

### Charge current jumpers

**JP9 (890 mA) is the default.** It is a normally-closed trace; JP8 and JP10 are open pads.

| Jumper | Resistor | Charge current | Default |
|---|---|---|---|
| JP8 | R23, 680 Ω | 1.31 A | open |
| JP9 | R24, 1 kΩ | 890 mA | **closed** |
| JP10 | R25, 2 kΩ | 445 mA | open |

**Cut JP9 before bridging JP8 or JP10.**

All three jumpers land on the same ISET node, so closing a second one places the resistors in parallel. JP9 plus JP8 gives 405 Ω, below the 590 Ω datasheet minimum, programming roughly 2.2 A against a 1.5 A device maximum. Leaving all three open floats ISET, which disables charging silently.

Charge current tolerance is wider than the resistor tolerance suggests: the KISET factor spans 797 to 975 AΩ, so the 890 mA setting is really 797–975 mA.

### Maximum pack size

**The pack ceiling is set by the charger's safety timer, not by the connector or the cell chemistry.**

The BQ24073's fast-charge safety timer is fixed in hardware by R18 + R19 on the TMR pin. If a charge cycle does not terminate within that window, the charger stops regardless of how much capacity is left to deliver. A pack too large for the configured charge current will therefore never reach full, and will appear to charge normally right up until it stops short.

Nominal calculation at the default setting:

```
tMAXCHG = 10 × KTMR × RTMR
        = 10 × 48 s/kΩ × 61 kΩ
        = 29,280 s = 8.13 hr

Pack ceiling = tMAXCHG × ICHG / 1.4
             = 8.13 hr × 0.890 A / 1.4
             = 5.17 Ah
```

| Jumper | Charge current | Pack ceiling |
|---|---|---|
| JP8 | 1.31 A | 7600 mAh — but see thermal note |
| JP9 (default) | 890 mA | **5000 mAh** |
| JP10 | 445 mA | 2500 mAh |

Assumptions behind these figures:

- **Start voltage 3.0 V.** VLOWV nominal, the pre-charge to fast-charge transition. A pack arriving below this runs on the separate pre-charge timer first — see below.
- **End voltage 4.2 V.** VBAT(REG) nominal. Charge terminates when current falls to ITERM, 10% of the programmed charge current, so 89 mA at the default.
- **1.4 factor for the constant-voltage taper.** Constant current delivers roughly 85% of capacity; the remaining 15% arrives slowly as the pack approaches 4.2 V.
- **Ambient at or below 25 °C with the tracker idle**, so the charger is not in thermal regulation. See [Charger thermals](#charger-thermals).
- **System load plus charge current stays under the 1.46 A input limit**, so DPPM is not reducing charge current. A tracker beaconing at low duty satisfies this; one transmitting heavily does not.
- **Nominal device parameters throughout.** KTMR spans 36–60 s/kΩ and KISET spans 797–975 AΩ, so the worst-corner ceiling at the default setting is nearer 3400 mAh. Derate if you need guaranteed completion rather than typical behavior.

**The 1.31 A setting does not reliably raise the ceiling.** At that current the charger enters thermal regulation for much of the cycle, reducing actual charge current below the programmed value and extending charge time against a timer that does not extend with it. Treat JP8 as a fast-charge option for small packs, not as headroom for large ones.

**Deeply discharged packs.** The pre-charge timer is separate: tPRECHG = KTMR × RTMR = 48.8 min, at IPRECHG of 88 mA (KPRECHG 88 AΩ / RISET). That delivers about 72 mAh total. A pack arriving well below 3.0 V has only that budget to climb above VLOWV before the pre-charge timer expires. For a large pack recovering from deep discharge this can time out before fast charge ever begins. Recover such packs on a bench charger.

### Charger thermals

The BQ24073 is linear, so all the voltage difference between input and battery becomes heat in a 3 × 3 mm QFN with RθJA of 44.5 °C/W.

At the 890 mA default with a system idle load, dissipation is approximately 1.33 W with the pack at 3.6 V and 1.87 W at 3.0 V, giving junction temperatures of roughly 84 °C and 108 °C at 25 °C ambient. The part regulates at TJ 125 °C, so in a warm enclosure with a deeply discharged pack it will reduce charge current rather than deliver the full 890 mA. That foldback is graceful and expected, but it lengthens charge time against a fixed safety timer.

The 1.31 A setting on JP8 reaches 2.7 W and TJ near 146 °C at 25 °C ambient, meaning it spends most of a charge in thermal regulation.

### Temperature qualification

An NTC thermistor (R28, 10 kΩ B3450, ±1% on B) on the TS pin inhibits charging outside a window set by the charger's 75 µA bias current.

| Threshold | TS voltage | Thermistor | Temperature |
|---|---|---|---|
| Hot inhibit | 300 mV typ (270–330) | 4.0 kΩ | +50.6 °C typ (46.6–55.1) |
| Cold inhibit | 2100 mV typ (2000–2200) | 28.0 kΩ | +0.6 °C typ (−1.25 to +2.6) |

**This is a coarse ambient check, not cell temperature qualification.**

R28 is a 0603 on the PCB. With a pouch on a JST-PH lead the thermistor cannot contact the cell at all, and even in the best case it reads board temperature near the battery rather than the pack itself. Layout places it away from U3 and PS1 to avoid reading their dissipation, but enclosure design ultimately governs how representative it is.

The cold corner is the one that matters. At the worst tolerance corner the charger will qualify a pack reading as low as −1.25 °C, before any sensing error is considered. Charging lithium below 0 °C plates metallic lithium on the anode — permanent capacity loss, and in the worst case a latent internal short.

**Do not rely on this to protect a cold pack.** For winter deployment, either bring the pack to room temperature before charging or use a carrier board with the thermistor in the pack.

---

## Battery

This revision is scoped to a **single protected LiPo pack on J1**, 5000 mAh maximum at the default charge setting. Bare 18650 cells in holders are not supported on this board; that configuration is the job of a separate carrier board.

**Use a pack with an integrated PCM.** The on-board fuse bounds a hard short, but the pack's own protection circuit provides over-current limiting, a second over-discharge layer, and over-charge backup that the board does not.

J1 is JST-PH 2.0 mm, 2-pin. Observe polarity — see [Reverse polarity](#reverse-polarity-q1-q2-r17-r26).

---

## Battery Protection

### Fuse (F1)

A Littelfuse 0466002.NRHF, 2 A very-fast-acting, 1206, sits between J1 and the FET pair.

| Parameter | Value |
|---|---|
| Rating | 2 A |
| Cold resistance | 31 mΩ nominal |
| Melting I²t | 0.2326 A²sec |
| Voltage rating | 63 V |
| Interrupting rating | 50 A |
| Derating | 25% continuous, plus temperature curve |

It is placed upstream of both FETs so that a shorted Q2 or Q4 is inside the protected zone. Nothing else on the board bounds a fault on V_LOAD, PS1, or the system bulk capacitance.

The very-fast-acting element is deliberate. At a 25 A fault the 0.2326 A²sec melting figure clears in roughly 0.4 ms, keeping fault energy low enough that Q2 has a realistic chance of surviving. Slower elements with I²t in the tens of A²sec take tens of milliseconds, by which time the FETs have failed and a lithium pack has been hard-shorted for a meaningful interval.

Board capacitance is roughly 90 µF across V_LOAD, 3.3 V and V_LORA. Pack insertion inrush contributes under 2% of the melting I²t, so it will not nuisance-open.

Derating: 25% for continuous operation gives about 1.5 A at 25 °C, and roughly 1.3 A at 60 °C. Continuous draw is under 300 mA in normal beaconing, so margin is large. A high-duty configuration such as a digipeater role would need this rechecked.

**F1 is not field-replaceable.** It is a surface-mount one-time fuse. If it opens, the board returns to a bench. With a 2 A element against a 300 mA load, the only things that open it are a genuine short or a failed FET, both of which warrant inspection anyway.

Diagnostic: with the fuse open, the board still runs normally from USB (V_LOAD comes from the charger, and VBATT is fed through Q4's body diode) but is completely dead on battery. A board that works on USB and not on a known-good pack has a blown fuse. Confirm by measuring TP9 (V_BAT_RAW) against TP10 (VBATT_FUSED).

### Reverse polarity (Q1, Q2, R17, R26)

A pouch on a 2-pin connector can be reversed by whoever crimped the pigtail. A reversed pack would otherwise drive the supervisor and fuel gauge to roughly −3.7 V against a −0.3 V absolute maximum, and push current into the pack through the LVP FET's body diode.

Q2 (AO3401A P-channel) sits in series between the fuse and the rest of the board, with its drain on the pack side so its body diode is reverse-biased by a backwards pack. Q1 (BSS138) senses the polarity of VBATT_FUSED directly and pulls Q2's gate low only when polarity is correct. R26 (100 kΩ) holds the gate at Q2's source when Q1 is off.

Detection deliberately watches the pack terminal rather than ground or the battery rail. With USB connected and a reversed pack, the battery rail is held near 4.2 V by the charger — a ground-referenced gate would turn the protection FET on and reverse-charge the pack. Referencing to the pack terminal avoids that. In this condition Q2 sees roughly 7.9 V drain-to-source, well inside its 30 V rating.

Consequences worth knowing:

- With the pack reversed, the board is completely dead on battery. No LEDs, no enumeration. This is correct behavior, not a fault.
- **Reverse insertion does not blow F1.** Q2 blocks, so essentially no current flows. Protection is non-destructive and recovers by correcting polarity.
- A pack below roughly 1.5 V will not connect, because Q1 cannot turn on to enable Q2. A pack that deep should not be revived.
- Q2 adds series resistance to the battery path. See [Voltage sag](#voltage-sag-and-usable-capacity).

### Low voltage cutoff (U4, Q3, Q4, R29)

A TPS3839L30 supervisor (U4) monitors VBATT and disconnects the load via Q4 (AO3401A). Q3 (BSS138) inverts the supervisor's push-pull output to drive the P-channel gate.

| Parameter | Value |
|---|---|
| Cutoff threshold | 2.63 V typ (2.564–2.669 V) |
| Hysteresis | 26 mV |
| Falling-edge delay | 20 µs |
| Supervisor quiescent | ~250 nA |

Q2 and Q4 form an anti-series pair. Q2's body diode passes discharge; Q4's passes charge. With Q4 off, discharge is blocked but a tripped pack can still be recharged through the body diode.

This is hardware protection and operates independently of firmware. It is the last line of defense, not the operating cutoff.

**The LVP threshold is a backstop, not a low-battery shutdown.** The 3.3 V rail collapses long before 2.63 V — see below. In normal operation the board browns out first and the supervisor never trips.

**Known behavior: the cutoff chatters rather than latching.** With 26 mV of hysteresis and only ~60 µA of load remaining after Q4 opens, the pack recovers above the release threshold within seconds. Q4 recloses, the ESP32 boots, and the first transmit sags the pack enough to trip again. The result at end of discharge is a boot / transmit / trip loop rather than a clean shutdown, with repeated brownout writes to the microSD card.

**Mitigate this in firmware.** Configure a state-of-charge or voltage cutoff from the MAX17048 at 3.2–3.3 V, well above the hardware threshold, so the board shuts down deliberately before the supervisor is ever involved. Upstream tracker firmware has battery protection disabled by default, evaluates it only at beacon time, and its shutdown is a deep sleep that leaves peripheral rails powered — none of which is sufficient here.

---

## Rails

| Rail | Source | Notes |
|---|---|---|
| V_LOAD | BQ24073 OUT | 4.4 V with input present, pack voltage minus drops otherwise |
| 3.3V | TLV75733 (PS1) | MCU, GPS, I2C, Qwiic, SD switch input |
| V_LORA | SY6280 (PS3) from V_LOAD | load switch, R14 3.9 kΩ → 1.74 A nominal limit |
| SD_SWPWR | SY6280 (PS2) from 3.3 V | load switch, R10 10 kΩ → 680 mA nominal limit, firmware-controlled via IO18 |

**V_LORA is a load switch, not a regulator.** The E22-400M30S sees V_LOAD directly — roughly 3.0 V to 4.5 V depending on input and pack state. This is deliberate and correct: the module accepts 2.5–5.5 V and its logic pins are 3.3 V referenced regardless of supply, so there is no level-shift exposure, and feeding the PA from V_LOAD rather than a 3.3 V rail preserves output power. Ebyte specifies 5 V for guaranteed 30 dBm, so expect output several dB below rated on battery.

SY6280 current limits carry ±25% tolerance. PS3 at 3.9 kΩ is nominally 1.74 A with a 1.31–2.18 A spread; the low corner clears the module's transmit transient with margin, which is the failure mode that matters. PS3's enable is hardwired to the 3.3 V rail, so the radio rail follows the main rail with no firmware involvement.

### Main power switch

A slide switch (S1) enables the 3.3 V LDO through V_SW, with R3 (100 kΩ) as a pulldown so the default state is off. The switch carries only the enable signal, not load current.

**S1 must be ON to program the board over USB.** With S1 off, plugging in USB charges the pack but leaves the ESP32 unpowered, so the board will not enumerate. This is deliberate — it allows bulk charging with the tracker fully off, so the entire input current budget goes to the pack.

Note that S1 does not disconnect the pack. The fuel gauge, supervisor and gate bias networks all remain powered — see [Quiescent draw](#quiescent-draw).

---

## Voltage sag and usable capacity

Series resistance between the pack and V_LOAD, at a 1.5 A transmit-plus-MCU peak:

| Element | Resistance | Drop at 1.5 A |
|---|---|---|
| Pack PCM (typical protected pouch) | ~40 mΩ | 60 mV |
| F1 fuse | 31 mΩ | 47 mV |
| Q2 reverse FET | ~55 mΩ | 83 mV |
| Q4 LVP FET | ~55 mΩ | 83 mV |
| BQ24073 BAT-to-OUT | 50 mV/A typ | 75 mV |
| **Board total** | **181 mΩ + charger** | **~348 mV** |

Add the pack's own internal resistance — roughly 80 mΩ for a typical pouch, another 120 mV — and open-circuit to V_LOAD is approximately **480 mV at a 1.5 A peak**.

Practical consequences:

| Condition | V_LOAD | Approximate pack OCV |
|---|---|---|
| 3.3 V rail leaves regulation | 3.45 V | 3.93 V |
| ESP32 brownout | ~3.15 V | 3.63 V |
| Hardware LVP trips | — | 2.63 V |

**Size runtime from roughly 3.6–3.9 V, not from the 2.63 V cutoff.** The gap between the brownout floor and the hardware threshold is a full volt, and none of that volt is usable.

The PCM and pack internal resistance figures are estimates and vary widely between packs. Measure on a built board with the pack you intend to deploy.

Measure state of charge between transmit bursts. A reading taken during transmit reports low by the full sag figure above.

---

## Monitoring

| Function | Device | Interface |
|---|---|---|
| Fuel gauge | MAX17048 (U5) | I2C 0x36, powered from VBATT |
| Board temperature | TMP112 (U2) | I2C 0x49 (ADD0 tied to V+ via JP2) |
| Pack voltage | R30/R31 divider to IO1 | 2:1, ADC fallback |

The fuel gauge sits on VBATT, downstream of the reverse FET but upstream of the LVP FET, so it keeps reading after a low-voltage cutoff and is unaffected by Q4's drop. ALRT is unconnected — firmware polls rather than using an interrupt.

The ADC divider reads V_PROT, downstream of Q4, so it reads zero the moment the LVP trips. It is a coarse fallback for use with upstream firmware that lacks fuel gauge support; ESP32-S3 ADC1 accuracy does not warrant using it when the MAX17048 is responding. At 200 kΩ per leg it draws about 9 µA continuously.

### I2C

SDA and SCL are pulled up with 2.2 kΩ (R4, R5) to 3.3 V on this board. Qwiic peripherals frequently carry their own pull-ups; stacking several will drop the effective pull-up below the bus minimum. **Cut the pull-ups on external Qwiic boards** rather than adding more.

### Indicators

| LED | Color | Meaning | Series resistor | Disable jumper |
|---|---|---|---|---|
| D1 | Yellow | 3.3 V rail present (S1 on) | R12 | JP3 |
| D3 | Yellow | Input power good (PGOOD) | R20 | JP6 |
| D2 | Green | GPS 1PPS | R15 | JP5 |
| D4 | Green | Charging in progress (CHG) | R21 | JP7 |

Only two LED colors are available in the JLCPCB Basic library, so D1/D3 and D2/D4 share colors. They are physically separated into two groups and silkscreened.

Reading the yellows: one lit means either running on battery with S1 on (D1) or USB connected with S1 off (D3). Both lit means USB in and switched on.

Reading the greens: steady means charging; a 1 Hz blink is the GPS 1PPS indicating a fix.

D3 and D4 are driven from V_LOAD rather than the switched rail, so charge status remains visible with the tracker switched off. On battery alone PGOOD is high-impedance and D3 is dark.

All four LEDs have normally-closed disable jumpers for dark deployment. Cut the corresponding jumper to disable an indicator permanently.

---

## Quiescent draw

With a pack installed and S1 off. **S1 gates only the 3.3 V LDO enable; it removes nothing on the battery side.**

| Load | Current at 3.7 V |
|---|---|
| Reverse FET gate bias (R26 through Q1) | ~37 µA |
| LVP FET gate bias (R29 through Q3) | ~37 µA |
| ADC divider (R30/R31, 400 kΩ total) | ~9.3 µA |
| Polarity pulldown (R17, 1 MΩ) | ~3.7 µA |
| MAX17048 fuel gauge | 23 µA active, 3 µA hibernate |
| TPS3839 supervisor | ~0.25 µA |
| BQ24073 IBAT(PDWN) | 4.3 µA typ, 6.5 µA max |
| **Total** | **~115 µA** |

Roughly 2.8 mAh per day, so a 2000 mAh pack self-drains in about two years from full. For long-term storage, disconnect the pack rather than relying on the switch or the cutoff.

After the LVP trips, R29 and the ADC divider drop out (Q3 off, V_PROT collapsed), leaving 30–50 µA that continues draining the pack below 2.6 V indefinitely. Do not leave a tripped pack connected.

---

## Known limitations and accepted risks

### No solar input

Solar is not supported and will not be added to this board. Supporting it properly requires a switching buck-boost charger with maximum power point tracking, which puts a switching node and inductor on a board whose purpose is a sensitive 70 cm receiver and a GPS front end sharing a small PCB. The linear charge path produces no switching noise at all, which is worth more here than the convenience.

If you want solar, regulate it externally to clean 5 V and feed USB, or wait for a carrier board.

### No USB ESD protection

D+ and D− run from the connector directly to the ESP32-S3 with no ESD array. This is an accepted cost decision consistent with the SparkFun Thing Plus lineage this board derives from and with most ESP32 development boards.

The risk is real but low-consequence and low-probability: a damaged USB PHY typically still boots and still beacons, but can no longer be flashed or reach the serial console. Field deployment in vehicles and packs in dry winter air is a somewhat higher exposure than the bench devices those reference designs assume. Revisit if failures are observed.

The charger itself is not exposed — the BQ24073 tolerates 28 V on IN and clamps operation above OVP.

### Battery required for transmit

The input current limit is approximately 1.46 A, shared between system load and charge current. A 30 dBm transmit burst draws 1.1–1.2 A on its own at pack voltage. USB input alone cannot reliably supply the peak, and the design relies on the pack to supplement during bursts via the charger's battery supplement mode.

**Keep a pack connected whenever the radio is operating.**

### Single input, no ORing

There is one input. If a future carrier board feeds V_USB, there is no ORing element on this board — two sources cannot be connected simultaneously without back-feeding. Carrier boards are responsible for their own blocking.

---

## Bench Verification

Recommended checks on a newly assembled board, using a current-limited supply set to 3.7 V in place of the pack.

1. **Series resistance.** Board running with S1 on, correct polarity, no USB. Under a transmit burst, measure TP9 (V_BAT_RAW) to TP10 (VBATT_FUSED) for the fuse drop, and TP10 to TP4 (VBATT) for Q2. Expect roughly 31 mΩ and 55 mΩ respectively, times the burst current. A high fuse reading suggests a degraded element.
2. **Reversed polarity, no USB.** Supply should read leakage only. Anything above that means Q2 is installed backwards. **F1 should not open** — if it does, the reverse stage is not blocking.
3. **Reversed polarity, USB connected.** Supply should still read leakage only. This is the case the polarity detection exists for and the only way to confirm it works.
4. **Low voltage cutoff.** Drop the supply below 2.564 V and confirm the load disconnects. Raise it above 2.70 V and confirm recovery. Expect chatter near the threshold under load — this is documented behavior, not a fault.
5. **Charge recovery.** With the supply below the cutoff threshold, connect USB and confirm charging proceeds through Q4's body diode.
6. **Charge current.** Confirm the correct jumper is closed for the pack in use. ISET voltage at IC2 pin 16 reflects actual charge current and can be probed directly.
7. **Quiescent.** With S1 off and no USB, confirm total draw is near 115 µA. A significantly higher figure suggests a leakage path.

### Test points

| Ref | Net |
|---|---|
| TP1, TP2, TP3 | GND |
| TP4 | VBATT |
| TP5 | V_PROT |
| TP6 | V_LOAD |
| TP7 | 3.3V |
| TP8 | V_LORA |
| TP9 | V_BAT_RAW |
| TP10 | VBATT_FUSED |
| TP11 | V_SW |
| TP12 | Q4 gate |
| TP13 | V_TRIG (supervisor output) |
