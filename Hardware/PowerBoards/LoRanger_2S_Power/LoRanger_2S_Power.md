# LoRanger 2S Power Board

**Carrier ID 1.**

Power board for the LoRanger tracker. It protects, balances and charges an
unprotected 2S lithium-ion or LiPo pack from USB-C (USB PD at 15 V, or plain
5 V) or an auxiliary DC input, and supplies a regulated ~5.17 V rail to the
tracker. It also carries the tracker's USB data lines, so the USB-C receptacle
on this board is the system's only USB port — power and programming both.

The tracker does not run without a power board. Tracker-side requirements are in
[POWER.md](../../LoRanger/POWER.md). Part configuration, component values and layout rules are
in [LoRanger_2S_Power_DESIGN.md](LoRanger_2S_Power_DESIGN.md).

Schematic and PCB: the KiCad project in this folder.

## Origin and license

This board is derived from the
[Pocket Lab Power Supply](https://github.com/BenMakesEverything/Pocket-Lab-Power-Supply)
by BenMakesEverything, licensed under
[CERN-OHL-S-2.0](https://github.com/BenMakesEverything/Pocket-Lab-Power-Supply?tab=CERN-OHL-S-2.0-1-ov-file#).
The charger and input-path topology come from that design.

Changes from the original: the rotary encoder, display, ATtiny3216 controller
and variable-output buck-boost stage are removed; the output is a fixed
TPS62933F converter; the charger is strapped for 2S; the USB PD sink is replaced
by a strap-configured CH224A requesting 15 V; the input FETs are AON7544;
per-cell protection, secondary over-voltage protection, balancing and a fuse are
added for unprotected packs; and the interface is the LoRanger 2 × 6 connector
with USB data passed through to the tracker.

As a derivative of CERN-OHL-S-2.0 hardware, this board's design files are
released under CERN-OHL-S-2.0, not under the CC-BY-SA-4.0 that covers the rest
of the LoRanger repository. The license, upstream attribution and dated
modification notices are in this folder's [LICENSE.md](LICENSE.md).

---

## What it does

- Protects an unprotected 2S pack per cell: over-charge, over-discharge and
  short circuit, with cutoff FETs in the cell path and a fuse behind them.
- Charges the pack to 8.4 V at 1 A, from USB-C or the auxiliary DC input,
  choosing between them automatically.
- Balances the two cells while input power is present.
- Supplies the tracker with ~5.17 V on battery down to a pack voltage of about
  6.1 V, and whenever USB or auxiliary power is present — including with a flat
  pack.
- Passes USB data straight through to the tracker for programming and serial.
- Reports pack, input and charge status to the tracker over I2C.
- Blocks charging in the cold.

Protection, charging and balancing are entirely self-contained. They need no
tracker, no firmware and no configuration; the tracker can be absent or switched
off.

---

## Pack requirements

- **2S lithium-ion or LiPo, 4.20 V per cell, 8.4 V full charge.** The charger is
  strapped for 2S; this board does not support any other cell count. LiHV packs
  work but are only charged to 4.20 V per cell.
- **No built-in protection needed.** The board protects the cells itself. A pack
  that does carry a PCM is fine; its protection is redundant.
- **3-pin JST-XH lead to J5.** Power and per-cell sensing both run through it.
  RC packs connect through an adapter harness (below), not their balance lead
  alone.

| Connector | Type | Pin 1 | Pin 2 | Pin 3 |
|---|---|---|---|---|
| Pack (J5) | JST-XH 2.50 mm 3-pin, right-angle | PACK+ | mid-tap (cell junction) | PACK− |

**RC packs — use an adapter harness.** An RC pack's balance lead is sense
wiring, typically 24–26 AWG, not meant to carry the pack's charge and discharge
current. Build a short harness that takes **PACK+ and PACK− from the pack's main
plug** (XT30, Deans and similar) and **only the mid-tap from the balance plug**,
and terminates all three in a 3-pin XH plug for J5. Use the heaviest wire the XH
crimp accepts (22 AWG) for PACK+ and PACK−.

> **Warning:** Plugging an RC pack's balance lead straight into J5 works, but
> runs the full pack current through the thinnest wires on the pack. Do it only
> for bench testing.

In the harness, leave the balance plug's outer wires unconnected; never tie them
to the main-lead conductors. If the balance plug comes loose from the harness,
the mid-tap floats and the protector holds the pack off — a safe failure.

**18650 packs.** Two matched cells in series, wired directly to a 3-pin XH
lead in the same pin order, with 22 AWG on PACK+ and PACK−. Replace cells in
pairs.

**Thermistor.** TH1 is a 10 kΩ NTC on a lead. Tape it to the pack, against a
cell. Charging is blocked if it is unplugged.

All pack current flows through J5, so the board keeps pack current to about
1 A in either direction (see [Charging](#charging)).

---

## Power inputs

| Input | Connector | Range | Notes |
|---|---|---|---|
| USB-C | USB-C receptacle | 5 V or 15 V | Requests 15 V from a USB PD charger. A charger without a 15 V option, a QC-only fast charger or any plain 5 V source supplies 5 V and charges more slowly. |
| Auxiliary DC or solar | JST-XH 2-pin (J2) | 5–20 V, **20 V maximum including panel open-circuit voltage** | A regulated DC supply or a small solar panel. Not protected against automotive load dump or reversed polarity. |

**Solar.** The charger has maximum power point tracking (MPPT) for a panel on
the auxiliary input. MPPT is off at power-up and turned on by the tracker over
I2C; without it the panel still charges, less efficiently. Choose a panel whose
open-circuit voltage stays under 20 V at the coldest expected temperature: a
rated Voc of about 17.5 V or less. Typical "12 V" panels (Voc 21–22 V) are
too high.

With both inputs present, the board picks one; nothing needs to be set. A USB PD
charger offering 15 V charges fastest. A weak 5 V source is accepted and simply
charges slowly.

---

## Charging

- Charge voltage 8.4 V, charge current 1 A, with no tracker involvement.
- **Keep charge current at 1 A.** The tracker can change it over I2C, but all
  pack current runs through the XH connector and its 22 AWG-class wiring. If the
  tracker stops servicing the charger, the board returns to 1 A on its own.
- **Balancing** runs whenever USB or auxiliary power is present. The board bleeds
  the higher cell at about 10 mA once the cells differ by about 30 mV, and stops
  when they match. It never runs on battery alone, so it does not drain a stored
  pack.
- **Cold inhibit.** Charging stops below roughly 0 °C and above roughly 60 °C,
  measured by TH1 on the pack.
- The **STAT LED** shows charge state: on while charging, off when complete or
  not charging, blinking on a fault.

---

## Protection

All protection is hardware with fixed thresholds. It works with the tracker
absent, its firmware dead, and no I2C traffic.

| Condition | Threshold | Action |
|---|---|---|
| Cell over-charge, secondary | 4.30 V per cell, ~2 s | Charging suspended until the cell falls back ~0.3 V |
| Cell over-charge, primary | 4.35 V per cell | Pack disconnected from charging |
| Cell over-discharge | 2.30 V per cell | Pack disconnected from the load; reconnects when charging starts |
| Short circuit or over-current | — | The cell protector or the 2 A fuse, whichever acts first at that fault current; if the fuse opens, the board needs repair |

In normal use, nothing in the table fires: the charger stops at 4.20 V per cell,
and the output converter shuts down at a pack voltage of about 6.1 V, long before
any cell reaches 2.30 V. The thresholds catch a drifted or failing cell.

A blown fuse means a short or failed part on the board. Replace the board, or
find the fault before replacing the fuse.

---

## Output and power control

The output is on whenever the board has power, with no switch:

| Condition | Output |
|---|---|
| Pack above ~6.1 V (turns back on above ~6.4 V) | on |
| USB or auxiliary power present, any pack state | on |
| Ship mode | off |

**Turning off** is a tracker command: the tracker puts the charger into ship
mode over I2C, which disconnects the pack from the system and drops the output.
Pack drain in ship mode is a few microamps — the charger plus the two cell
protectors — suitable for storage.

**Turning on** from ship mode: press the power button (pulls /QON to GND), or
plug in USB or auxiliary power.

The power button belongs on the tracker or enclosure, wired from /QON to GND.
This board's charger provides the line's only pull-up; nothing on the tracker
side may pull it up.

---

## Telemetry

| Device | Address | Reports |
|---|---|---|
| BQ25798 charger | 0x6B | input voltage and current, pack voltage and current, system voltage, temperature, charge state |

The charger is the board's only I2C device. It sits on the tracker's main I2C
bus and is powered internally from the pack or the input, so it is readable
whenever the tracker is running. This board fits no I2C pull-ups.

The charger's ADC is off at power-up; firmware enables it before reading
voltages and currents.

The USB PD controller has no I2C connection. The negotiated USB voltage shows up
as the charger's input voltage reading.

Nothing on the board reports individual cell voltages, and the protectors report
nothing over I2C. A protection trip shows up as a pack that has disappeared or
stopped charging.

---

## Interface

J4, a 2 × 6, 0.1" pin header.

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | +5 V out | 2 | +5 V out |
| 3 | GND | 4 | GND |
| 5 | USB D+ | 6 | USB D− |
| 7 | GND | 8 | GND |
| 9 | SDA | 10 | SCL |
| 11 | CARRIER_ID | 12 | /QON |

CARRIER_ID is a 1.0 kΩ resistor to GND, which the tracker decodes as ID 1.

---

## Known limitations

**No reverse-polarity protection on the pack connector.** The XH key fixes the
orientation, so the pin order of the pack's lead is what matters. A lead wired
in reverse puts the pack backwards across the board; the protectors cannot stop
it and the fuse opens only after damage. Check a new pack or home-made lead with
a meter before plugging it in.

**Use only the 3-pin balance lead for the pack.** The auxiliary input is a 2-pin
connector; a pack on it bypasses all cell protection. Labeling is the only
control.

**The pack must be next to TH1.** Cold-charge inhibit reads TH1, so a
thermistor left dangling reads air temperature, not the cells.

**Balancing is slow.** About 10 mA, and only while plugged in. It corrects slow
drift between cells, not a badly mismatched or failing pack. A cell that drifts
faster than balancing can correct trips the secondary over-charge limit, which
suspends charging early rather than over-charging it.

**No per-cell telemetry.** The tracker sees pack voltage and current, not the
mid-tap.

**USB PD is 15 V or nothing.** The board requests 15 V only. A PD charger
without a 15 V option is expected to stay at 5 V rather than step down to 12 V
or 9 V, and QC and other legacy fast-charge protocols are not supported. Both
cases still charge, slowly.

The board is 2S only. A pack of any other cell count does not fit the 3-pin
balance connector; one wired to fit anyway is charged toward 8.4 V.

Power-off depends on tracker firmware issuing the ship-mode command. With a pack
connected and the board not in ship mode, the output is on.

USB D+ and D− have no ESD protection between the receptacle and the tracker. A
damaged USB PHY usually still boots and beacons but can no longer be flashed.

V_EXT protection is a TVS2200 and the charger's input over-voltage protection.
The TVS2200 absorbs short spikes (hot-plug ringing, ESD) but not an automotive
load dump: when a vehicle battery disconnects with the alternator charging, the
bus can rise to tens of volts for hundreds of milliseconds, far more energy than
the TVS2200 can dissipate. A vehicle's normal running voltage (about 14.4 V) is
fine; vehicle installations need a protected or pre-regulated feed. There is no
reverse-polarity protection on V_EXT: a reversed supply forward-biases the
TVS2200, which survives a small panel's limited current but not a battery or
stiff supply.

Solar MPPT depends on tracker firmware enabling it. With the tracker off or not
servicing the charger, a panel charges at a fixed input-voltage limit instead
of tracking its maximum power point.
