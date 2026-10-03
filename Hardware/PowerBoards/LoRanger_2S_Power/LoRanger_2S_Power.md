# LoRanger 2S Power Board

**Carrier ID 1.**

Power board for the LoRanger tracker. It charges an external protected 2S
lithium-ion pack from USB-C (5–15 V, USB PD) or an auxiliary DC input, and
supplies a regulated ~5.17 V rail to the tracker. It also carries the tracker's
USB data lines, so the USB-C receptacle on this board is the system's only USB
port — power and programming both.

The tracker does not run without a power board. Tracker-side requirements are in
[POWER.md](POWER.md). Part configuration, component values and layout rules are
in [LoRanger_2S_Power_DESIGN.md](LoRanger_2S_Power_DESIGN.md).

Schematic: `Hardware/PowerBoards/LoRanger_2S_Power/`.

## Origin and license

This board is derived from the
[Pocket Lab Power Supply](https://github.com/BenMakesEverything/Pocket-Lab-Power-Supply)
by BenMakesEverything, licensed under
[CERN-OHL-S-2.0](https://github.com/BenMakesEverything/Pocket-Lab-Power-Supply?tab=CERN-OHL-S-2.0-1-ov-file#).
The charger, USB PD sink and input-path topology come from that design.

Changes from the original: the rotary encoder, display, ATtiny3216 controller
and variable-output buck-boost stage are removed; the output is a fixed
TPS62933F converter; the charger is strapped for 2S; the PD sink window is
5–15 V at 3 A; the input FETs are AON7544; and the interface is the LoRanger
2 × 6 connector with USB data passed through to the tracker.

As a derivative of CERN-OHL-S-2.0 hardware, this board's design files are
released under CERN-OHL-S-2.0, not under the CC-BY-SA-4.0 that covers the rest
of the LoRanger repository.

---

## What it does

- Charges a protected 2S lithium-ion pack to 8.4 V at 1 A by default.
- Charges from USB-C or the auxiliary DC input, choosing between them
  automatically.
- Supplies the tracker with ~5.17 V whenever the pack is above ~6.4 V, or
  whenever USB or auxiliary power is present — including with a flat pack.
- Passes USB data straight through to the tracker for programming and serial.
- Reports pack, input and charge status to the tracker over I2C.
- Blocks charging in the cold.

Charging is entirely self-contained. It needs no tracker, no firmware and no
configuration; the tracker can be absent or switched off.

---

## Pack requirements

- **2S lithium-ion, 8.4 V full charge.** The charger is strapped for 2S; this
  board does not support any other cell count.
- **Protected.** The pack must contain a PCM with over-voltage, under-voltage
  and over-current cutoff.

| Connector | Type | Net |
|---|---|---|
| Pack | JST-XH 2.50 mm 2-pin, or JST 2.0 mm 2-pin | PACK+ / GND |

The two pack connector footprints are in parallel; use one. The pack carries no
thermistor; charge temperature is sensed on this board (see Charging).

---

## Power inputs

| Input | Connector | Range | Notes |
|---|---|---|---|
| USB-C | USB-C receptacle | 5–15 V | Negotiates up to 15 V from a USB PD charger at up to 3 A. Any plain 5 V USB source also works, charging more slowly. |
| Auxiliary DC or solar | JST-XH 2-pin or JST 2.0 mm 2-pin | 5–20 V, **20 V maximum including panel open-circuit voltage** | A regulated DC supply or a small solar panel. Not protected against automotive load dump or reversed polarity. |

**Solar.** The charger has maximum power point tracking (MPPT) for a panel on
the auxiliary input. MPPT is off at power-up and turned on by the tracker over
I2C; without it the panel still charges, less efficiently. Choose a panel whose
open-circuit voltage stays under 20 V at the coldest expected temperature: a
rated Voc of about 17.5 V or less. Typical "12 V" panels (Voc 21–22 V) are
too high.

With both inputs present, the board picks one; nothing needs to be set. A higher-power
USB-C PD charger charges fastest. A weak 5 V source is accepted and simply
charges slowly.

---

## Charging

- Charge voltage 8.4 V, charge current 1 A, with no tracker involvement.
- The tracker can raise the charge current over I2C. If it stops servicing the
  charger, the board returns to 1 A on its own.
- **Cold inhibit.** Charging stops below roughly 0 °C and above roughly 60 °C,
  measured by a thermistor on this board. It senses air temperature at the
  board, not the cells, so it is approximate (see Known limitations).
- The **STAT LED** shows charge state: on while charging, off when complete or
  not charging, blinking on a fault.

---

## Output and power control

The output is on whenever the board has power, with no switch:

| Condition | Output |
|---|---|
| Pack above ~6.4 V | on |
| USB or auxiliary power present, any pack state | on |
| Ship mode | off |

**Turning off** is a tracker command: the tracker puts the charger into ship
mode over I2C, which disconnects the pack and drops the output. Pack drain in
ship mode is a few microamps, suitable for storage.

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
| INA226 monitor | 0x40 | pack current and voltage |

Both are on the tracker's main I2C bus and powered from this board's own 3.3 V
LDO, which runs from the system rail. They are powered whenever the board is,
and readable whenever the tracker is running; ship mode turns them off with
everything else. This board fits no I2C pull-ups.

The INA226 draws about 0.33 mA while converting. Firmware can put it in
power-down between reads.

---

## Interface

2 × 6, 0.1" shrouded and keyed — a box header for stacked builds, or a 12-way
IDC ribbon for cabled builds. The shroud prevents reversed insertion.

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

The pack and auxiliary inputs use standard, interchangeable 2-pin connectors,
because those are what packs and auxiliary leads use. A pack can be plugged into
the auxiliary input or a supply into the pack connector. Labeling is the only
control; an external supply in the pack connector lands directly on PACK+.

Charge temperature is sensed at the board, not at the cells. TH1 reads ambient
plus whatever heat reaches it from the charger and converter, so near 0 °C it
can read warm and permit charging of a pack that is colder than it reports.
Cold-charge inhibit is approximate.

The board is 2S only. A pack of any other cell count is charged toward 8.4 V
with only its own PCM to stop it.

Power-off depends on tracker firmware issuing the ship-mode command. With a pack
connected and the board not in ship mode, the output is on.

USB D+ and D− have no ESD protection between the receptacle and the tracker. A
damaged USB PHY usually still boots and beacons but can no longer be flashed.

V_EXT protection is a TVS2200 and the charger's input over-voltage protection.
The TVS2200 absorbs short spikes (hot-plug ringing, ESD) but not an automotive
load dump: when a vehicle battery disconnects with the alternator charging, the
bus can rise to tens of volts for hundreds of milliseconds, far more energy than
the TVS2200 can dissipate. A vehicle's normal running voltage (about 14.4 V) is
fine; vehicle installations need a protected or pre-regulated feed. There is no reverse-polarity protection on
V_EXT: a reversed supply forward-biases the TVS2200, which survives a small
panel's limited current but not a battery or stiff supply.

Solar MPPT depends on tracker firmware enabling it. With the tracker off or not
servicing the charger, a panel charges at a fixed input-voltage limit instead
of tracking its maximum power point.
