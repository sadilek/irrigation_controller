# Controller: specification

What the controller board has to do, how it is built and why. This is the first of three hold
points for the board. The schematic does not start before the owner signed this page off.

Status: written on 2026-12-06, waiting for the owner's sign-off. On 2026-12-07 the owner dropped
the 120 Ω terminator the first version had; see [RS485](#rs485).

The controller sits in a dry shed at the near end of the buried cable. It replaces the D1 Mini, the
USB supply, the step-up converter and the RS485 module described in
[`existing-system.md`](existing-system.md#controller), and the 8 VA transformer next to them. The
cable, the valve nodes on it and the registers they offer stay as they are
([`bus-protocol.md`](bus-protocol.md), [`valve-node-spec.md`](valve-node-spec.md),
[`valve-node-firmware.md`](valve-node-firmware.md)).
[Answers to the existing system](#answers-to-the-existing-system) lists what those pages left to
the controller, with what this board does about each point.

Every rating below is read from the datasheet named in [Sources](#sources) and cited with page or
table. Stock, class and price are from the JLCPCB parts catalogue on 2026-12-06 and have to be
checked again before an order.

## Decisions the owner is asked to make

Signing this page off accepts these six points. Each one is explained in the section named.

1. **A new transformer, 24 V and 40 VA.** The 8 VA transformer cannot feed a valve and the
   controller. The replacement is a short-circuit-proof safety transformer for the DIN rail, bought
   by the owner; the Hager ST314 is the example checked here. See [Transformer](#transformer).
2. **The logic ground is tied to the 24 VAC pair at the controller.** The baseline feeds the logic
   from the valve transformer through a rectifier, and a rectifier is a connection. The valve
   nodes keep their isolation; the tie exists once, here. See
   [One supply, one tie](#one-supply-one-tie).
3. **A relay takes 24 VAC off the cable while no valve is open.** This is an addition to the
   baseline. A valve whose triac has failed short then closes when the controller says so, the
   cable carries no 24 VAC outside watering, and two valves cannot run because one node
   misbehaves. See [24 VAC output](#24-vac-output).
4. **The bus leaves through one RJ45 jack**, wired like the jacks of the valve nodes. The cable's
   end in the shed, on screw terminals today, gets a plug. The bias is fixed on the board, without
   jumpers; the bus has no terminator. See [RS485](#rs485) and [Outline and connectors](#outline-and-connectors).
5. **ESP32-C3 module, programmed through a USB-C socket on the board.** The chip has USB built
   in, so the board needs no USB serial chip and no adapter. See
   [Module and pin assignment](#module-and-pin-assignment).
6. **A printed box on the wall, open to the air, cables leaving downwards.** The owner states
   where it hangs and how much room there is before the enclosure is designed. See
   [Outline and connectors](#outline-and-connectors).

## Requirements

| # | Requirement | Source |
|---|---|---|
| C1 | Speaks Modbus RTU at 9600 baud, 8N1, to the valve nodes; offers Home Assistant the same six switches under the same names as today | [`bus-protocol.md`](bus-protocol.md), [`existing-system.md`](existing-system.md#controller) |
| C2 | Powered from the 24 VAC transformer alone: no USB supply, no step-up converter | Baseline |
| C3 | Feeds the 12 V pair for six nodes with one valve open, with a margin of two | Baseline, [`valve-node-spec.md`](valve-node-spec.md#current-budget-on-the-12-v-pair) |
| C4 | Passes 24 VAC to the cable for one valve: 0.37 A at switch-on, 0.21 A holding | [`existing-system.md`](existing-system.md#valves) |
| C5 | Biases the bus; the nodes do not, and nothing terminates it | [`valve-node-spec.md`](valve-node-spec.md#rs485) |
| C6 | Limits the current the 24 VAC supply can deliver into a short at a node to less than 30 A, the triac's surge rating | [`valve-node-spec.md`](valve-node-spec.md#faults-on-the-24-vac-side) |
| C7 | Survives induced surges on the buried cable without a part that wears out | Plan |
| C8 | A short on the cable, on any pair, damages nothing and ends by itself when the short is removed | Bus fault of 2026-11 |
| C9 | Never more than one valve open; no valve stays open because Home Assistant, the Wi-Fi link or a node failed | [`existing-system.md`](existing-system.md#one-valve-rule-in-home-assistant) |
| C10 | Assembled completely by JLCPCB, two layers, nothing soldered by hand | `CLAUDE.md` |
| C11 | Works from −20 to +50 °C in the shed, up to 60 °C inside its box | Shed without heating |

Not required, and not claimed: surviving a direct lightning strike, working outdoors or in a damp
room, and running the valves without the transformer.

## Block diagram

```
 transformer            J1                                                     J2 bus jack
 230 V / 24 V 40 VA   terminal                                                 ┌──────────┐
 ┌──────────┐                           valve branch                           │          │
 │        a ├──●──┬──────┬───── fuse F2 ──── relay K1, pole 1 ────────┬────────┤ 24 VAC a │
 │        b ├──●──┼──┬───┼────────────────── relay K1, pole 2 ──────┬─┼────────┤ 24 VAC b │
 └──────────┘     │  │   │                        ▲                 TVS D2     │          │
               TVS D1    │ electronics branch     │ coil                       │          │
                  │  │  fuse F1                   │                            │          │
                  └──┘   │                        │                            │          │
                     rectifier, 200 µF            │                            │          │
                     22 to 45 V                   │                            │          │
                         │                        │                            │          │
                  ┌──────┴──────┐                 │                            │          │
                  │ converter 1 ├── 13 V ─┬───────┘                            │          │
                  └─────────────┘         ├── diode D3 ── fuse F3 ───┬─────────┤ +12 V    │
                                          │                        TVS D5      │          │
                  ┌─────────────┐         │                          │         │          │
   USB-C, 5 V ───►│ converter 2 │◄────────┘         GND ─────────────┴─────────┤ GND      │
                  └──────┬──────┘                                              │          │
                         │ 3.3 V                     1 kΩ to 3.3 V             │          │
                  ┌──────┴──────┐     ┌─────────────┐   │                      │          │
   USB-C data ────┤ ESP32-C3    ├─────┤ RS485       ├───┴──┬───────────────────┤ A        │
   2 buttons ─────┤ module      │     │ transceiver ├───┬──┼───────────────────┤ B        │
   3 LEDs ────────┤ Wi-Fi       │     └─────────────┘   │  TVS D6              │          │
   2 voltages ────┤             │                    1 kΩ to GND               │ spare ×2 │
                  └─────────────┘                                              └──────────┘
```

Reference letters are this page's; the schematic numbers the parts itself.

## Power

### Transformer

The transformer is the one part of the controller that is not on the board. It sits on the DIN
rail where the 8 VA one sits today and is bought by the owner. What it has to deliver:

| Load | Typical | Largest |
|---|---|---|
| One valve | 5.0 VA holding | 8.9 VA at switch-on |
| Monitors and snubbers of six valves | 0.2 VA | 0.2 VA |
| Controller, see [Power budget](#power-budget) | about 4 VA | about 9 VA |
| **Sum** | **about 9 VA** | **about 18 VA** |
| A second valve open by a fault | | + 5 VA |
| The 24 VAC pair shorted at the far end of 100 m of cable: 24 V into 26 Ω | | 22 VA, for as long as the short lasts |

A rectifier with a capacitor draws its current in short pulses, so the controller loads the
transformer with more volt-amperes than it uses watts; the table counts 1.8 VA per watt, an
estimate. Valve figures are from [`existing-system.md`](existing-system.md#valves), the cable's
26 Ω from [the same page](existing-system.md#cable).

Requirements for the transformer:

| Requirement | Value | Why |
|---|---|---|
| Kind | Safety isolating transformer, 230 V to 24 V, 50 Hz, for continuous load, DIN rail | A bell transformer is built for short loads. The isolation between mains and secondary is the only barrier between the mains and the whole buried cable |
| Rated power | 40 VA; at least 25 VA, at most 63 VA | 40 VA carries the largest case and the shorted cable at the same time, without its protection switching the controller off. More power raises the short-circuit current for no gain |
| Protection | Short-circuit proof by a built-in thermal protector that resets itself | The board's fuses protect the board and the cable, not the transformer |
| No-load voltage | At most 30 V at 230 V mains | The TVS diodes on the 24 VAC pair, here and on every node, stand off 48 V peak, which is 33.9 V RMS ([`valve-node-spec.md`](valve-node-spec.md#protection-concept)). 30 V at 230 V becomes 33 V at mains 10 % high |
| Secondary | Not connected to protective earth | See [What the cable does to the controller](#what-the-cable-does-to-the-controller) |

Checked example: Hager ST314. 40 VA, secondary 12 or 24 V, no-load voltage 27.5 V on the 24 V
winding, a thermal switch in the primary against short circuit and overload, 4 modules (70 mm)
wide, rated for −20 to 35 °C around it (Hager, product datasheet ST314 and specification text
ST314). 27.5 V becomes 30.3 V at mains 10 % high, below the 33.9 V limit. Its 35 °C limit is
below what a shed reaches in summer; the transformer then runs at a quarter of its rating, and its
thermal protector switches it off if it still gets too hot. Not checked: the ABB TS 40/12-24 C and the Siemens 4AC3740-1
(40 VA, short-circuit proof with a PTC; Siemens datasheet 4AC3740-1), for which no no-load voltage
was found.

Two figures follow from the example's voltages and are estimates, not datasheet values. Between
no load and 1.67 A the voltage falls by 3.5 V, so the transformer behaves like 2.1 Ω in series:
at the 9 VA this system draws it delivers about 26.7 V. Into a short at its terminals it delivers
about 27.5 V / 2.1 Ω = 13 A. That answers requirement C6. 13 A is less than half the
triac's 30 A, before the cable's resistance and the fuses are counted.

What it means for the valves. The old transformer was loaded beyond its 8 VA whenever a valve
switched on. The new one stays near its no-load voltage, so a far valve sees about 3 V more than
the nominal 24 V minus the cable's drop. At mains 10 % high a valve close to the controller sees
up to 29 V; Hunter publishes no upper limit ([Open points](#open-points)).

The mains side of the transformer is house wiring and not part of this project.

### One supply, one tie

A bridge rectifier (BR1) charges a reservoir of 200 µF (C1, C2); two step-down converters make
13 V for the bus and the relay, and from it 3.3 V for the logic.

The valve node keeps the 24 VAC pair and the 12 V pair apart, and only optocouplers cross
([`valve-node-spec.md`](valve-node-spec.md#isolation-between-24-vac-and-logic)). The controller
cannot do the same and follow the baseline. Feeding the logic from the valve transformer through
a rectifier connects the two. Whenever the rectifier conducts, the logic ground is one diode drop
below one 24 VAC wire and the reservoir's voltage below the other. Seen from the logic ground,
each 24 VAC wire swings between about −1 V and +45 V at 50 Hz, with a mean of about +17 V.

Why that is acceptable, against the three reasons the node gives for its isolation:

- Valve current in the ground wire. It needs a second connection between the pairs, at a node.
  There is none. The tie is at the controller only, so valve current flows out on one 24 VAC wire
  and back on the other.
- A surge between the pairs. A surge is induced into the whole cable alike. With the pairs tied
  at one end, the voltage between them at the other end is what the pairs pick up differently,
  which is little; a node's barrier withstands 5000 V. Without any tie the two systems would float
  against each other, and nothing would define the voltage across that barrier.
- A fault on the 24 VAC side reaching the bus. This is what the tie costs. If water joins a
  24 VAC wire to a bus wire in a valve box, current now flows, with a DC part, driven by up to 45 V
  through whatever the water conducts. Nothing on the bus is damaged by it. The
  transceivers withstand 70 V, and the node's jacks and the cable carry the same voltage between
  neighbouring contacts already. The bus can stop working while the leak lasts. A leak of less
  than about 14 kΩ onto wire B lifts it by more than the idle level of 3 V
  ([RS485](#rs485)). The relay of decision 3 limits all of this to the hours a valve is open.

In the jack the 24 VAC contacts lie next to the +12 V contact, as on the node. Between them are
at most 45 V; the jack is rated 125 V AC and tested with 1000 V AC between contacts (Amphenol
RJHSE series datasheet, p. 1).

The alternative is a second, isolated supply for logic and bus: a DC converter module with its
own transformer, for about $8 and a larger board. It would make a single fault between the pairs
harmless. It is not proposed, because the faults it covers need water inside a sealed node, and the
relay keeps the pairs apart for most of the year anyway. Half-wave rectification, which would put one 24 VAC wire on
ground without a DC offset on the other, loads the transformer with direct current and is not
proposed either.

### Rectifier, reservoir and the voltage they see

| Part | Choice | What the datasheet says | Why |
|---|---|---|---|
| D1 | SMBJ48CA across the 24 VAC input | Stand-off 48 V, breakdown from 53.3 V, clamps at 77.4 V with 7.8 A, 600 W for 10/1000 µs (Littelfuse SMBJ series, p. 2) | The same part as on every node, so the pair has one clamp level along its whole length. It also stops what comes through the transformer from the mains |
| F1 | BSMD2920-075-60V, resettable, 2920 | Holds 0.75 A at 25 °C and 0.50 A at 60 °C, trips at 1.5 A, 60 V, 40 A, trips within 0.3 s at 8 A, 0.1 to 1.0 Ω (BHFUSE BSMD2920 series, p. 1 and 5) | A shorted rectifier, capacitor or converter takes the electronics off the transformer and leaves the board unburnt. The electronics draw at most 0.39 A RMS |
| BR1 | MB10S bridge rectifier | 1 A average, 1000 V, 35 A surge for 8.3 ms, 85 K/W (MDD MB1S thru MB10S, p. 1) | Carries 0.2 A at most. The reservoir charges through the transformer and F1, at least 2.2 Ω: 20 A at worst, for half a millisecond |
| C1, C2 | 2 × 100 µF, 100 V, aluminium electrolytic, 12.5 × 13.5 mm | 450 mA ripple each at 100 kHz and 105 °C, times 0.7 at 120 Hz; 5000 h at 105 °C; −55 to 105 °C (Lelon VZH series, p. 1 and 3) | At the largest load the voltage falls 7 V between two peaks. Ripple current is 0.4 A at most, against 0.63 A allowed for the pair |

The reservoir's voltage, with a transformer inside the requirements above:

| Case | Voltage |
|---|---|
| No load, mains 10 % high, transformer at the allowed 30 V | 45 V |
| The checked transformer, mains at 230 V, typical load | about 35 V |
| Largest load, mains 10 % low, at the bottom of the ripple | about 22 V |
| A surge that D1 clamps | at most 77.4 V |

Everything on this rail is rated 100 V: the capacitors, the first converter and the rectifier. The
clamp level of D1 stays 22 V below them. A converter rated 80 V was available for half the price
(LMR38010: operates up to 80 V, absolute maximum 85 V; TI SNVSC73B, p. 4); it is not chosen,
because a TVS clamps a few volts higher when it is warm, and 77.4 V against 80 V is no margin.

Electrolytic capacitors are excluded on the valve node, which lies in the ground for years
without being looked at. Here the reservoir needs 200 µF at 100 V, which no other kind offers at
this size; the parts are rated 5000 h at 105 °C and will see 60 °C at most.

### Converters

| Part | Choice | What the datasheet says |
|---|---|---|
| U1, to 13 V | LM5017, synchronous step-down converter | Input 7.5 to 100 V, absolute maximum 100 V, 0.6 A, current limit at least 0.7 A, both switches inside, thermal shutdown at 165 °C (TI SNVS783K, p. 1, 4 and 5) |
| U2, to 3.3 V | TPS62933, synchronous step-down converter | Input 3.8 to 30 V, absolute maximum 32 V, 3 A (TI SLUSEA4D, p. 1 and 5) |
| D3, D4 | SS14 Schottky diodes | 40 V, 1 A, at most 0.55 V at 1 A (MDD SS12 thru SS120, p. 1) |

Why 13 V and not 12 V. Between the converter and the jack lie the diode D3 and the fuse F3, which
together drop 0.2 to 1.0 V depending on load and on the fuse's resistance (0.35 to 5 Ω). With 13 V
on the rail the jack carries between 12.0 and 12.8 V, the 12 V the valve node's budget assumes.
The nodes stand off 15 V.

Why two stages. The 3.3 V converter runs from 13 V, where small, cheap parts exist; a second
100 V converter would cost more than the rest of the supply. Its price is that a failure of U1
takes the logic down too.

Why the 3.3 V converter starts at 3.8 V. The USB socket's 5 V reaches it through the diode D4, so
the module can be programmed on a desk without 24 VAC. The bus and the relay stay without power
then, because they hang on the 13 V rail before the diodes.

Inductors, output capacitors and the feedback network are sized at the schematic stage from the
datasheets' equations: about 150 µH at 250 kHz for U1 (TI SNVS783K, p. 16), 6.8 to 10 µH for U2.

### Power budget

On the 13 V rail:

| Consumer | Typical | Largest | Source |
|---|---|---|---|
| Bus: six nodes, one valve open | 64 mA | 200 mA, the hold current of fuse F3 | [`valve-node-spec.md`](valve-node-spec.md#current-budget-on-the-12-v-pair) |
| Relay coil, 360 Ω, while a valve is open | 36 mA | 36 mA | Hongfa HF115F, p. 1 |
| 3.3 V converter, for the module: 84 mA receiving, 350 mA in a transmit burst; transceiver 2.4 mA, LEDs 6 mA | 32 mA | 105 mA | Espressif ESP32-C3-MINI-1 v2.2, table 6-4, p. 22; TI SLLSF20B, 6.7, p. 6 |
| **Sum** | **0.13 A, 1.7 W** | **0.34 A, 4.5 W** | |

The largest case is half of what U1 delivers. From the reservoir that is 2 W typically and 5.2 W
at most; the converters' efficiencies (85 % and 88 %) are assumed until measured. The module's
average current depends on how much it transmits; 100 mA is assumed.

Six nodes with one valve open draw 64 mA, about 70 mA while a node answers. That is a third of
what F3 holds, and more than the margin requirement C3 asks for.

## 24 VAC output

Path: input terminal, fuse F2 in one wire, relay K1 in both wires, TVS D2 across the pair, jack.

| Part | Choice | What the datasheet says |
|---|---|---|
| F2 | BSMD2920-075-60V, as F1 | Holds 0.75 A at 25 °C and 0.50 A at 60 °C, trips at 1.5 A, within 0.3 s at 8 A (BHFUSE, p. 1 and 5) |
| K1 | HF115F/012-2ZS4, two changeover contacts, sealed | Contacts 8 A at 250 V AC; coil 12 V, 360 Ω, about 400 mW, pulls in from 8.4 V, withstands 18 V; 5000 V AC between coil and contacts, 1000 V AC across an open contact; operates within 15 ms, releases within 8 ms; −40 to 85 °C (Hongfa HF115F, 2023 Rev. 2.01, p. 1) |
| D2 | SMBJ48CA across the pair at the jack | As D1 |

### Why a relay

Without it the cable carries 24 VAC all year, and the controller has no way to close a valve
except by asking its node. With it:

- **A shorted triac no longer means a valve that cannot be closed.** A triac fails short, and a
  surge is what makes it fail. The node's monitor reports the fault
  ([`valve-node-firmware.md`](valve-node-firmware.md#registers), value 2), but the valve stayed
  open until someone pulled a plug. Now it is open only while the relay is closed.
- **A node that does not obey is closed anyway.** A node closes its valves 60 s after it lost
  the bus. The controller opens the relay at once.
- **One valve at a time is enforced twice.** The controller's software enforces the rule, and
  the relay is closed only while that software wants exactly one valve open.
- **The cable carries no 24 VAC outside watering**, so none in winter and at night. The tie of
  decision 2 exists only while a valve is open, and a fault between the pairs can do harm
  during the hours of watering only.

What it costs:

- $2.86, the largest part on the board after the module, and 36 mA while a valve is open.
- With the relay open, every node's monitor reads "no voltage" (value 2). The monitors mean
  something only while the relay is closed. The controller closes it, waits, and reads the
  monitors before it opens a valve. A broken valve wire then shows before watering starts, as
  the valve node intends.
- A relay can fail. Contacts that stay closed leave today's state. Contacts that do not close
  show at once, because the monitors keep reading "no voltage".

Why a relay and not a triac. A relay opens both wires and leaves the pair connected to nothing; a
triac leaks through its snubber and drops about a volt.
In normal operation the relay switches without current, because the node's triac closes after
it and opens before it. If the controller restarts while a valve is open, the relay breaks 0.3 A of
solenoid current; the TVS diodes across the pair take the solenoid's energy, about 16 mJ
(estimated from the holding current as 0.36 H at 0.3 A peak), against the 600 W they stand for
a millisecond.

Why two poles. One pole would stop the valve current just as well. The second one takes the other
wire off the rectifier's tie, so the pair on the cable has no voltage against the bus wires
either.

Why this relay. A sealed power relay with 8 A contacts carries a shorted cable until F2 trips
without welding. Its contacts are silver alloy, not gold. Such contacts need some current to stay
clean, and 0.2 A at 24 V is enough. The coil is driven from the 13 V rail by a transistor with a
pull-down, so the relay is open during reset, programming and a crash of the module.

### Faults on the 24 VAC side

| Fault | What happens |
|---|---|
| Valve wire or solenoid shorted at a node | The node's fuse (0.5 A hold, 1.0 A trip) trips before F2 and the other nodes keep their supply, as the valve node's requirement R10 asks. F2 holds 0.75 A and trips at 1.5 A, so between 1.0 and 1.5 A only the node's fuse acts; above, the smaller one is faster |
| The 24 VAC pair shorted close to the controller | Up to 13 A flow until F2 trips, within 0.3 s. The jack's contacts are rated 1.5 A (Amphenol, p. 1) and carry it for that time. The transformer's voltage collapses meanwhile and the controller may restart once; a restart opens the relay |
| The pair shorted far away | The cable limits the current, to 0.9 A at 100 m. That lies between what F2 holds and what trips it: F2 trips after a while when it is warm, or not at all. Until then the transformer carries it (22 VA) and the cable turns 21 W into heat over its whole length. Voltage is missing at the short and beyond it; nodes closer to the controller still get part of it. The monitors of closed valves at and beyond the short read "no voltage", and the controller opens the relay ([Behaviour](#behaviour-input-for-the-esphome-configuration)). If no monitor shows it, the short ends with the valve's run time |
| The wires between transformer and board shorted | No fuse on the board sees this current. The transformer's thermal protector acts, and the controller is off until the short is removed |
| TVS D2 fails short | F2 trips; the controller keeps running |
| TVS D1 fails short | The transformer's thermal protector acts; the controller is off until D1 is replaced |

## 12 V bus output

Path: 13 V rail, diode D3, fuse F3, TVS D5 to ground, jack.

| Part | Choice | What the datasheet says | Why |
|---|---|---|---|
| D3 | SS14 | See [Converters](#converters) | A surge on the +12 V wire that D5 clamps at 24.4 V cannot push current back into the 13 V rail and through it into the 3.3 V converter |
| F3 | mSMD020-60V, the part every node uses as F1 | Holds 0.20 A at 25 °C and 0.14 A at 60 °C, trips at 0.40 A, within 0.02 s at 8 A, 0.35 to 5 Ω (Techfuse mSMD020-60V, p. 2) | A short on the 12 V pair, or a shorted D5, leaves the rail and the logic running. Six nodes draw 0.07 A. More than eight nodes need the next size |
| D5 | SMBJ15A, unidirectional | Stand-off 15 V, breakdown from 16.7 V, clamps at 24.4 V with 24.6 A (Littelfuse SMBJ series, p. 2) | The nodes use the bidirectional type, so that a reversed supply does not short the bus through it. The controller is the supply; a unidirectional part also clamps a negative surge, at one diode drop |

A short on the 12 V pair at the far end of the cable draws 12 V / 26 Ω = 0.46 A, just above
F3's trip current; F3 trips slowly or not at all, and U1 delivers that current without harm. The
nodes are off the bus then and the controller reports them offline. A short close to the
controller trips F3 within milliseconds; the rail may dip and restart the module once.

## RS485

| Part | Choice | What the datasheet says |
|---|---|---|
| U4 | THVD2410DR at 3.3 V, the node's transceiver | Supply 3 to 5.5 V; bus pins withstand ±70 V; at least 1.5 V into 54 Ω over the whole supply range; inputs read 2 V as high; 2.4 mA while listening (TI SLLSF20B, p. 4 to 6) |
| D6 | PSM712-LF-T7 at the jack, the node's TVS | Clamps at 30 V with 30 A (ProTek 05094.R8, p. 2) |
| Termination | None | |
| Bias | 1 kΩ from A to 3.3 V and 1 kΩ from B to ground, fixed | |

The transceiver and its TVS are the node's, for the node's reason. The TVS limits a surge to 30 V
and the bus pins withstand 70 V, so no series resistors are needed
([`valve-node-spec.md`](valve-node-spec.md#rs485)).

Termination. There is none, here or on the nodes. One bit at 9600 baud lasts 104 µs, and a
reflection on 100 m of cable has died out after a few microseconds
([`valve-node-spec.md`](valve-node-spec.md#rs485)). A 120 Ω terminator would cost every node that
answers about 35 mA, and it would pull the idle level down so far that the bias would need a few
hundred ohms and several milliamperes all the time. The first version of this page had one, to
hold the idle bus with a low resistance; the owner dropped it on 2026-12-07 to keep the power for
driving the bus small. The bias below holds the idle level higher without it.

Idle level. The six nodes' receivers and the controller's own load each wire with 13.7 kΩ at
least (96 kΩ each, as counted in the valve node's specification). Wire A then sits at
3.3 V × 13.7 kΩ / (13.7 kΩ + 1 kΩ) = 3.1 V and wire B at ground: about 3 V between A and B, A
positive. The receivers read everything above 0.2 V as idle (TI SLLSF20B, 6.7, p. 6). The bias
costs 0.2 mA.

Why 1 kΩ. A larger value gives nearly the same idle level and less hold. What leaks or couples
onto a wire has to move it by 3 V against 1 kΩ before a receiver reads a wrong level. With
4.7 kΩ, the value on the old modules, a sixth of that current is enough. A smaller value costs drive
current.

Load on a node that answers. Its driver works against the two bias resistors only: about 5 mA
where a terminator took 35 mA. In the valve node's budget
([`valve-node-spec.md`](valve-node-spec.md#current-budget-on-the-12-v-pair)) the case "six nodes,
one valve open, a node answering" falls from 99 mA to about 70 mA, and the far node keeps
10.2 V and not 9.4 V.

Direction. The module switches the driver on for each request and off after its last bit;
ESPHome's Modbus component does that on one pin. The pin has a 10 kΩ pull-down, so the driver is
off during reset, programming and a crash. The receiver enable is tied to the same pin, as on the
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
and the radio. The path to earth is the transformer's insulation between secondary and mains,
4000 V for the checked type (Hager ST314, rated insulation voltage). For that reason the
transformer's secondary is not earthed and the board has no earth terminal.

Two things break the float and are for the bench, not for operation: a computer on the USB socket,
and an oscilloscope. Either puts the logic ground on earth. That harms nothing in the shed, but
neither belongs on the board during a thunderstorm.

What the controller sees are the differences between the wires. Each pair is clamped where it
enters the board:

| Path | Protection | Clamp level | Weakest part behind it |
|---|---|---|---|
| A or B against ground | PSM712 at the jack | 30 V at 30 A | Transceiver bus pins, 70 V |
| +12 V against ground | SMBJ15A at the jack, behind F3 and D3 | 24.4 V at 24.6 A, one diode drop when negative | D3 blocks; the rail does not see it |
| 24 VAC a against b, at the jack | SMBJ48CA, behind the relay | 77.4 V at 7.8 A | Relay contacts, 1000 V AC when open |
| 24 VAC a against b, at the input | SMBJ48CA | 77.4 V at 7.8 A | Rectifier, reservoir and converter, 100 V |
| 24 VAC pair against the bus wires | The rectifier's tie while the relay is closed; the open relay otherwise | | Relay, 1000 V AC across the contacts, 5000 V AC to the coil |
| USB socket | USBLC6-2SC6 at the socket | | Module pins |

A TVS that is overloaded fails short. Behind a fuse it trips the fuse: D2 behind F2, D5 behind
F3. D6 on the bus pair has no fuse; a shorted D6 stops the bus, and it is the first part to look
at when no node answers and the cable is unplugged. All three sit at the jack, before any other
part on their nets.

What this does not cover: a direct or very close strike, as on the node.

### A controller that hangs

- The relay's transistor and the driver enable are pulled to their off state. A module in reset,
  in its boot loader or without firmware holds no valve open and does not hold the bus.
- If the module's firmware hangs with the relay closed, its watchdog restarts it, and a restart
  opens the relay. The nodes close their valves by themselves 60 s after the last request.
- The converters limit their current and switch off when hot (TI SNVS783K, p. 5).

### A wrong plug in the jack

The jack looks like a network socket. A network device plugged into it joins +12 V and ground
through the winding of its transformer, and F3 trips. 24 VAC reaches it only if a valve is
opened at that moment. The jack is labelled, as on the nodes.

## Module and pin assignment

ESP32-C3-MINI-1-H4X: Wi-Fi module with antenna on the board, 4 MB flash, 13.2 × 16.6 mm, −40 to
105 °C, supply 3.0 to 3.6 V with 0.5 A available (Espressif ESP32-C3-MINI-1 v2.2, p. 3 and 21).

Why this module:

- It is the baseline's ESP32 in its smallest form, and it needs little: one serial port, a
  handful of pins, Wi-Fi. A single core is enough for a bus at 9600 baud.
- USB is built into the chip. A USB-C socket, two resistors and a protection part replace the USB
  serial chip of a classic ESP32 board. The first firmware goes in through that socket; the chip's
  boot loader accepts it over USB (p. 13). Later updates go over Wi-Fi.
- The variant matters. The plain N4 and H4 variants are marked "not recommended for new designs";
  the X variants are the recommended ones (p. 3). JLCPCB has 3,030 of the H4X and none of the N4X.

The antenna is on the board, as on the D1 Mini that works at the same place today. A variant
with a socket for an external antenna exists (MINI-1U) and fits the same footprint except for the
antenna area; it would need a bought antenna and is the fallback if reception in the box is poor.

| Pin | Function | Note |
|---|---|---|
| GPIO0 | Reservoir voltage | Analogue input, divider |
| GPIO1 | Bus voltage at the jack, behind F3 | Analogue input, divider |
| GPIO2 | Free | Pulled up, as Espressif recommends for this boot pin (p. 13); test pad |
| GPIO3 | Free | Analogue input; test pad |
| GPIO4 | RS485 receive | Pull-up |
| GPIO5 | RS485 driver enable | 10 kΩ pull-down |
| GPIO6 | RS485 transmit | |
| GPIO7 | Relay | Pull-down at the transistor |
| GPIO8 | Free | Pulled up: has to be high to enter the boot loader (p. 13); test pad |
| GPIO9 | "Boot" button to ground | Held during reset, it starts the boot loader (p. 13). In operation it is a free button |
| GPIO10 | Status LED | |
| GPIO18, GPIO19 | USB | |
| GPIO20, GPIO21 | Second serial port on test pads | Boot messages; a second way to program the module |
| EN | "Reset" button to ground | 10 kΩ pull-up and 1 µF, as the datasheet asks (p. 34) |

The module has 15 pins; four stay free. The assignment is a proposal. The schematic stage checks
each pin against the chip's datasheet (levels during power-up, analogue range) and the layout may
swap pins. The USB pins, GPIO8 and GPIO9 are fixed.

Three LEDs: 3.3 V present; status, driven by the module (blinks while Wi-Fi or Home Assistant is
missing); relay closed, in parallel to the coil.

Two measurements, each two resistors and a capacitor. The reservoir voltage shows that 24 VAC is
there and how far the transformer sags when a valve opens, which closes an open point of
[`existing-system.md`](existing-system.md#open-points) without a multimeter. The bus voltage
behind F3 shows a tripped fuse.

Left out: measuring the valve current at the controller. It would tell one open valve from two,
but the monitors on the nodes report each output already, and a current measurement on a wire
that swings against ground needs an amplifier of its own.

## Behaviour (input for the ESPHome configuration)

The configuration is its own step. These points are fixed here because the hardware is built for
them.

| Behaviour | Value | Reason |
|---|---|---|
| Entities | The six valve switches and the offline sensors keep their names | Home Assistant's automations stay as they are |
| One valve at a time | Opening a valve closes the one that is open, in the controller, whoever asked: Home Assistant, the controller's web page or a schedule | C9 |
| Relay | Closed only while one valve is to be open. It closes about half a second before the node is told to open, and opens a second after the node reports its valve closed | The relay switches without current; the node's monitor needs 100 ms to see the voltage |
| Check before opening | With the relay closed and the valve still closed, the output's monitor has to read 0; a 2 means no voltage, a broken wire or a shorted triac. The valve then stays closed, the relay opens and Home Assistant gets the fault | Valve node register 5 or 6 |
| Check while a valve is open | The controller keeps reading the monitors of the closed valves. If one changes from 0 to 2, the relay opens and Home Assistant gets the fault | A short on the 24 VAC pair. The open valve's own monitor does not show it: it reads 1 whenever there is no voltage across the triac, with or without 24 VAC |
| A node stops answering while its valve is open | The relay opens at once | The node itself needs 60 s |
| Run-time limit | In the controller, independent of Home Assistant; the nodes' 120 min stay behind it | C9 |
| After a restart | Relay open; the controller writes "closed" to every valve before it accepts commands | A restart must not leave a valve open |
| Bus timing | Response timeout 200 ms, 20 ms between requests, two retries, an offline node probed once a minute | [`bus-protocol.md`](bus-protocol.md#controller), verified on 2026-12-05 |
| Diagnostics | Reads registers 4 to 13 of each node: error counter, monitors, closing reason, reset cause | [`valve-node-firmware.md`](valve-node-firmware.md#open-points) |
| Without Wi-Fi | The controller keeps polling and keeps its rules; what it does with a running valve is decided with the configuration | |

## Outline and connectors

The enclosure is designed in its own step, together with the layout, and decides the final
outline. This is the board's input to it.

```
                      antenna, at the upper edge, no copper under it
            ┌───────────────────────┬─────────┬──────────────────────┐
            │ ○                     │ ESP32-C3│                    ○ │
            │                       └─────────┘                      │
            │   3.3 V converter      LEDs   buttons                  │
            │                                                        │
            │   13 V converter       RS485                           │
            │   reservoir            transceiver                     │
            │                                                        │
            │   rectifier     relay           bus protection         │
            │ ○ F1 F2                         F3                   ○ │
            └──┬────────┬───────┬─────────┬───────┬──────────────┬───┘
               │ 24 VAC │       │  USB-C  │       │   bus RJ45   │
               └────────┘       └─────────┘       └──────────────┘
                two wires        service             bus cable
              from the transformer                  to the first box
```

| Item | Proposal |
|---|---|
| Board | About 90 × 70 mm, two layers, 1.6 mm, parts on top |
| Mounting | Four holes for M3 in the corners |
| 24 VAC input | Spring terminal block with push buttons, 2 poles, 5.08 mm, the two-pole version of the node's valve terminal: 250 V, 15 A, wires 22 to 14 AWG or 1.5 mm², −40 to 105 °C (Kefa drawing KF142R-5.08 rev A) |
| Bus | One RJ45 jack, the node's type, pins as in [`valve-node-spec.md`](valve-node-spec.md#bus-rj45) |
| Spare pair | Ends at the jack. Two open solder jumpers can connect it in parallel to the 24 VAC pair, as on the nodes |
| USB | USB-C socket between the two, for programming and for the log |
| Height | 16 mm above the board at the relay; 3 mm below for the through-hole pins |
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

Heat. The board turns 1 to 2 W into heat, 3 W at most. A closed PETG box of this size warms by
less than 10 K with that; it needs no slots, which keeps dust and insects out.

## Layout rules

These rules go into the layout script before routing.

| Rule | Value |
|---|---|
| Net class "AC": 24 VAC input, both fuses, relay contacts, jack contacts 1 and 2 | Track width 0.8 mm; 1.0 mm clearance to every other net, except at the jack, where the pin spacing sets it |
| Net class "rail": rectifier output and reservoir, up to 77 V | Track width 0.8 mm; 0.6 mm clearance to every other net |
| Net class "bus power": 13 V to the jack, ground return | Track width 0.8 mm |
| Protection first | Each TVS sits at its connector, before any other part on that net, with a short and wide connection to its return |
| Converters | The loop of input capacitor, converter and inductor as small as the parts allow, on one layer, as the datasheets' layout examples show; the switch nodes away from the antenna and from the bus pair |
| Antenna | Module at the upper board edge; no copper on either layer under the antenna and beside it |
| Ground | One zone on the bottom layer, cut only under the antenna |
| Relay | No copper between the pads of coil and contacts |
| Marks | Pin 1 or polarity on the silkscreen for the module, every IC, the rectifier, both capacitors of the reservoir, every diode and LED, the relay and the USB socket |

There is no isolation gap on this board, because there is no isolation (decision 2). The 1.0 mm
around the 24 VAC nets is for dust in a shed, not a barrier.

## Part selection

LCSC number, JLCPCB class, stock and unit price at the lowest quantity tier, read on 2026-12-06.

| Ref | Part | Qty | LCSC | Class | Stock | Price |
|---|---|---|---|---|---|---|
| U3 | ESP32-C3-MINI-1-H4X, Wi-Fi module | 1 | C41349510 | extended | 3,030 | $3.14 |
| U1 | LM5017MRX/NOPB, 100 V converter, SO-8 with pad | 1 | C34355 | extended | 11,719 | $1.74 |
| U2 | TPS62933DRLR, 30 V converter, SOT-583 | 1 | C3200405 | extended | 22,946 | $0.47 |
| U4 | THVD2410DR, RS485 transceiver, SOIC-8 | 1 | C1849398 | extended | 25,427 | $0.86 |
| U5 | USBLC6-2SC6, USB protection, SOT-23-6 | 1 | C7519 | extended | 3,645 | $0.17 |
| K1 | HF115F/012-2ZS4, relay, through-hole | 1 | C163534 | extended | 16,093 | $2.86 |
| BR1 | MB10S, bridge rectifier | 1 | C2488 | basic | 322,146 | $0.03 |
| C1, C2 | VZH101M2ATR-1313, 100 µF 100 V | 2 | C249841 | extended | 1,998 | $0.54 |
| D1, D2 | SMBJ48CA (Littelfuse) | 2 | C151264 | extended | 4,096 | $0.16 |
| D5 | SMBJ15A (Littelfuse) | 1 | C83846 | extended | 19,621 | $0.14 |
| D6 | PSM712-LF-T7 (ProTek) | 1 | C32677 | basic | 170,068 | $0.34 |
| D3, D4 | SS14, Schottky diode; D4 is two of them | 3 | C2480 | basic | 2,076,772 | $0.02 |
| F1, F2 | BSMD2920-075-60V | 2 | C960031 | extended | 11,214 | $0.12 |
| F3 | mSMD020-60V | 1 | C70108 | extended | 11,768 | $0.05 |
| L1 | 150 µH, 0.85 A, shielded, 8 × 8 mm; candidate SWPA8040S151MT | 1 | C96966 | extended | 1,598 | $0.11 |
| J1 | KF142R-5.08-2P, spring terminal, through-hole | 1 | C475144 | extended | 33,830 | $0.16 |
| J2 | RJHSE-5080, RJ45 jack, through-hole | 1 | C599441 | extended | 172 | $0.94 |
| J3 | TYPE-C-31-M-12, USB-C socket, 16 contacts | 1 | C165948 | extended | 358,163 | $0.19 |
| SW1, SW2 | TS-1187A-B-A-B, push button | 2 | C318884 | basic | 446,965 | $0.02 |
| LED | Green 0603, the node's type | 3 | C2986048 | extended | 31,943 | $0.02 |

The second inductor, the relay's transistor and its diode, resistors and the remaining capacitors
are JLCPCB basic parts or are fixed with the bill of materials. Parts for one board come to about
$14. Sixteen part types are "extended", for which JLCPCB charges a set-up fee per type and order;
the estimate before the order has the exact amount. One controller is needed; how many boards are
assembled is decided with that estimate.

Stock to watch: 172 of the bus jack, which the valve node uses too. Second choices: the
LM5163DDAR (C2873264, 100 V, 0.5 A, 3,831 in stock) for U1; a second 150 µF, 100 V capacitor of
the same series (C782979, 1,604 in stock) for the reservoir; the Molex jack named in the valve
node's specification.

Not verified from a datasheet: the USB socket and the push buttons, which carry no rating a
design decision depends on, and the inductor, which is chosen with the schematic. The forward
voltage of the rectifier is from the JLCPCB listing (1.1 V).

## Deviations from the baseline

| Baseline | This specification | Reason |
|---|---|---|
| Powered only from the 24 VAC transformer | Kept, with a new transformer of 40 VA | 8 VA is less than one valve at switch-on |
| Buck to 12 V | 13 V at the converter, 12.0 to 12.8 V at the jack | Diode and fuse between converter and cable |
| RS485 transceiver and bias resistors | Kept, without a terminator. The valve node's pages had announced a 120 Ω terminator at the controller | At 9600 baud the cable needs none, and it costs each answering node 35 mA (owner, 2026-12-07) |
| Bus connector not stated | RJ45 jack | As the nodes; one plug, one colour order, a cable tester checks it |
| No switch in the 24 VAC path | Relay in both wires | Decision 3 |
| Programming not stated | USB-C socket on the chip's own USB | No adapter, no extra chip |
| Not stated | Two voltage measurements, three LEDs, two buttons | Bring-up and diagnosis |

Everything else follows the baseline: ESP32 module, rectification, step-down converters to the bus
voltage and to 3.3 V, protection at the bus output, a simple printed enclosure, the one-valve rule
in ESPHome.

## Answers to the existing system

What [`existing-system.md`](existing-system.md), [`bus-protocol.md`](bus-protocol.md) and the valve
node's pages left to the controller.

| Point | Answer |
|---|---|
| 8 VA transformer | A 40 VA safety transformer; the sum of all loads is 18 VA at most |
| Transformer open-circuit voltage unknown | Required: at most 30 V. The checked type has 27.5 V. The controller measures the rectified voltage |
| Transformer voltage with one valve open | Measured by the controller and shown in Home Assistant |
| The 24 VAC supply must not deliver more than 30 A into a short at a node, and a larger transformer gets a fuse at the controller | About 13 A at the transformer's terminals; fuse F2 trips within 0.3 s at 8 A |
| USB supply and step-up converter for 12 V | One converter from the rectified 24 VAC; 12.0 to 12.8 V at the jack, 0.2 A |
| Termination and bias on the bus | No terminator; 2 × 1 kΩ bias on the board, idle level about 3 V. The measurement at commissioning and the resistors on the old module's perfboard ([`existing-system.md`](existing-system.md#bias-at-the-controller)) end with the old controller |
| Is R0 bridged on the controller's RS485 module? | The module goes |
| RS485 polarity | Fixed by the jack: brown is A |
| RS485 module with automatic direction switching, driving one level only | A transceiver that drives both levels, switched by the module |
| One-valve rule not enforced | Enforced in the controller, for every way a valve can be opened; the relay behind it |
| ESPHome's own web page switches every valve | It goes through the same rule |
| Maximum run time only in Home Assistant | A limit in the controller; the nodes' 120 min behind it |
| A lost "off": the script opens the next valve without checking that the last one closed | The controller opens the relay when a node does not confirm, and reads the monitors |
| Response timeout, retries, request spacing | The values found on 2026-12-05 go into the new configuration |
| The new registers are not read by the controller | Read as diagnostics |
| Bus down, receive LED lit permanently | The controller's driver is off unless it sends; pull-down on the enable pin. The status of each node is in Home Assistant |
| ESP8266 | ESP32-C3; the entities keep their names |

## Open points

| Point | Needed for | Who, when |
|---|---|---|
| Where the box hangs, the room there, the distance to the transformer and to the end of the bus cable | Enclosure | Owner, before the enclosure is designed |
| Room on the DIN rail: the checked transformer is 70 mm wide | Transformer | Owner, before buying |
| Temperature around the transformer in summer; the checked type is rated to 35 °C | Transformer choice | Owner; a type rated higher if the place gets hot |
| No-load voltage of the transformer actually bought | TVS diodes on the 24 VAC pair, here and on the nodes | Owner, multimeter, before it is connected; at most 30 V |
| Does a valve close to the controller tolerate 29 V at high mains voltage? Hunter publishes no limit | Transformer choice | First watering with the new transformer: solenoid temperature by hand after 30 min |
| Wi-Fi reception inside the printed box at its place | Antenna | Bring-up; the fallback is the module variant with an antenna socket |
| Efficiency of the converters and the module's average current | Power budget | Bring-up |
| Pin levels of the module during power-up, analogue input range | Pin assignment | Schematic stage, from the chip's datasheet |
| What a running valve does when Wi-Fi fails | Configuration | Owner, with the configuration |
| JLCPCB class and stock of every part | Order | Before the order |

## Sources

| Document | Used for |
|---|---|
| Espressif, *ESP32-C3-MINI-1, ESP32-C3-MINI-1U Datasheet*, version 2.2 | Variants (p. 3), pins (p. 11), boot modes (p. 13), supply (p. 21), current (p. 22), reset circuit (p. 34) |
| Texas Instruments, *LM5017 100-V, 600-mA Constant On-Time Synchronous Buck Regulator*, SNVS783K, revised August 2021 | Features (p. 1), ratings (p. 4), electrical characteristics (p. 5), design example (p. 16) |
| Texas Instruments, *LMR38010 4.2-V to 80-V, 1-A Synchronous Power Converter*, SNVSC73B, revised September 2023 | Ratings of the part not chosen (p. 4) |
| Texas Instruments, *TPS62933, TPS62932*, SLUSEA4D, revised August 2022 | Features (p. 1), ratings (p. 5) |
| Texas Instruments, *THVD2410, THVD2450*, SLLSF20B, revised October 2021 | Ratings and operating conditions (p. 4 and 5), electrical characteristics (p. 6) |
| Hongfa, *HF115F Miniature High Power Relay*, 2023 Rev. 2.01 | Contact, coil and insulation data (p. 1), ordering code (p. 3) |
| MDD, *MB1S thru MB10S*, Rev. 2024A2 | Ratings (p. 1) |
| MDD, *SS12 thru SS120*, Rev. 2025A5 | Ratings (p. 1) |
| Lelon, *VZH series, SMD aluminum electrolytic capacitors* | Specifications (p. 1), ripple current table (p. 3) |
| Littelfuse, *SMBJ series* | Electrical characteristics table (p. 2) |
| ProTek Devices, *PSM712*, 05094.R8 | Electrical characteristics (p. 2) |
| BHFUSE, *BSMD2920 series*, revision 2025 | Electrical characteristics (p. 1), hold current over temperature (p. 5) |
| Techfuse, *mSMD020-60V* specification sheet | Electrical characteristics and hold current over temperature (p. 2) |
| Cixi Kefa, drawing *KF142R-5.08*, rev A | Ratings, wire range, dimensions |
| Amphenol, *Modular Jack, RJHSE Series* | Electrical performance (p. 1), as cited in the valve node's specification |
| Hager, product datasheet *ST314, Safety transformer 40VA 230V/12-24V*, 2026-06-10, and Hager's specification text for the ST314 | Rated power, protection, temperature range, insulation voltage; no-load voltage |
| Siemens, datasheet *4AC3740-1*, 2020-11-29 | Second transformer type, not checked for no-load voltage |
| JLCPCB parts catalogue, 2026-12-06 | Stock, class, price |
