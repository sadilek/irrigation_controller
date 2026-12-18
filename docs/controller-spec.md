# Controller: specification

What the controller board has to do, how it is built and why. This is the first of three hold
points for the board.

Status: signed off by the owner on 2026-12-16. Written on 2026-12-06. What the schematic added
since then is in [`controller-schematic.md`](controller-schematic.md), what the layout and the box
added in [`controller-layout.md`](controller-layout.md) and
[`controller-enclosure.md`](controller-enclosure.md). On 2026-12-07 the owner dropped
the 120 Ω terminator the first version had; see [RS485](#rs485). On 2026-12-16 Codex reviewed the
page at the owner's request. The supply is isolated since then, and the checks before a valve opens
are stricter; see [What the review changed](#what-the-review-changed). On 2026-12-18 fuses F1 and F2
were replaced by types rated for AC, as the owner decided on 2026-12-17; the page needs the owner's
sign-off again for that change.

The controller sits in a dry shed at the near end of the buried cable. It replaces the D1 Mini, the
USB supply, the step-up converter and the RS485 module described in
[`existing-system.md`](existing-system.md#controller), and the 8 VA transformer next to them. The
cable, the valve nodes on it and the registers they offer stay as they are
([`bus-protocol.md`](bus-protocol.md), [`valve-node-spec.md`](valve-node-spec.md),
[`valve-node-firmware.md`](valve-node-firmware.md)).
[Answers to the existing system](#answers-to-the-existing-system) lists what those pages left to
the controller, with what this board does about each point.

Every rating below is read from the datasheet named in [Sources](#sources) and cited with page or
table. Stock, class and price are from the JLCPCB parts catalogue on 2026-12-16 and have to be
checked again before an order.

## Decisions the owner was asked to make

The owner accepted these six points with the sign-off. Each one is explained in the section named.

1. **A new transformer, 24 V and 40 VA.** The 8 VA transformer cannot feed a valve and the
   controller. The replacement is a short-circuit-proof safety transformer for the DIN rail, bought
   by the owner; the Hager ST314 is the example checked here. See [Transformer](#transformer).
2. **The logic and the bus get an isolated supply.** They are fed from the valve transformer, as the
   baseline asks, but through a converter module with its own small transformer inside. A 24 VAC
   wire that touches a bus wire in the cable then harms nothing. The first version of this page tied
   the two together; the module costs about $4 more. See [One transformer, two isolated
   sides](#one-transformer-two-isolated-sides).
3. **A relay takes 24 VAC off the cable while no valve is open.** This is an addition to the
   baseline. A valve whose triac has failed short then closes when the controller says so, and the
   cable carries no 24 VAC outside watering. Before a valve opens, the controller checks every
   connected valve. One faulty valve or silent node therefore stops all watering. It goes on once
   the fault is repaired, or once the owner has made sure that this valve cannot water and has taken
   it out of service in Home Assistant. See [24 VAC output](#24-vac-output).
4. **The bus leaves through one RJ45 jack**, wired like the jacks of the valve nodes. The cable's
   end in the shed, on screw terminals today, gets a plug. The bias is fixed on the board, without
   jumpers; the bus has no terminator. See [RS485](#rs485) and [Outline and
   connectors](#outline-and-connectors).
5. **ESP32-C3 module, programmed through a USB-C socket on the board.** The chip has USB built in,
   so the board needs no USB serial chip and no adapter. See [Module and pin
   assignment](#module-and-pin-assignment).
6. **A printed box on the wall, open to the air, cables leaving downwards.** The owner states where
   it hangs and how much room there is before the enclosure is designed. See [Outline and
   connectors](#outline-and-connectors).

## Requirements

| # | Requirement | Source |
|---|---|---|
| C1 | Speaks Modbus RTU at 9600 baud, 8N1, to the valve nodes; offers Home Assistant the same six switches under the same names as today | [`bus-protocol.md`](bus-protocol.md), [`existing-system.md`](existing-system.md#controller) |
| C2 | Powered from the 24 VAC transformer alone: no USB supply, no step-up converter | Baseline |
| C3 | Feeds six nodes with one valve open (0.07 A) with at least 8.3 V at the far node, and can deliver twice that current | Baseline, [`valve-node-spec.md`](valve-node-spec.md#current-budget-on-the-12-v-pair) |
| C4 | Passes 24 VAC to the cable for one valve: 0.37 A at switch-on, 0.21 A holding | [`existing-system.md`](existing-system.md#valves) |
| C5 | Biases the bus; the nodes do not, and nothing terminates it | [`valve-node-spec.md`](valve-node-spec.md#rs485) |
| C6 | A short at a node draws at most 15 A peak through the node's triac until the node's fuse trips. The triac withstands that for about 15 mains cycles | [`valve-node-spec.md`](valve-node-spec.md#faults-on-the-24-vac-side) |
| C7 | Clamps induced surges on every pair of the buried cable, with parts that do not wear out. No test with a surge generator is planned | Plan |
| C8 | A single fault in the cable, a short within a pair or a contact between two pairs, closes the valves or leaves them under control and starts no fire. After a short within a pair is removed, the system works again, if need be after the transformer was off for some minutes. A short directly at the controller may weld the relay, which then has to be replaced | Bus fault of 2026-11 |
| C9 | Never more than one valve commanded open. A second one that opens by a fault is closed within about 3 s. No valve stays open because Home Assistant, the Wi-Fi link or a node failed | [`existing-system.md`](existing-system.md#one-valve-rule-in-home-assistant) |
| C10 | Assembled completely by JLCPCB, two layers, nothing soldered by hand | `CLAUDE.md` |
| C11 | The board works from −20 to +50 °C in the shed, up to 60 °C inside its box. The transformer has its own limit, see [Transformer](#transformer) | Shed without heating |

Not required, and not claimed: surviving a direct lightning strike, working outdoors or in a damp
room, and running the valves without the transformer.

## Block diagram

```
      24 VAC side                                    ║   logic side
                                                     ║                           J2 bus jack
 transformer  J1                                     ║                          ┌──────────┐
 ┌────────┐         fuse F2     relay K1, 2 poles    ║                          │          │
 │ 230 V/ ├──┬────────────────────/ ─────────┬───────╫──────────────────────────┤ 24 VAC a │
 │ 24 V   ├──┼─┬──────────────────/ ─────────┼─┬─────╫──────────────────────────┤ 24 VAC b │
 └────────┘  │ │                  ▲          │ │     ║                          │          │
             │ │                  ║       TVS D2     ║                          │          │
        fuse F1│                  ║       opto U5 ───╫──► "24 VAC present"      │          │
             │ │                  ║                  ║                          │          │
            TVS D1                ╚══ coil ══════════╬═════╗                    │          │
         rectifier BR1                               ║     ║                    │          │
         400 µF, 18 to 47 V                          ║     ║                    │          │
               │           ┌─────────────────────────╨┐    ║                    │          │
               └───────────┤ isolated converter U1    ├─12 V─┬─ D3 ─ fuse F3 ─┬─┤ +12 V    │
                           └─────────────────────────╥┘      │              TVS D5         │
                                                     ║       D4                 │          │
                  USB-C, 5 V ── D7 ──────────────────╫───────┤        GND ──────┤ GND      │
                                                     ║  ┌────┴────────┐         │          │
                                                     ║  │ converter U2│         │          │
                                                     ║  └────┬────────┘         │          │
                                                     ║       │ 3.3 V            │          │
                                                     ║  ┌────┴─────┐ ┌───────┐  │          │
   USB-C data ───────────────────────────────────────╫──┤ ESP32-C3 ├─┤ RS485 ├──┤ A, B     │
   2 buttons, 3 LEDs, bus voltage, 24 VAC present ───╫──┤ module   │ │ 1 kΩ  │  │          │
                                                     ║  └──────────┘ │ bias, │  │ spare ×2 │
                                                     ║               │TVS D6 │  │          │
                                                     ║               └───────┘  └──────────┘
```

The double line is the isolation barrier. Only the converter U1, the relay K1, the optocoupler U5
and four high-value resistors cross it. Reference letters are this page's; the schematic numbers the
parts itself.

## Power

### Transformer

The transformer is the one part of the controller that is not on the board. It sits on the DIN
rail where the 8 VA one sits today and is bought by the owner. What it has to deliver:

| Load | Typical | Largest |
|---|---|---|
| One valve | 5.0 VA holding | 8.9 VA at switch-on |
| Monitors and snubbers of six valves | 0.3 VA | 0.3 VA |
| Controller, see [Power budget](#power-budget) | about 4 VA | about 11 VA |
| **Sum** | **about 9 VA** | **about 20 VA** |
| A second valve open by a fault, for up to 3 s | | + 8.9 VA |
| The 24 VAC pair shorted at the far end of 100 m of cable: 24 V into 26 Ω | | 22 VA, for as long as the short lasts |

A rectifier with a capacitor draws its current in short pulses, so the controller loads the
transformer with about twice as many volt-amperes as it uses watts (calculated with the rectifier
model below). Valve figures are from [`existing-system.md`](existing-system.md#valves), the cable's
26 Ω from [the same page](existing-system.md#cable).

Requirements for the transformer:

| Requirement | Value | Why |
|---|---|---|
| Kind | Safety isolating transformer, 230 V to 24 V, 50 Hz, for continuous load, DIN rail | A bell transformer is built for short loads. The isolation between mains and secondary is the only barrier between the mains and the whole buried cable |
| Rated power | 40 to 63 VA | 40 VA carries the largest case and the shorted cable at the same time. More than 63 VA raises the short-circuit current for no gain |
| Ambient temperature | Rated for the hottest summer day at the place where it hangs | See the checked example |
| Internal resistance | At least 1.5 Ω: no-load voltage minus 24 V, divided by the rated current | It limits the current into a short (C6) |
| Protection | Short-circuit proof by a built-in protector | The board's fuses protect the board and the cable, not the transformer |
| No-load voltage | At most 30 V at 230 V mains | The TVS diodes on the 24 VAC pair, here and on every node, stand off 48 V peak, which is 33.9 V RMS ([`valve-node-spec.md`](valve-node-spec.md#protection-concept)). 30 V at 230 V becomes 33 V at mains 10 % high |
| Secondary | Not connected to protective earth | See [What the cable does to the controller](#what-the-cable-does-to-the-controller) |

Checked example: Hager ST314. 40 VA, secondary 12 or 24 V, no-load voltage 27.5 V on the 24 V
winding, a thermal switch in the primary against short circuit and overload, 4 modules (70 mm)
wide (Hager, product datasheet ST314 and specification text ST314). 27.5 V becomes 30.3 V at mains
10 % high, below the 33.9 V limit. **It is rated for −20 to 35 °C only.** It fits if its place stays
below 35 °C in summer. If not, another type is needed: the DIN-rail range of Block is rated up to
40 °C and is short-circuit proof (63 VA in the 24 V range; Block datasheet ACT series). No type
rated for 50 °C was found, and no no-load voltage for the Block range. Whether the ST314's thermal
switch closes again by itself is not stated in its datasheet.

Short-circuit current. Between no load and 1.67 A the checked transformer's voltage falls by 3.5 V,
so it behaves like 2.1 Ω in series. This is an estimate from its load regulation, not a datasheet
value. At the 9 VA this system draws it delivers about 26.7 V. Into a short on the board it delivers
at most about 30.3 V / 2.35 Ω = 13 A RMS, with 0.25 Ω for fuse F2 added, its lowest resistance
(Littelfuse RXEF series, p. 2).

Requirement C6. The node's triac withstands 30 A peak for one mains cycle, 17 A for ten and about 15
A for fifteen, starting at 25 °C (ST DocID7699 Rev 9, figure 6, p. 4). The node's fuse needs up to
0.15 s at 8 A, which is eight cycles. 15 A peak is 10.6 A RMS, so the whole loop of transformer,
fuse and cable to the nearest node needs at least 2.9 Ω with the checked transformer at mains 10 %
high, and 3.1 Ω with 33 V. **This is measured at the nearest node before the new transformer feeds
the cable:** the voltage without load, then with a resistor that draws about 1 A; the difference
divided by the current is the loop's resistance. By estimate the cable adds 0.26 Ω per metre, so 3
to 6 m of cable to the first node are enough, twice that if the spare pair is connected in parallel.
If the loop has less, a longer piece of cable adds what is missing.

What it means for the valves. The old transformer was loaded beyond its 8 VA whenever a valve
switched on. The new one stays near its no-load voltage, so a far valve sees about 3 V more than the
nominal 24 V minus the cable's drop. 100 m of cable take about 5.5 V at 0.21 A, so the farthest
valve holds with about 20 V; the same cable works today with the weaker transformer. With the
checked transformer, at mains 10 % high, a valve close to the controller sees up to 29 V; Hunter
publishes no upper limit ([Open points](#open-points)).

The mains side of the transformer is house wiring and not part of this project.

### One transformer, two isolated sides

A bridge rectifier (BR1) charges a reservoir of 400 µF (C1 to C4). An isolated converter module (U1)
makes 12 V from it for the bus and the relay; a small step-down converter (U2) makes 3.3 V for the
logic.

The valve node keeps the 24 VAC pair and the 12 V pair apart, and only optocouplers cross
([`valve-node-spec.md`](valve-node-spec.md#isolation-between-24-vac-and-logic)). The controller does
the same. U1 is tested with 1600 V DC for one minute between input and output (YLPTEC URB_S-6WR3, p.
2), the relay with 5000 V AC between coil and contacts, the optocoupler with 5000 V.

Why isolate, and not rectify straight into the logic supply. A rectifier without isolation ties the
logic ground to the 24 VAC pair. The first version of this page did that and called a contact
between a 24 VAC wire and a bus wire harmless. That was wrong. In the jack and in the plug the 24
VAC contact 2 lies next to the +12 V contact 3. If the two touch, or a spade cuts the cable, current
flows from the 24 VAC wire through the TVS diode of the +12 V or bus wire to ground, and through the
rectifier back to the transformer, on every half-cycle. A TVS diode stands a surge of a millisecond,
not a continuous current; it would burn, on the controller and on the nodes. With isolation the same
contact drives no harmful current. It takes a second contact, from the other 24 VAC wire to the same
side, to do damage.

A first contact stays unnoticed, because everything keeps working. That is the price of every isolated supply. A multimeter between the pairs finds it: without a
contact it reads megaohms.

Two pairs of resistors, 2 MΩ in total each, connect the 24 VAC pair to the logic ground, one before
and one behind the relay. They drain static charge, which nothing else would. Through a fault they
pass about 20 µA. The converter's datasheet also shows two 1 nF capacitors across the barrier
against radio interference (p. 4); the schematic has them
([`controller-schematic.md`](controller-schematic.md#deviations-from-the-specification), number 2).

A second winding or a second transformer would isolate as well and needs more room on the DIN rail.
Half-wave rectification loads the transformer with direct current.

### Rectifier, reservoir and the voltage they see

| Part | Choice | What the datasheet says | Why |
|---|---|---|---|
| F1 | 0443001.DR, one-time fuse, slow-blow, 1 A, surface-mount, 10.1 × 3.1 mm | 250 V AC, interrupts 50 A at 250 V AC; opens within 120 s at 250 % and holds 100 % for at least 4 h; 0.18 Ω cold and 10.17 A²s melting I²t, both nominal; to be derated by 25 % for continuous operation, and by about 5 % more at 60 °C (Littelfuse 443 series, 2016, p. 1 and 2) | Takes the electronics off the transformer when anything behind it fails short: D1, the rectifier, a capacitor, the converter. The electronics draw 0.16 A RMS typically and 0.55 to 0.6 A with U1 at its full 6 W and low mains, against 0.7 A allowed at 60 °C. Charging the empty reservoir takes 0.3 A²s. One-time, because a short behind it means a broken part that needs repair anyway |
| D1 | SMBJ48CA across the pair, behind F1 | Stand-off 48 V, breakdown from 53.3 V, clamps at 77.4 V with 7.8 A, 600 W for 10/1000 µs (Littelfuse SMBJ series, p. 2) | The same part as on every node. It also stops what comes through the transformer from the mains |
| BR1 | MB10S bridge rectifier | 1 A average, 1000 V, 35 A surge for 8.3 ms, 85 K/W (MDD MB1S thru MB10S, p. 1) | Carries about 0.26 A at most. Charging the empty reservoir takes up to 28 A for half a millisecond |
| C1 to C4 | 4 × 100 µF, 100 V, aluminium electrolytic, 12.5 × 13.5 mm | 450 mA ripple each at 100 kHz and 105 °C, times 0.7 at 120 Hz; tolerance ±20 %, up to 30 % less after 5000 h at 105 °C; −55 to 105 °C (Lelon VZH series, p. 1 and 3) | Keeps the converter above its 18 V also with aged capacitors. Ripple current is about 0.45 A at most, against 1.2 A allowed for the four |

The reservoir's voltage, from a model with a sinusoidal source, the transformer's resistance, 2 V
across the rectifier and a load of constant power:

| Case | Lowest | Highest |
|---|---|---|
| The checked transformer at 230 V, typical load of 1.9 W | 35 V | 36 V |
| The same, 6 W | 32 V | 36 V |
| Weakest case: 21.6 V at mains 10 % low, less the drop from a valve switching on, capacitors at 224 µF, 6 W | 18.6 V | 27 V |
| No load, mains 10 % high, transformer at the allowed 30 V | | 45 to 47 V |

Everything on this rail is rated at least 100 V, except the converter. Its input is specified for 18
to 75 V, at most 80 V, and 100 V for one second (YLPTEC, p. 1). D1 clamps at 77.4 V with 7.8 A and a
few volts higher when it is warm; a surge lasts milliseconds.

Electrolytic capacitors are excluded on the valve node, which lies in the ground for years without
being looked at. Here the reservoir needs 400 µF at 100 V, which no other kind offers at this size;
the parts are rated 5000 h at 105 °C and will see 60 °C at most.

A tripped F1 or F2 carries the 34 to 47 V peak of the pair, and in a surge more: D1 and D2 sit behind the fuses,
so nothing limits a surge on a tripped F1, and on F2 two clamp levels can add up to about 160 V. Until 2026-12-18
both fuses were resettable types rated 60 V DC only (BSMD2920-075-60V), whose maker advises against such a use. Since
then both are rated for AC: F1 for 250 V, F2 for 72 V (owner, 2026-12-17). A strong surge while a fuse is tripped
stays possible; it takes a short and the surge at the same time, and the owner accepts it. The calculation and the
alternatives are in [`controller-schematic.md`](controller-schematic.md#f1-and-f2-at-24-vac).

### Converters

| Part | Choice | What the datasheet says |
|---|---|---|
| U1, to 12 V | URB4812S-6WR3, isolated converter module, SIP-8, 22 × 9.5 × 12 mm | Input 18 to 75 V, starts at 18 V at most and stops at 14.5 V typically; output 12 V ±3 %, 0.5 A, up to 330 µF; overload limit at 110 to 230 % of the rated current, continuous short-circuit protection that recovers by itself; full power up to 85 °C; 1600 V DC isolation (YLPTEC URB_S-6WR3, p. 1 to 3) |
| U2, to 3.3 V | TPS62933, synchronous step-down converter | Input 3.8 to 30 V, absolute maximum 32 V, 3 A (TI SLUSEA4D, p. 1 and 5) |
| D3, D4, D7 | SS14 Schottky diodes | 40 V, 1 A, at most 0.55 V at 1 A (MDD SS12 thru SS120, p. 1) |

Why a module. A step-down converter with its inductor is cheaper (LM5017, about $2 with its parts),
but does not isolate. The module also fixes the current limit, the start-up and the recovery after a
short, and it has a second source with the same name and size (EVISUN, C52192004). The nodes'
capacitors, about 10 µF each, stay far below the 330 µF it can start. The start with six empty nodes
is part of the bring-up.

Voltage for the nodes. The module delivers 11.64 to 12.36 V. D3 and F3 (0.35 to 5 Ω) take 0.3 to 0.9
V at 0.07 A, so the jack carries 10.7 to 12.1 V. 26 Ω of cable take 1.8 V. That leaves a calculated
8.9 V at the far node in the worst case and about 9.8 V typically; a node needs 8.3 V. The cable's
26 Ω are an estimate, and the module's output can dip by up to 5 % for half a millisecond at a load
step, so the voltage at the farthest node is measured at commissioning, with a valve open and the
node answering.

The 3.3 V converter runs from 12 V through D4, or from the USB socket through D7, so the module can
be programmed on a desk without 24 VAC. The socket has to carry at least 4.35 V then. The bus and
the relay stay without power, because D4 blocks towards the 12 V rail.

The inductor of U2 and all other capacitors are sized in
[`controller-schematic.md`](controller-schematic.md#deviations-from-the-specification). The inductor
must not saturate at the converter's current limit. This page had announced 6.8 to 10 µH; the
schematic has 4.7 µH, as TI's table recommends.

### Power budget

On the 12 V rail:

| Consumer | Typical | Design maximum | Source |
|---|---|---|---|
| Bus: six nodes, one valve open | 64 mA, 70 mA while a node answers | 200 mA, the hold current of fuse F3 | [`valve-node-spec.md`](valve-node-spec.md#current-budget-on-the-12-v-pair) |
| Relay coil, 360 Ω ±10 %, while a valve is open | 33 mA | 38 mA, 45 mA at −20 °C | Hongfa HF115F, p. 1 |
| 3.3 V converter: Wi-Fi module 84 mA receiving, 350 mA in a transmit burst, supply capable of 500 mA required; transceiver 2.4 mA, LEDs 6 mA | 34 mA | 172 mA | Espressif ESP32-C3-MINI-1 v2.3, tables 6-2 and 6-4, p. 21 and 22; TI SLLSF20B, 6.7, p. 6 |
| **Sum** | **0.13 A, 1.6 W** | **0.42 A, 5 W** | |

U1 delivers 0.5 A and 6 W. From the reservoir that is about 1.9 W typically and 6 W at most, with
the module's 84 to 86 % (p. 1, measured at 48 V and full load). 100 mA for the Wi-Fi module on
average and 88 % for U2 are assumed until measured.

Six nodes with one valve open draw a third of what F3 holds at 25 °C and half of what it holds at
60 °C (0.14 A). That is the twofold current of requirement C3. The voltage at the far
node is calculated for the real load, not for twice that.

## 24 VAC output

Path: input terminal, fuse F2 in one wire, relay K1 in both wires, TVS D2 and optocoupler U5 across
the pair, jack.

| Part | Choice | What the datasheet says |
|---|---|---|
| F2 | RXEF075, resettable, through-hole, 10.2 × 3.0 mm, 15.2 mm high | Holds 0.75 A at 20 °C and 0.47 A at 60 °C, trips at 1.5 A; 72 V AC RMS or DC, 40 A; at most 6.3 s at 3.75 A, typically about 0.4 s at 8 A and 0.1 s at 14 A; 0.25 to 0.40 Ω new, at most 0.60 Ω one hour after a trip; typically 0.92 W while tripped, in still air at 20 °C (Littelfuse RXEF series, 2018, p. 2 and 3, curve J). Carries 0.22 A with one valve open, 0.37 A at switch-on |
| K1 | HF115F/012-2ZS4, two changeover contacts, sealed; only the normally open contacts are used | Contacts 8 A at 250 V AC; coil 12 V, 360 Ω ±10 %, about 400 mW, pulls in from 8.4 V at 23 °C; 5000 V AC between coil and contacts, 1000 V AC across an open contact; operates within 15 ms; −40 to 85 °C (Hongfa HF115F, 2023 Rev. 2.01, p. 1) |
| D2 | SMBJ48CA across the pair at the jack | As D1 |
| U5 | LTV-814S-TA1 with 15 kΩ in series, the node's monitor circuit | Two LEDs back to back, current transfer at least 20 % at 1 mA, 5000 V RMS, −50 to 110 °C (Lite-On LTV-8x4 series Rev. J, p. 2, 9 and 10) |

U5 tells the module whether 24 VAC is present behind the relay. It shows a relay that did not close,
contacts that stay closed, a tripped F2 and a missing transformer.

### Why a relay

Without it the cable carries 24 VAC all year, and the controller has no way to close a valve
except by asking its node. With it:

- **A shorted triac no longer means a valve that cannot be closed.** A triac fails short, and a
  surge is what makes it fail. The node's monitor reports the fault
  ([`valve-node-firmware.md`](valve-node-firmware.md#registers), value 2), but the valve stayed
  open until someone pulled a plug. Now it is open only while the relay is closed.
- **A node that does not obey is closed anyway.** A node closes its valves 60 s after it lost
  the bus. The controller opens the relay at once.
- **The cable carries no 24 VAC outside watering**, so none in winter and at night.

The relay alone does not prevent a second open valve. It feeds all nodes at once, so a shorted triac
at valve A waters as soon as the relay closes for valve B. The controller therefore checks every
connected output before it opens one and while one is open
([Behaviour](#behaviour-input-for-the-esphome-configuration)). A shorted valve gets power for about
a second in that check. If a triac fails during watering, the relay opens within about 3 s. Two open
valves for that time overload neither the transformer nor the cable.

What it costs:

- $2.85 and 33 mA while a valve is open.
- With the relay open, the monitor of every closed output reads "no voltage" (value 2). The monitors
  mean something only while the relay is closed.
- Contacts can weld. If both do, U5 still sees 24 VAC with the relay off. The controller then opens
  no valve any more, keeps telling the nodes to close, and reports the fault. The relay has to be
  replaced.

Why a relay and not a triac. A relay opens both wires; a triac leaks through its snubber and drops
about a volt. In normal operation the relay switches no solenoid current, because the node's triac
closes after it and opens before it. It does charge the snubbers of the six nodes' outputs, 600 nF
behind 100 Ω each, for some microseconds. If the controller restarts while a valve is open, the
relay breaks 0.3 A of solenoid current; the TVS diodes across the pair take the solenoid's energy,
about 16 mJ (estimated from the holding current as 0.36 H at 0.3 A peak), against the 600 W they
stand for a millisecond.

Why two poles. One pole would stop the valve current just as well. The second one, which this relay
has anyway, takes the other wire off the transformer too.

The coil is driven from the 12 V rail by a transistor with a pull-down and a flyback diode, so the
relay is open during reset, programming and boot. The diode delays the release by some milliseconds.
A warm coil needs more voltage to pull in, about 9.7 V at 60 °C; the rail has at least 11.6 V. The
contacts are silver alloy, which needs some current to stay clean; 0.2 A at 24 V is enough.

### Faults on the 24 VAC side

A resettable fuse is slow near its trip current. Between the current it holds and the current that
surely trips it (0.75 and 1.5 A for F2 at 20 °C), it may trip after minutes or not at all. Two such
fuses in series are not strictly selective either.

| Fault | What happens |
|---|---|
| Valve wire or solenoid shorted at a node | The node's fuse (0.5 A hold, 1.0 A trip) usually trips first, because it is the smaller one, and the other nodes keep their supply. If F2 trips too, all valves close, and U5 shows it. The relay opens, and both fuses cool down and reset |
| The 24 VAC pair shorted close to the controller | Up to 13 A RMS flow until F2 trips, typically after about 0.1 s at 14 A and 0.4 s at 8 A; the datasheet gives a maximum only for 3.75 A, 6.3 s. The valves close. U5 reports no voltage and the relay opens. If the converter's supply breaks down first, the controller restarts, and the relay is open after a restart. The relay stays open until somebody opens a valve again. The jack's contacts (rated 1.5 A, Amphenol, p. 1) and the relay's (8 A) have no rating for such a pulse; the relay may weld, which U5 shows, and has to be replaced then |
| The pair shorted far away | The cable limits the current, to 0.9 A at 100 m, and F2 may or may not trip. The transformer carries it (22 VA) and the cable turns 21 W into heat over its whole length. Voltage is missing at the short and beyond it; nodes closer to the controller still get part of it. The monitors of closed valves at and beyond the short read "no voltage", and the relay opens within about 3 s. If no monitor shows it, the short ends with the valve's run time |
| The wires between transformer and board shorted | No fuse on the board sees this current. The transformer's protector acts, and the controller is off until the short is removed |
| A 24 VAC wire touches a bus wire | Only microamperes flow, everything keeps working, nothing reports it. A second contact from the other 24 VAC wire is a short through the bus parts |
| D2 shorted | As a short close to the controller, and no valve opens until D2 is replaced |
| D1, rectifier, reservoir or converter input shorted | F1 blows, the controller is off until the part and F1 are replaced |

## 12 V bus output

Path: 12 V rail, diode D3, fuse F3, TVS D5 to ground, jack.

| Part | Choice | What the datasheet says | Why |
|---|---|---|---|
| D3 | SS14 | See [Converters](#converters) | A surge on the +12 V wire that D5 clamps at 24.4 V cannot push current back into the 12 V rail |
| F3 | mSMD020-60V, the part every node uses as F1 | Holds 0.20 A at 25 °C and 0.14 A at 60 °C, trips at 0.40 A, within 0.02 s at 8 A, 0.35 to 5 Ω, 0.8 W when tripped (Techfuse mSMD020-60V, p. 2) | Takes a shorted 12 V pair or a shorted D5 off the rail. Six nodes draw 0.07 A |
| D5 | SMBJ15A, unidirectional | Stand-off 15 V, breakdown from 16.7 V, clamps at 24.4 V with 24.6 A (Littelfuse SMBJ series, p. 2) | The nodes use the bidirectional type, so that a reversed supply does not short the bus through it. The controller is the supply; a unidirectional part also clamps a negative surge, at its forward voltage |

A short on the 12 V pair, near or far, can overload the converter. Far away the cable limits it to
about 0.4 A, close to the controller only the converter's own limit does (0.55 to 1.15 A). Two
things can happen. F3 trips, and the controller keeps running or comes back and reports all nodes
offline. Or the converter keeps trying, and the controller stays off until the short is removed.
Both are safe, because the relay is open either way, and without 12 V every node closes its valves.

After the short is gone, F3 is expected to cool down and reset, because the nodes draw too little to
keep it hot (about 0.8 W, a typical figure). If it does not, the transformer is switched off for
some minutes. The bring-up tries both shorts.

## RS485

| Part | Choice | What the datasheet says |
|---|---|---|
| U4 | THVD2410DR at 3.3 V, the node's transceiver | Supply 3 to 5.5 V; bus pins withstand ±70 V; at least 1.5 V into 54 Ω over the whole supply range; inputs read 2 V as high; 2.4 mA while listening (TI SLLSF20B, p. 4 to 6) |
| D6 | PSM712-LF-T7 at the jack, the node's TVS | Clamps at 30 V with 30 A (ProTek 05094.R8, p. 2) |
| Termination | None | |
| Bias | 1 kΩ from A to 3.3 V and 1 kΩ from B to ground, fixed, 0.25 W | |

The transceiver and its TVS are the node's, for the node's reason. The TVS limits a surge to 30 V
and the bus pins withstand 70 V, so no series resistors are needed
([`valve-node-spec.md`](valve-node-spec.md#rs485)).

Termination. There is none, here or on the nodes. One bit at 9600 baud lasts 104 µs, and a
reflection runs to the end of 100 m of cable and back in about a microsecond, so it dies out early
in the bit ([`valve-node-spec.md`](valve-node-spec.md#rs485)). A 120 Ω terminator would cost every
node that answers about 35 mA, and it would pull the idle level down so far that the bias would need
a few hundred ohms and several milliamperes all the time. The first version of this page had one, to
hold the idle bus with a low resistance; the owner dropped it on 2026-12-07 to keep the power for
driving the bus small. The bias below holds the idle level higher without it.

Idle level. The six nodes' receivers and the controller's own load each wire with 13.7 kΩ at least
(96 kΩ each, as counted in the valve node's specification). By this estimate wire A sits at 3.3 V ×
13.7 kΩ / (13.7 kΩ + 1 kΩ) = 3.1 V and wire B near ground, so about 3 V between A and B, A positive.
The receivers read everything above 0.2 V as idle (TI SLLSF20B, 6.7, p. 6). The bias costs 0.2 mA.

Why 1 kΩ. A larger value gives nearly the same idle level and less hold. What leaks or couples
onto a wire has to move it by about 3 V against 1 kΩ before a receiver reads a wrong level. With
4.7 kΩ, the value on the old modules, about a fifth of that current is enough. A smaller value costs
drive current. If +12 V touches wire B, the resistor there turns 0.15 W into heat, which a resistor
of size 1206 stands.

Load on a node that answers. Its driver works against the two bias resistors only: about 5 mA where
a terminator took 35 mA, plus up to 2 mA for the driver itself (TI SLLSF20B, 6.7, p. 6). In the
valve node's budget ([`valve-node-spec.md`](valve-node-spec.md#current-budget-on-the-12-v-pair)) the
case "six nodes, one valve open, a node answering" falls from 99 mA to about 70 mA.

Direction. The module switches the driver on for each request and off after its last bit;
ESPHome's Modbus component does that on one pin. The pin has a 10 kΩ pull-down, so the driver is
off during reset, programming and boot. The receiver enable is tied to the same pin, as on the
node, so the controller does not hear its own request; the receive pin has a pull-up for that
time.

Polarity. The jack is wired as the nodes' jacks: brown is A. A cable crimped to the standard
colour order cannot be wrong. The open point "polarity of the RS485 pair" of
[`bus-protocol.md`](bus-protocol.md#open-points) ends with the old module.

The bias has no jumper. A board without options needs no decision at commissioning.

## Protection concept

### What the cable does to the controller

The valve node floats. It has no connection to earth, so a surge induced into the cable lifts it
with all eight wires and little current flows through it
([`valve-node-spec.md`](valve-node-spec.md#what-the-cable-does-to-the-node)). The controller is
built to float in the same way. Its only connections are the cable, the transformer's secondary
and the radio. The path to earth is the transformer's insulation between secondary and mains. For
that reason the transformer's secondary is not earthed and the board has no earth terminal. Inside
the controller the logic side floats against the 24 VAC side too.

A computer on the USB socket puts the logic ground on earth, an oscilloscope likewise the point it
is clipped to. One such connection harms nothing, because both sides float. Neither belongs on the
board during a thunderstorm, and only one oscilloscope ground at a time, on one side.

What the controller sees are the differences between the wires. Each pair is clamped where it
enters the board:

| Path | Protection | Clamp level | Weakest part behind it |
|---|---|---|---|
| A or B against ground | PSM712 at the jack | +30 V at 30 A, −17 V at 34 A (ProTek 05094.R8, p. 2) | Transceiver bus pins, ±70 V. The bias resistors pass up to 30 mA for that time |
| +12 V against ground | SMBJ15A at the jack, behind F3 and D3 | 24.4 V at 24.6 A, its forward voltage when negative | D3, 40 V. The voltage measurement is divided to stay below 3.3 V |
| 24 VAC a against b, at the jack | SMBJ48CA, behind the relay | 77.4 V at 7.8 A | Relay contacts, 1000 V AC when open |
| 24 VAC a against b, at the input | SMBJ48CA, behind F1 | 77.4 V at 7.8 A | Converter input, 80 V, 100 V for one second |
| 24 VAC pair against the logic side | No clamp. Isolation by converter, relay, optocoupler and board clearance | | Converter, 1600 V DC for one minute |
| USB socket | USBLC6-2SC6 at the socket | | Module pins |

The clamp levels hold for the currents named, at 25 °C. The nodes' barrier is stronger than the
controller's, 5000 V against 1600 V. A surge is induced into both pairs of the cable alike, so
little of it appears across the barrier; how much, nobody has measured.

A TVS that is overloaded usually fails short. Behind a fuse that fuse limits the current: D1 behind
F1, D2 behind F2, D5 behind F3. D6 on the bus pair has no fuse; a shorted D6 stops the bus, and it
is the first part to look at when no node answers and the cable is unplugged. A TVS that burned open
leaves everything working without protection, and nothing reports it. D2, D5 and D6 sit at the jack,
before any other part on their nets.

What this does not cover: a direct or very close strike, as on the node.

### One failed part

| Part fails | What happens |
|---|---|
| Both relay contacts welded, or the relay's transistor shorted | 24 VAC stays on the cable. U5 reports it, the controller opens no valve any more, and the nodes keep theirs closed |
| One relay contact welded | Nothing is noticed, the other contact still switches |
| Relay does not close, F2 or U5 open | U5 reports no voltage, no valve opens |
| D3 or F3 open | All nodes offline; the bus voltage reads near zero |
| Rectifier diode or one reservoir capacitor open | More ripple; the controller may restart under load |
| U1 fails | It is isolated, so the reservoir's voltage does not reach the logic. Too high an output would damage U2 and the module; nothing on the board stops that |
| U2 fails short | 12 V reach the 3.3 V parts. The module and the transceiver are lost, and the controller is offline in Home Assistant. The nodes close their valves after 60 s |
| D7 fails short | 12 V reach the USB socket. A computer plugged in at that moment can be damaged |

The last three need a repair or a new board. A shed controller at this price does not carry parts
against them.

### A controller that hangs

- The relay's transistor and the driver enable are pulled to their off state. A module in reset,
  in its boot loader or without firmware holds no valve open and does not hold the bus.
- A pull-down does not help against a module that hangs with its output switched on. Its watchdog
  restarts it, and a restart opens the relay. The bring-up tests this with the real firmware and
  measures the time.
- The nodes close their valves by themselves 60 s after the last request. Only a hung controller and
  a shorted triac together leave a valve open, until the watchdog acts.
- The converters limit their current by themselves.

### A wrong plug in the jack

The jack looks like a network socket. A network device plugged into it joins +12 V and ground
through the winding of its transformer, and may be damaged by that. F3 and the converter limit the
current. 24 VAC does not reach the device: the relay closes only after the node answered, and a
network device does not answer. The jack is labelled, as on the nodes.

## Module and pin assignment

ESP32-C3-MINI-1-H4X: Wi-Fi module with antenna on the board, 4 MB flash, 13.2 × 16.6 mm, −40 to
105 °C, supply 3.0 to 3.6 V with 0.5 A available (Espressif ESP32-C3-MINI-1 v2.3, p. 3 and 21).

Why this module:

- It is the baseline's ESP32 in its smallest form, and it needs little: one serial port, a
  handful of pins, Wi-Fi. A single core is enough for a bus at 9600 baud.
- USB is built into the chip. A USB-C socket, two resistors and a protection part replace the USB
  serial chip of a classic ESP32 board. The first firmware goes in through that socket; the chip's
  boot loader accepts it over USB (p. 13). Later updates go over Wi-Fi.
- The variant matters. The plain N4 and H4 variants are marked "not recommended for new designs";
  the X variants are the recommended ones (p. 3). JLCPCB has 4,396 of the H4X (2026-12-16).

The antenna is on the board, as on the D1 Mini that works at the same place today. A variant
with a socket for an external antenna exists (MINI-1U) and fits the same footprint except for the
antenna area; it would need a bought antenna and is the fallback if reception in the box is poor.

| Pin | Function | Note |
|---|---|---|
| GPIO0 | Free | Analogue input; test pad |
| GPIO1 | Bus voltage at the jack, behind F3 | Analogue input, range 0 to 2.5 V (Espressif ESP32-C3 datasheet, p. 57). The divider maps 30 V to 2.5 V, so the clamp level of 24.4 V gives 2.0 V |
| GPIO2 | Free | Pulled up, as Espressif recommends for this boot pin (p. 13); test pad |
| GPIO3 | 24 VAC present, from U5 | Weak pull-up, as on the node. The pin goes low in short pulses around each peak of the mains half-wave, 100 times a second. The firmware counts pulses in windows of 100 ms by interrupt; a look at the pin once a second would miss them |
| GPIO4 | RS485 receive | Pull-up |
| GPIO5 | RS485 driver enable | 10 kΩ pull-down |
| GPIO6 | RS485 transmit | |
| GPIO7 | Relay | Pull-down at the transistor. The pin goes low for 5 ns at power-up (Espressif ESP32-C3 datasheet, table 2-2, p. 18), which is the relay's off state |
| GPIO8 | Free | Pulled up: has to be high to enter the boot loader (p. 13); test pad |
| GPIO9 | "Boot" button to ground | Held during reset, it starts the boot loader (p. 13). In operation it is a free button |
| GPIO10 | Status LED | |
| GPIO18, GPIO19 | USB | |
| GPIO20, GPIO21 | Second serial port on test pads | Boot messages; a second way to program the module |
| EN | "Reset" button to ground | Pull-up and 1 µF (p. 34); the schematic has 47 kΩ, see [`controller-schematic.md`](controller-schematic.md#deviations-from-the-specification), number 13 |

The table covers 15 pins; three stay free. The assignment is a proposal. The schematic stage
checks each pin against the chip's datasheet (levels during power-up, analogue range) and the layout
may swap pins. The USB pins, GPIO8 and GPIO9 are fixed.

Three LEDs: 3.3 V present; status, driven by the module (blinks while Wi-Fi or Home Assistant is
missing); relay switched on, in parallel to the coil.

Two measurements. "24 VAC present" behind the relay, from U5, and the bus voltage behind F3. A low
bus voltage means a tripped F3, a short on the cable or a fault in the supply.

Left out: measuring the transformer's voltage. It would need a second optocoupler circuit across the
barrier. A multimeter at the terminal block does it at commissioning.

Left out: measuring the valve current at the controller. It would tell one open valve from two,
but the monitors on the nodes report each output already, and the measurement would have to cross
the isolation barrier.

## Behaviour (input for the ESPHome configuration)

The configuration is its own step. These points are fixed here because the hardware is built for
them.

| Behaviour | Value | Reason |
|---|---|---|
| Entities | The six valve switches and the offline sensors keep their names. New: a fault message, and a switch per valve that takes it out of service | Home Assistant's automations stay as they are |
| Supervised outputs | Every output with a valve, from a list in the configuration, except those out of service. Outputs without a valve always read 2 and are not checked | [`valve-node-firmware.md`](valve-node-firmware.md#registers) |
| Out of service | The owner takes a valve out of service only after making sure that it cannot water: its wire is disconnected, or it was seen not to water with the relay closed. The switch asks for this confirmation | The monitor cannot tell a broken wire from a shorted triac. A shorted one would water together with every other valve |
| One valve at a time | Opening a valve closes the one that is open, in the controller, whoever asked: Home Assistant, the controller's web page or a schedule | C9 |
| Making safe: after a restart, a fault, an unconfirmed command, a loss of 24 VAC or 12 V | The relay opens and the request is dropped, also the commands still waiting. The controller writes "closed" to both outputs of every node that answers and reads back that they are not driven, also with a welded relay. Only a new command opens a valve | A node keeps its command as long as it is polled, also over a restart of the controller. Nothing starts again by itself, not even when the controller ran on USB meanwhile |
| A silent node | The controller stops asking it for 70 s; then its valves are closed, or it has no power. It then looks for it once a minute. A silent node with a supervised output keeps the relay open | The node's 60 s run from the last request it heard, also if its answers get lost. A shorted triac at a silent node cannot be seen |
| Before the relay closes | Every supervised node answers and reports its outputs not driven. U5 reports no voltage | Nothing is open before 24 VAC is there; a welded relay shows |
| After the relay closed, valve still closed | Half a second later U5 reports 24 VAC, and the monitor of **every** supervised output reads 0. Anything else, or no complete answer within 2 s, opens the relay, and Home Assistant gets the fault and the valve's name | A 2 means a shorted triac, a broken wire, a tripped fuse or no voltage |
| Valve opened | The node confirms, and a monitor reading taken at least 200 ms later is 1. Anything else opens the relay | 1 shows that no voltage is left across the triac. It does not prove that water flows. The node reports no fault in the first 100 ms |
| While a valve is open | U5 and all supervised monitors are read about once a second. Expected are 1 at the open output and 0 at all others. If 3 s pass without a complete correct round, the relay opens, whatever retries are still running | A short on the 24 VAC pair, a triac that fails, a node that restarts or falls silent. The open valve's own monitor reads 1 without 24 VAC too |
| Closing | The valve is told to close; the relay opens one second after the node confirmed, or after two seconds without confirmation | The relay switches no solenoid current in the normal case |
| Run-time limit | In the controller, independent of Home Assistant; the nodes' 120 min stay behind it. Its length is set with the configuration | C9 |
| Bus timing | Response timeout 200 ms, 20 ms between requests, two retries. Nodes that are offline are looked for only while the relay is open | [`bus-protocol.md`](bus-protocol.md#controller), verified on 2026-12-05 |
| Diagnostics | Reads registers 4 to 13 of each node: error counter, monitors, closing reason, reset cause | [`valve-node-firmware.md`](valve-node-firmware.md#open-points) |
| Without Wi-Fi | The controller keeps polling and keeps its rules; what it does with a running valve is decided with the configuration | |

ESPHome's Modbus switches do not do this by themselves. The sequence needs its own component or
script in the configuration, with tests against the node simulator in `firmware/valve-node/sim/`.

## Outline and connectors

The enclosure is designed in its own step, together with the layout, and decides the final
outline. This is the board's input to it. The layout has the two sides the other
way round, 24 VAC on the right, because of the order of the jack's contacts
([`controller-layout.md`](controller-layout.md#where-the-parts-sit)).

```
                      antenna, at the upper edge, no copper under it
            ┌───────────────────────┬─────────┬──────────────────────┐
            │ ○                     │ ESP32-C3│                    ○ │
            │                       └─────────┘                      │
            │                        LEDs   buttons                  │
            │   reservoir        ║                                   │
            │                    ║   3.3 V converter    RS485        │
            │   rectifier   12 V converter              transceiver  │
            │                    ║                                   │
            │   F1 F2          relay         bus protection          │
            │ ○                optocoupler      F3                 ○ │
            └──┬────────┬────────┬─────────┬──────┬──────────────┬───┘
               │ 24 VAC │        │  USB-C  │      │   bus RJ45   │
               └────────┘        └─────────┘      └──────────────┘
                two wires        service             bus cable
              from the transformer                  to the first box
```

| Item | Proposal |
|---|---|
| Board | About 100 × 70 mm, two layers, 1.6 mm, parts on top |
| Mounting | Four holes for M3 in the corners |
| 24 VAC input | Spring terminal block with push buttons, 2 poles, 5.08 mm, the two-pole version of the node's valve terminal: 250 V, 15 A, wires 22 to 14 AWG or 1.5 mm², −40 to 105 °C (Kefa drawing KF142R-5.08 rev A) |
| Bus | One RJ45 jack, the node's type, pins as in [`valve-node-spec.md`](valve-node-spec.md#bus-rj45) |
| Spare pair | Ends at the jack. Two open solder jumpers can connect it in parallel to the 24 VAC pair, as on the nodes |
| USB | USB-C socket between the two, for programming and for the log |
| Height | 16 mm above the board at the relay, 12 mm at the converter; 3 mm below for the through-hole pins |
| Enclosure | Printed in PETG: a base screwed to the wall and a lid. All three connectors on the lower edge, cables leaving downwards. No seals. Windows for the LEDs in the lid. A clamp for the two 24 VAC wires and one for the bus cable, so that no pull reaches the terminal or the jack's latch |

Why all connectors on one edge and the antenna on the opposite one. Cables hang down from a box on
a wall, and whatever drips follows them away from the board. The antenna then points up and away
from the cables, the relay and the converters.

The bus cable in the shed ends on screw terminals today. It gets an RJ45 plug for solid wire,
crimped in the same colour order as at the nodes. If the cable is too short to reach the box, a
coupler and a patch cable bridge the rest; both are dry here.

The enclosure step shows, as for the node: where each cable enters, that it has room to bend to
its connector, that the bus plug can be pulled with the board in place, and that the buttons and
the USB socket can be reached. It needs from the owner: where the box hangs, how much room there
is, and how far the transformer and the end of the bus cable are from it.

Heat. Most of the 1.9 W goes to the nodes or into the radio and the relay; the board turns 1 to 2 W
into heat. A closed PETG box of this size warms by about 10 K with that, an estimate that the
bring-up checks. Without slots it keeps dust and insects out.

## Layout rules

These rules go into the layout script before routing.

| Rule | Value |
|---|---|
| Net class "AC": 24 VAC input, rectifier, reservoir, converter input, both fuses, relay contacts, jack contacts 1 and 2, the LED side of U5; also jack contacts 4 and 5 and their solder jumpers | Track width 0.8 mm, 0.6 mm clearance inside the class |
| Exception inside the class | At the jack, spare wire 2 passes contact 1 at 0.35 mm, and the open jumpers have 0.3 mm ([`controller-layout.md`](controller-layout.md#exceptions)) |
| Clearance between class "AC" and every other net | 3.0 mm, as on the node. Exceptions: at the jack the pin spacing sets it, and under U1 its pins |
| Isolation gap | No copper on either layer under U1, U5 and the relay between their two sides, and none in a 3 mm strip along the boundary |
| Net class "bus power": 12 V to the jack, ground return | Track width 0.8 mm |
| Protection first | Each TVS sits at its connector, before any other part on that net, with a short and wide connection to its return |
| Converter U2 | The loop of input capacitor, U2 and its ground return as small as the parts allow, on one layer, as the datasheet's layout example shows; the switch node away from the antenna and from the bus pair |
| Antenna | Module at the upper board edge; no copper on either layer under the antenna and beside it |
| Ground | One zone on the bottom layer, on the logic side only, cut under the antenna |
| Marks | Pin 1 or polarity on the silkscreen for the module, every IC, the rectifier, the capacitors of the reservoir, every diode and LED, the converter module, the optocoupler, the relay and the USB socket |

The spare pair counts as 24 VAC, because its jumpers can connect it to that pair. It then cannot
carry the RS485 branch that [`bus-protocol.md`](bus-protocol.md#cable) reserves it for.

## Part selection

LCSC number, JLCPCB class, stock and unit price at the lowest quantity tier, read on 2026-12-16; for F1
and F2 on 2026-12-18.

| Ref | Part | Qty | LCSC | Class | Stock | Price |
|---|---|---|---|---|---|---|
| U1 | URB4812S-6WR3 (YLPTEC), isolated 12 V converter, SIP-8, through-hole | 1 | C18212315 | extended | 272 | $6.11 |
| U2 | TPS62933DRLR, 30 V converter, SOT-583 | 1 | C3200405 | extended | 13,508 | $0.47 |
| U3 | ESP32-C3-MINI-1-H4X, Wi-Fi module | 1 | C41349510 | extended | 4,396 | $3.11 |
| U4 | THVD2410DR, RS485 transceiver, SOIC-8; since 2026-12-17 [another package](controller-schematic.md#deviations-from-the-specification) | 1 | C1849398 | extended | 3,035 | $0.85 |
| U5 | LTV-814S-TA1, AC optocoupler | 1 | C125118 | extended | 24,290 | $0.14 |
| U6 | USBLC6-2SC6, USB protection, SOT-23-6 | 1 | C7519 | extended | 26,250 | $0.16 |
| K1 | HF115F/012-2ZS4, relay, through-hole | 1 | C163534 | extended | 15,111 | $2.85 |
| BR1 | MB10S, bridge rectifier | 1 | C2488 | basic | 269,614 | $0.03 |
| C1 to C4 | VZH101M2ATR-1313, 100 µF 100 V | 4 | C249841 | extended | 1,961 | $0.54 |
| D1, D2 | SMBJ48CA (Littelfuse) | 2 | C151264 | extended | 3,483 | $0.16 |
| D5 | SMBJ15A (Littelfuse) | 1 | C83846 | extended | 44,765 | $0.13 |
| D6 | PSM712-LF-T7 (ProTek) | 1 | C32677 | basic | 119,784 | $0.33 |
| D3, D4, D7 | SS14, Schottky diode | 3 | C2480 | basic | 1,970,677 | $0.02 |
| F1 | 0443001.DR (Littelfuse), 1 A slow-blow, 250 V AC; since 2026-12-18 | 1 | C95352 | extended | 1,611 | $0.96 |
| F2 | RXEF075 (Littelfuse), resettable, 72 V AC, through-hole; since 2026-12-18 | 1 | C469015 | extended | 3,027 | $0.30 |
| F3 | mSMD020-60V | 1 | C70108 | extended | 52,764 | $0.05 |
| J1 | KF142R-5.08-2P, spring terminal, through-hole | 1 | C475144 | extended | 32,759 | $0.16 |
| J2 | RJHSE-5080, RJ45 jack, through-hole | 1 | C599441 | extended | 5,882 | $0.94 |
| J3 | TYPE-C-31-M-12, USB-C socket, 16 contacts | 1 | C165948 | extended | 174,918 | $0.19 |
| SW1, SW2 | TS-1187A-B-A-B, push button | 2 | C318884 | basic | 442,551 | $0.02 |
| LED | Green 0603, the node's type | 3 | C2986048 | extended | 25,425 | $0.02 |

The inductor of U2, the relay's transistor and its diode, resistors and the remaining capacitors are
JLCPCB basic parts or are fixed with the bill of materials. Parts for one board come to about $21.
Seventeen part types are "extended", for which JLCPCB charges a set-up fee per type and order; the
estimate before the order has the exact amount. One controller is needed; how many boards are
assembled is decided with that estimate.

Stock to watch: 272 of the converter module. Second choices: the same type from EVISUN (C52192004,
111 in stock, 1600 V isolation; its pins have to be compared with the datasheet first); the Molex
jack named in the valve node's specification.

Not verified from a datasheet: the USB socket and the push buttons, which carry no rating a
design decision depends on. The forward voltage of the rectifier is from the JLCPCB listing (1.1 V).

## Deviations from the baseline

| Baseline | This specification | Reason |
|---|---|---|
| Powered only from the 24 VAC transformer | Kept, with a new transformer of 40 VA | 8 VA is less than one valve at switch-on |
| Rectifier and step-down converter to 12 V | Rectifier and isolated converter module to 12 V | A 24 VAC wire that touches a bus wire destroys nothing (decision 2) |
| RS485 transceiver and bias resistors | Kept, without a terminator. The valve node's pages had announced a 120 Ω terminator at the controller | At 9600 baud the cable needs none, and it costs each answering node 35 mA (owner, 2026-12-07) |
| Bus connector not stated | RJ45 jack | As the nodes; one plug, one colour order, a cable tester checks it |
| No switch in the 24 VAC path | Relay in both wires | Decision 3 |
| Programming not stated | USB-C socket on the chip's own USB | No adapter, no extra chip |
| Not stated | Detection of 24 VAC behind the relay, measurement of the bus voltage, three LEDs, two buttons | Bring-up and diagnosis |

Everything else follows the baseline: ESP32 module, rectification, converters to 12 V and to 3.3 V,
protection at the bus output, a simple printed enclosure, the one-valve rule in ESPHome.

## Answers to the existing system

What [`existing-system.md`](existing-system.md), [`bus-protocol.md`](bus-protocol.md) and the valve
node's pages left to the controller.

| Point | Answer |
|---|---|
| 8 VA transformer | A 40 VA safety transformer; the sum of all loads is about 20 VA at most |
| Transformer open-circuit voltage unknown | Required: at most 30 V. The checked type has 27.5 V |
| Transformer voltage with one valve open | Measured with a multimeter at commissioning |
| The 24 VAC supply must not deliver more than 30 A into a short at a node, and a larger transformer gets a fuse at the controller | At most 13 A RMS on the board. At a node at most 15 A peak, confirmed by a measurement at the nearest node; see [Transformer](#transformer) |
| USB supply and step-up converter for 12 V | One converter from the rectified 24 VAC; 10.7 to 12.1 V at the jack at 0.07 A |
| Termination and bias on the bus | No terminator; 2 × 1 kΩ bias on the board, idle level about 3 V. The measurement at commissioning and the resistors on the old module's perfboard ([`existing-system.md`](existing-system.md#bias-at-the-controller)) end with the old controller |
| Is R0 bridged on the controller's RS485 module? | The module goes |
| RS485 polarity | Fixed by the jack: brown is A |
| RS485 module with automatic direction switching, driving one level only | A transceiver that drives both levels, switched by the module |
| One-valve rule not enforced | Enforced in the controller, for every way a valve can be opened. Every connected output is checked before and during watering |
| ESPHome's own web page switches every valve | It goes through the same rule |
| Maximum run time only in Home Assistant | A limit in the controller; the nodes' 120 min behind it |
| A lost "off": the script opens the next valve without checking that the last one closed | The controller opens the relay when a node does not confirm, and reads the monitors |
| Response timeout, retries, request spacing | The values found on 2026-12-05 go into the new configuration |
| The new registers are not read by the controller | Read as diagnostics |
| Bus down, receive LED lit permanently | The controller's driver is off unless it sends; pull-down on the enable pin. The status of each node is in Home Assistant |
| ESP8266 | ESP32-C3; the entities keep their names |

## What the review changed

Codex reviewed the page on 2026-12-16 against the datasheets, the valve node's pages and its
firmware, and recommended not to sign it off as it was. It then reviewed the reworked page a second
time. Its findings were checked one by one; this table has both rounds.

| Finding | Result |
|---|---|
| A contact between a 24 VAC wire and a bus wire burns the TVS diodes | Right. The supply is isolated now (decision 2) |
| A shorted triac at one valve waters together with the requested one, and the check does not see it | Right. All connected outputs are checked before and during watering |
| The coil of the 13 V converter saturates at the converter's current limit | Right. The converter module replaced both |
| 30 A is the triac's limit for one cycle only, the 13 A were RMS, not peak, and all of it rests on estimates | Right. C6 uses the triac's curve now, and the loop's resistance is measured before the transformer feeds the cable |
| The reservoir is too small with aged capacitors and the full load | Right. 400 µF instead of 200 µF |
| The fuses do not trip in a fixed order, and some only after a while | Right. The fault tables say so now |
| A silent node that still hears requests keeps its valve open, and so does a node whose controller restarted | Right. The controller stops asking a silent node for 70 s, and writes "closed" to all others after every fault and restart |
| The relay's coil ran above its rated voltage | Right. The rail is 12 V now, not 13 V |
| The checked transformer is rated to 35 °C only | Was an open point; now a requirement |
| A hardware timer should switch the relay off when the module hangs | Not adopted. The nodes close their valves after 60 s, and the module's watchdog restarts it |
| The 12 V output should have an electronic current limit | Not adopted. The module limits its current, and without 12 V all valves are closed |
| The second stage needs protection against a failed converter | Not adopted. Listed under [One failed part](#one-failed-part) |
| Surge tests with a defined level | Not adopted. C7 says that none is planned |

## Open points

| Point | Needed for | Who, when |
|---|---|---|
| Where the box hangs, the room there | Enclosure | Answered on 2026-12-17: on the wall, cables downwards, enough room ([`controller-enclosure.md`](controller-enclosure.md)) |
| Distance to the transformer and to the end of the bus cable | Installation | Owner, before the box is screwed on |
| Room on the DIN rail: the checked transformer is 70 mm wide | Transformer | Owner, before buying |
| Temperature around the transformer in summer; the checked type is rated to 35 °C | Transformer choice | Owner, before buying |
| Resistance of the loop to the nearest node, at least 3.1 Ω, and whether the spare pair is connected in parallel | Short-circuit current at the node | Owner, multimeter and a load resistor, before the new transformer feeds the cable |
| At least 8.3 V at the farthest node with a valve open and the node answering | Bus voltage | Commissioning. If it is less, F3 becomes the next size with less resistance |
| Recovery after a short on the 12 V pair, near and far; start with six empty nodes | 12 V output | Bring-up |
| Does the transformer's protector reset by itself? | Transformer choice | Owner, from the manufacturer, before buying |
| No-load voltage of the transformer actually bought | TVS diodes on the 24 VAC pair, here and on the nodes | Owner, multimeter, before it is connected; at most 30 V |
| Does a valve close to the controller tolerate 29 V at high mains voltage? Hunter publishes no limit | Transformer choice | First watering with the new transformer: voltage at the nearest and the farthest valve, whether both open at once, solenoid temperature after 30 min |
| Wi-Fi reception inside the printed box at its place | Antenna | Bring-up; the fallback is the module variant with an antenna socket |
| Efficiency of the converters, the Wi-Fi module's average current, temperature in the closed box | Power budget | Bring-up |
| Signal at both ends of the unterminated cable | RS485 | Bring-up, with an oscilloscope |
| Time until the watchdog restarts a hung module with the real firmware | Relay | Bring-up |
| What a running valve does when Wi-Fi fails | Configuration | Owner, with the configuration |
| JLCPCB class and stock of every part | Order | Before the order |

## Sources

| Document | Used for |
|---|---|
| Espressif, *ESP32-C3-MINI-1, ESP32-C3-MINI-1U Datasheet*, version 2.3 | Variants (p. 3), pins (p. 11), boot modes (p. 13), supply (p. 21), current (p. 22), reset circuit (p. 34) |
| Espressif, *ESP32-C3 Series Datasheet* | Levels at power-up (table 2-2, p. 18), analogue input range (p. 57) |
| YLPTEC, *URB_S-6WR3 series, 6 W isolated DC-DC converter* | Input, output, protection, isolation (p. 1 and 2), derating (p. 3), recommended circuit (p. 4), pins (p. 5) |
| Texas Instruments, *TPS62933, TPS62932*, SLUSEA4D, revised August 2022 | Features (p. 1), ratings (p. 5) |
| Texas Instruments, *THVD2410, THVD2450*, SLLSF20B, revised October 2021 | Ratings and operating conditions (p. 4 and 5), electrical characteristics (p. 6) |
| Hongfa, *HF115F Miniature High Power Relay*, 2023 Rev. 2.01 | Contact, coil and insulation data (p. 1), ordering code (p. 3) |
| MDD, *MB1S thru MB10S*, Rev. 2024A2 | Ratings (p. 1) |
| MDD, *SS12 thru SS120*, Rev. 2025A5 | Ratings (p. 1) |
| Lelon, *VZH series, SMD aluminum electrolytic capacitors* | Specifications (p. 1), ripple current table (p. 3) |
| Littelfuse, *SMBJ series* | Electrical characteristics table (p. 2) |
| ProTek Devices, *PSM712*, 05094.R8 | Electrical characteristics (p. 2) |
| Littelfuse, *443 Series Fuse*, revised 2016-06-23 | Ratings, cold resistance, melting I²t (p. 1), re-rating over temperature, average time-current curve (p. 2), land pattern (p. 3) |
| Littelfuse, *PolySwitch Resettable PPTCs, Radial Leaded, RXEF Series*, 2018 | Electrical characteristics (p. 2), time-to-trip curve J (p. 2), hold current over temperature (p. 3), dimensions (p. 5) |
| Techfuse, *mSMD020-60V* specification sheet | Electrical characteristics and hold current over temperature (p. 2) |
| Lite-On, *LTV-8x4 series*, Rev. J | Optocoupler, as cited in the valve node's specification |
| STMicroelectronics, *T4 series*, DocID7699 Rev 9 | Surge current of the node's triac over the number of cycles (figure 6, p. 4) |
| Cixi Kefa, drawing *KF142R-5.08*, rev A | Ratings, wire range, dimensions |
| Amphenol, *Modular Jack, RJHSE Series* | Electrical performance (p. 1), as cited in the valve node's specification |
| Hager, product datasheet *ST314, Safety transformer 40VA 230V/12-24V*, 2026-06-10, and Hager's specification text for the ST314 | Rated power, protection, temperature range, insulation voltage; no-load voltage |
| Siemens, datasheet *4AC3740-1*, 2020-11-29 | Second transformer type, not checked for no-load voltage |
| Block, datasheet *ACT series* | DIN-rail transformers rated to 40 °C |
| JLCPCB parts catalogue, 2026-12-16 | Stock, class, price |
