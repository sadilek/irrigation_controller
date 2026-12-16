# Existing system

The installation the new boards replace, as far as it constrains their design. Wiring, registers
and timing of the bus are in [`bus-protocol.md`](bus-protocol.md) and are not repeated here.

Sources, read on 2026-11-14: the owner's build notes of 2025-07-01, the ESPHome configuration of
the controller, the generation-2 node firmware, the Home Assistant automations and scripts (read
through the Home Assistant API, nothing changed), the Hunter documents cited below, and the
owner's statements and product listings for transformer, cable and RS485 module (2026-11-14), and
the owner's measurement of a loose spare RS485 module (2026-11-15). None of the old hardware
was opened or measured for this document. What changed since the first new node was installed on
2026-12-05 is under [Current state](#current-state-one-new-node-on-the-bus).

## Overview

```
shed (dry)                               buried CAT-6, daisy chain, < 100 m
┌──────────────────────────────┐         ┌────────┐   ┌────────┐   ┌────────┐   ┌────────┐
│ 24 VAC transformer ──────────┼─ 24 VAC ┤ node 1 ├───┤ node 2 ├───┤ node 3 ├───┤ node 4 │
│ USB supply ─ step-up 12 V ───┼─ 12 VDC ┤ 1 valve│   │ 2 valves   │ 1 valve│   │ 2 valves
│ D1 Mini (ESPHome) ─ RS485 ───┼─ RS485  └────────┘   └────────┘   └────────┘   └────────┘
└──────────────────────────────┘
        │ Wi-Fi
   Home Assistant
```

The drawing shows the installation with its four old nodes. They are disconnected now, and a new node
has taken over address 1; the controller in the shed is still the old one. The numbers are the bus
addresses, not the order of the boxes along the cable.

## Current state: one new node on the bus

Since 2026-12-05 the first new valve node runs behind the existing controller, at address 1: Home
Assistant switches its valve, and the node's monitor reports it
([`valve-node-firmware.md`](valve-node-firmware.md#what-only-the-hardware-can-show)). It is the
only node on the bus. All four old nodes are disconnected and stay out, and the other new nodes
are not built yet, so the valves of addresses 2 to 4 cannot be switched for now. The controller
still has these addresses configured and reports them as offline; the Modbus settings that keep
them from holding up node 1 are in [`bus-protocol.md`](bus-protocol.md#controller).

### The outage of the old bus

On 2026-11-14 the owner reported that all four old nodes had been offline for several weeks and
that the receive LED on the controller's RS485 module was lit permanently. The owner decided not to
repair the old nodes or replace them one at a time, but to take all of them out and then
commission the new nodes one after the other.

**The cause is not known.** A receive LED that never goes dark means the bus was held in the active
state all the time. A node that transmits without end, a damaged module or a fault between the bus
wires (moisture at a connection) would each do that; none of them was confirmed or ruled out.
What the LED did once the old nodes were disconnected is not recorded. That the bus works now does
not name the cause either: a fault in an old node went with it, but one at a connection may have
gone when the wires were taken off.

If the LED stays lit again, it shows where to look: lit with only the cable connected, the fault is
in the cable or the controller's module; lit with the cable disconnected as well, it is the module.

## Controller

- Wemos D1 Mini (ESP8266) running ESPHome with the `modbus_controller` component; UART on pins D1
  (TX) and D2 (RX).
- TTL-to-RS485 adapter module with automatic direction switching, the same type as in every old node
  (see [RS485 adapter module](#rs485-adapter-module)).
- USB power supply for the D1 Mini, and from the same supply a step-up converter set to 12 V that
  feeds the nodes over the cable.
- 24 VAC transformer for the valves, connected straight to the 24 VAC pair (see
  [Transformer](#transformer)).
- Entities offered to Home Assistant: six valve switches named "Garten Relais 1", "2.1", "2.2",
  "3", "4.1" and "4.2" (node and valve number), one "Controller *n* offline" sensor per node, and a
  restart switch. The new controller has to offer the same switch names so that the Home Assistant
  side keeps working.
- Response timeout, retries and request spacing are set in the ESPHome configuration since
  2026-12-05; before, they were ESPHome's defaults ([`bus-protocol.md`](bus-protocol.md#controller)).
- The ESPHome configuration contains no interlock, no maximum run time and no schedule. It also
  enables ESPHome's built-in web page, from which every valve can be switched without Home
  Assistant.

## Old nodes

Four nodes for six valves, all disconnected now. Each sat in a valve box in the ground together with
its valves. The new node that replaces them is described in
[`valve-node-spec.md`](valve-node-spec.md).

| | Generation 1 | Generation 2 |
|---|---|---|
| Number | three nodes | one node |
| Build | modules hand-soldered on perfboard | custom board, corrected by hand after assembly |
| Microcontroller | Digispark ATtiny85 board, on-board regulator fed from 12 V | bare ATtiny85, 8 MHz internal oscillator |
| RS485 | adapter module, same type in every old node | the same adapter module |
| Valve outputs | 1 or 2 relay modules | 2 relay outputs on PB0 and PB1 |
| Serial | software serial | software serial, RX on PB4, TX on PB3 |
| Extras | soil moisture sensor | none in the firmware |
| Programming | USB bootloader (micronucleus) | ISP, PlatformIO |
| Firmware source | not available | available, 83 lines |
| Address | compiled in | compiled in (`#define deviceID`) |

The generation-2 board is deliberately not used as a reference for the new design (owner's
decision, 2026-11-14): it was a first attempt and its schematic would only anchor the new one.
What carries over from the old nodes is the behaviour on the bus, not the circuit.

What the generation-2 firmware does, in full: it configures the Modbus library, then in an endless
loop processes one pending request and sets each relay pin from its setpoint register. There is no
watchdog, no timeout, no stored state and no fault handling.

### Known weaknesses

Of the old nodes and their bus, found by reading the firmware and the notes, and reported by the
owner. What the new node does about each is in
[`valve-node-spec.md`](valve-node-spec.md#answers-to-the-existing-system).

- **The bus does not tolerate another node or a terminator.** The owner's attempt to convert a
  further node made communication with all nodes collapse, and so did adding a termination
  resistor. What the RS485 modules explain of it, and what not, is under
  [RS485 adapter module](#rs485-adapter-module). The old nodes are all disconnected, so the new
  nodes never share the bus with old ones. The controller's module stays until the controller is
  replaced.

- **No close on bus loss.** A node holds an open valve for as long as it has power.
- **Both outputs can be on at once.** Nothing in the node limits it to one valve.
- **No feedback.** The state registers repeat the setpoint; a broken solenoid wire or a blown
  transformer fuse is invisible.
- **Software serial on an RC oscillator.** Bit timing depends on the internal oscillator, which
  drifts with temperature and supply voltage. The error counter in register 4 would show the
  effect; nobody reads it.
- **One firmware build per node.** The address is a compile-time constant.
- **Relay coil current comes over the cable.** The owner's test with 100 m of cable showed that a
  5 V supply sags too far for the relay to pull in, which is why the bus carries 12 V. By the
  owner's calculation, six nodes and one energised relay at the far end of 100 m pull the 12 V down
  to about 6 V. That calculation is the second reason for the one-valve rule, next to the
  transformer.

## Transformer

Evolution BT8-8, a DIN-rail bell transformer: 220 V 50 Hz primary, secondary taps 8 V, 12 V and
24 V, rated power **8 VA**. Source: the product listing and the print on the housing; no datasheet
was found.

- 8 VA at 24 V is 0.33 A. One PGV-101 holds at 5.0 VA and pulls 8.9 VA at switch-on (see
  [Valves](#valves)): one valve fits the rating while holding and exceeds it briefly at switch-on,
  two valves holding (10 VA) exceed it permanently. This is where the one-valve rule comes from.
- Open-circuit voltage, regulation and the kind of overload protection are not known.
- The baseline for the new controller, to feed valves, bus supply and controller from this one
  transformer, does not fit: a holding valve leaves 3 VA for everything else. The controller
  specification sizes a new transformer ([`controller-spec.md`](controller-spec.md#transformer)).

## Cable

Mr. Tronic outdoor Cat 6 installation cable, double jacket, cross separator, **AWG 24, conductors
of copper-clad aluminium (CCA)**. Source: product listing; no datasheet with a resistance figure.

The conductor material matters more than the category. Estimate from the cross-section of AWG 24
(0.205 mm²) and the resistivities of copper and aluminium, to be replaced by a measurement:

| | Copper AWG 24 | CCA AWG 24 (estimate) |
|---|---|---|
| Resistance per conductor | 0.084 Ω/m | about 0.13 Ω/m |
| Loop resistance at 100 m (out and back) | 17 Ω | about 26 Ω |
| Drop at 0.21 A (one valve holding) | 3.5 V | about 5.5 V |
| Drop at 0.37 A (one valve at switch-on) | 6.2 V | about 9.6 V |

- These figures are for a valve at the far end of 100 m; the installed cable is shorter. Even so,
  a far valve sees clearly less than 24 V at switch-on, before the sag of an 8 VA transformer is
  counted. That the valves pulled in reliably with the old nodes is an observation, not a margin.
- The 12 V supply runs over a pair of the same kind; the estimate matches the owner's calculation
  of a drop to about 6 V at 100 m.
- CCA strands break more easily than copper when nicked or bent repeatedly and corrode at the
  contact when moisture reaches it. Terminals and strain relief in the valve box have to allow for
  that.
- The spare blue pair could halve the resistance of one supply if it is not needed for a branch.

## RS485 adapter module

The controller and every old node use the same TTL-to-RS485 module with automatic direction switching
(board marking HW-0519, sold under several brand names). No schematic of the module is available;
what follows is read from a product photo and measured on a loose spare module.

- Bus side: terminals A+, B− and ground, two resettable fuses and three protection diodes.
- An 8-pin transceiver and a 14-pin logic chip that derives the driver enable from the transmit
  data. The transceiver's type is not legible on the photo.
- Termination: a resistor R9 marked `121` (120 Ω) in series with an empty position R0 (two bare
  pads). The 120 Ω is across the bus only if R0 is bridged.
- Bias: R1 and R2, marked `472` (4.7 kΩ), from A+ to the module's supply and from B− to ground.

Measured by the owner on 2026-11-15, on the spare module without power:

| Between | Measured | Reading |
|---|---|---|
| A+ and B− | 40.62 kΩ | No 120 Ω across the bus: R0 is open on this module |
| A+ and VCC | 4.7 kΩ | Bias resistor R1 |
| B− and GND | 4.1 kΩ | Bias resistor R2; fits 4.7 kΩ read in circuit, with the rest of the module in parallel |

This disproves the earlier hypothesis that every module carries a fixed 120 Ω termination, as far
as the other modules are like the spare one. **Not known: whether R0 is bridged on the
controller's module**, the only one left on the bus. A look at the
controller's module shows it, or the resistance between A+ and B− of that module without power:
about 120 Ω if R0 is bridged, tens of kΩ if not.

Modules of this kind drive the bus actively only for one logic level and leave the other, which is
also the idle level, to their bias resistors. One module's bias against one 120 Ω terminator gives
an idle voltage between A and B of 5 V × 120 Ω / (4.7 kΩ + 120 Ω + 4.7 kΩ) = 63 mV at a 5 V supply
(42 mV at 3.3 V). A standard receiver switches somewhere between −200 and +200 mV (TI SN75176B,
SLLS101I, 5.5, p. 6), so it reads that idle level as either state. If all five modules of the old
bus carried the same bias, it was 940 Ω on each side, and one extra terminator gave 300 mV at 5 V
and 200 mV at 3.3 V: at or just above the edge of a standard receiver, with no room for noise.
Which transceiver the modules carry, and from which supply voltage, is not known.

- **The extra terminator** that made the old bus collapse fits this: it pulled the idle level
  down to where a receiver's reading is undefined or nearly so. Plausible, not proven.
- **The sixth node** that made the bus collapse is not explained by it. A further module adds a
  further pair of bias resistors, which raises the idle level, and one unit load, which the bus
  carries easily. Open; one possibility is a module with R0 bridged.

What it means for the new bus is in
[`valve-node-spec.md`](valve-node-spec.md#rs485), "Idle level". The new nodes carry neither
termination nor bias; the bias belongs at the controller, and so does a terminator where the bus
has one.

### Bias at the controller

With the old nodes out, today's controller module is the only one on the bus besides the new
nodes. If its R0 is bridged, its 120 Ω terminator pulls the idle level into the range where the
new receivers promise nothing. The owner then adds bias at the controller, once. The first new node
works behind this module since 2026-12-05, but no reading of the idle voltage is recorded, and a
working bus does not replace it: in that range a receiver may read the idle level correctly by
chance. The steps:

1. Check that the brown wire is on A+ and brown/white on B−. The module's bias pulls A+ up, so A+
   is the positive wire on an idle bus, and the node expects that one on brown. If not, swap the
   two wires at the module's terminals.
2. With the first new node connected, power the bus, let it stand idle (no request running).
3. Measure the DC voltage between A+ and B− at the module's bus terminals, red probe on A+.
   Above 200 mV: nothing to do (the new receivers read "1" there, TI SLLSF20B, 6.7, p. 6). About
   3 V is expected with R0 open, about 60 mV with R0 bridged.
4. Between 40 and 200 mV: solder one resistor from A+ to the module's supply (VCC) and one from
   B− to its ground, both at the module's bus terminals on the perfboard. 680 Ω to 1 kΩ each, 0.25 W
   through-hole parts.
5. Measure again. The reading has to be above 200 mV, with some margin.

Size of the resistors. With 120 Ω at the controller and the rest of the bus open, the idle voltage
is 5 V × 120 Ω / (2R + 120 Ω): 1 kΩ gives about 280 mV, 680 Ω about 410 mV, 470 Ω about 530 mV.
The new nodes add 1/8 unit load each and change that little. The lower bound is set by the
receiver: above 200 mV, with margin. The upper bound is the load on the driver, and the old module
drives only one level, against the bias. 680 Ω to 1 kΩ is the sensible range. The module's own
4.7 kΩ bias resistors are in parallel to the new ones and raise the level a little, so the second
measurement counts, not the formula. At 3.3 V instead of 5 V everything scales by two thirds:
1 kΩ then gives only about 190 mV, so take 680 Ω.

The new controller brings a bias of its own and no terminator; its specification sets both
([`controller-spec.md`](controller-spec.md#rs485)).

## Valves

Hunter PGV-101 with 1" male thread and a 24 VAC solenoid, one per zone, six in total.

| | 50 Hz | 60 Hz |
|---|---|---|
| Inrush current | 370 mA | 350 mA |
| Holding current | 210 mA | 190 mA |

Source: Hunter Industries, product sheet *1" PGV* (generated 2023-06-27), page 1, "Solenoid
Specifications". The same four figures appear in the Hunter brochure *PGV Valves*, INT-361-EM H
02/17, page 2, "Operating Specifications".

- The installation runs on 50 Hz mains, so the 50 Hz column applies: at 24 V that is 8.9 VA
  inrush and 5.0 VA holding per valve.
- Earlier planning used 0.4 A and 0.23 A from memory. The datasheet values are about 8 % lower;
  the earlier figures were on the safe side.
- Neither document states a tolerance, the duration of the inrush, a minimum pull-in voltage or
  the coil's inductance and resistance. Sizing of the output switch and its protection needs
  margin on these figures or a measurement on a real valve.
- Other ratings on the same page: recommended pressure 20 to 150 PSI, temperature rating 150 °F.

## One-valve rule in Home Assistant

The rule: never more than one valve open, because of the transformer and the 12 V drop. Question:
do the Home Assistant automations keep to it?

**Result: the automated sequence does, but nothing enforces the rule.** Two valves can be opened
at the same time by hand, and Home Assistant does not notice or prevent it.

What exists (all 160 automations and scripts were searched for the six switches):

| Item | What it does | With regard to the rule |
|---|---|---|
| Script "water everything" | Opens the six valves one after the other: on, wait the configured duration, off, wait 5 s, next. Order 1, 2.1, 2.2, 3, 4.2, 4.1. Started by hand; no automation or schedule starts it. | Keeps to the rule in normal operation. |
| Automation "timer start" | Whenever any of the six switches goes from off to on, restarts a run timer with the configured duration. | Does not look at the other switches. |
| Automation "timer stop" | When the run timer finishes, switches all six valves off. | A maximum run time, not an interlock. |
| Duration setting | 10 to 90 minutes in steps of 10, shared by script and timer. | |
| Automation "controller offline" | Sends a notification when a node goes offline. | |

Where the rule can be broken:

1. **Manual switching.** Each valve is an ordinary switch in Home Assistant and on the
   controller's own web page. Opening a second one works; it only restarts the run timer, so both
   stay open for the full duration.
2. **Manual switching while the script runs.** Same effect; the script does not check the other
   valves before it opens the next one.
3. **A lost "off".** The script waits 5 s after switching a valve off and then opens the next one
   without checking that the first one closed. If the off command does not reach the node (node
   offline, bus fault), two valves are open until the run timer of the second one ends.

Related findings:

- The script cannot run twice in parallel (mode "single"), so starting it again while it runs
  does nothing.
- Script delay and run timer use the same duration. At the end of each zone the script's "off"
  and the timer's "all off" arrive within moments of each other; both only close valves, so the
  race is harmless.
- The run timer survives a Home Assistant restart; the script does not. After a restart in the
  middle of a run the open valve is closed by the timer and the remaining zones are skipped.
- The maximum run time lives in Home Assistant alone. If Home Assistant, the Wi-Fi link or the
  controller fails while a valve is open, an old node never closed it (see "No close on bus loss"
  above). The new node closes it 60 s after the controller's last request, and after 120 min in
  any case ([`valve-node-firmware.md`](valve-node-firmware.md#behaviour)).

Consequence for the new design: the interlock belongs in the controller, and the bus-loss timeout
in the node, so that the rule and the run-time limit hold without Home Assistant.

## Open points

| Point | Needed for | Who |
|---|---|---|
| Is R0 bridged on the controller's RS485 module? (The spare module was measured on 2026-11-15, see [RS485 adapter module](#rs485-adapter-module)) | Idle level of the new bus, whether bias resistors go onto the controller's perfboard ([Bias at the controller](#bias-at-the-controller)); the controller's module stays on the bus | Owner, by eye or multimeter, or by the idle voltage with the first new node connected |
| Why a sixth old node made the bus collapse | Explains the old fault; the new nodes never share the bus with old ones | Not planned |
| Loop resistance of the cable | Voltage at the far valve and on the 12 V supply | Short the spare blue pair at the last box and measure at the controller |
| Open-circuit voltage of the transformer, and its voltage with one valve open | Sizing of the replacement | Measurement |
| Solenoid inrush duration and pull-in voltage | Output switch sizing | Measurement on a spare valve |
| Bus points listed in [`bus-protocol.md`](bus-protocol.md#open-points) | | |
