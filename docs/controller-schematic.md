# Controller: schematic and bill of materials

The second of three hold points for the controller. The layout does not start before the owner
signed this page off, together with the schematic PDF and the bill of materials.

Status: signed off by the owner on 2026-12-17. Written on 2026-12-16, the day the owner signed the
specification off. After the sign-off the transceiver changed its package ([deviation
14](#deviations-from-the-specification)); nothing else in the circuit changed. The layout is in
[`controller-layout.md`](controller-layout.md). On 2026-12-18 fuses F1 and F2 were replaced by
types rated for AC, as the owner decided on 2026-12-17 ([F1 and F2 at 24 VAC](#f1-and-f2-at-24-vac)).
The owner signed the change off on 2026-12-18; the layout followed the same day.

The circuit and the reason for every part are in [`controller-spec.md`](controller-spec.md). This
page says what the schematic adds to it, where it deviates, what was checked and what is handed to
the layout.

## What to review

| Output | Command | File |
|---|---|---|
| Schematic, one A3 sheet | `make schematic BOARD=controller` | `build/controller/controller-schematic.pdf` |
| Bill of materials | `make bom BOARD=controller` | `build/controller/controller-bom.csv`, `.md` |
| Electrical rules check | `make erc BOARD=controller` | `build/controller/erc.rpt` |

Sources: [`controller.zen`](../boards/controller/controller.zen) (circuit) and
[`schematic.py`](../boards/controller/schematic.py) (where each symbol sits on the sheet).

The PDF carries values, not part numbers. Review it next to the bill of materials.

## Checks

| Check | Result |
|---|---|
| Zener compile: connectivity, typed nets, capacitor voltages against rail voltages | passes |
| KiCad ERC, with the two rules disabled that [`toolchain.md`](toolchain.md) explains | 0 violations |
| Drawing against source: after arranging, Zener compares the schematic's netlist with the source and any difference stops the build | no difference |
| Every populated part has a row in `lib/jlcpcb-parts.csv` | 41 lines, 75 parts, no footprint without a part |
| Run twice, `make apply` writes the same schematic byte for byte | yes |
| Nets that touch both sides of the isolation barrier, read from the netlist | none; only U1, K1, U5, the drain resistors and the two capacitors have a pin on each side |
| Pin assignment of every part with more than two pins against its datasheet | all confirmed, see [below](#checked-against-datasheets) |
| Review by Codex against the datasheets, 2026-12-16 | every pin confirmed; its findings are [below](#what-the-review-changed) |
| Stock and class of every part at JLCPCB, 2026-12-16; F1 and F2 on 2026-12-18 | all in stock; lowest the converter module U1 with 272 |

## Population options

Every part is populated, and JLCPCB solders all of them.

| Option | Standard board | To use it |
|---|---|---|
| Spare pair parallel to 24 VAC | JP1 and JP2 open | Bridge both, here and on every node |

There is no option for the bias (fixed, 2 × 1 kΩ) and none for a terminator
([specification](controller-spec.md#rs485)). Free pins end on test pads: GPIO0, GPIO2, GPIO8 and the
second serial port.

## Reference designators

Parts the specification names carry the same reference in the schematic. New ones:

| Reference | Part |
|---|---|
| Q1, D8 | Relay driver and flyback diode |
| D9, D10, D11 | LEDs: 3.3 V, status, relay on |
| SW1, SW2 | Reset, Boot |
| L1 | Inductor of U2 |
| JP1, JP2 | Spare pair jumpers |
| C20, C21 | The two capacitors across the barrier |
| R7 to R10 | Drain resistors |
| R1, R2 | Bias: A to 3.3 V, B to ground |
| TP1 to TP12 | Test pads: 3.3 V, 12 V, A, B, GND, GPIO0, GPIO2, GPIO8, serial RX, serial TX, reservoir −, reservoir + |

## Deviations from the specification

Two values differ from what the specification says: the inductor (number 1) and the reset pull-up
(number 13). Number 14 is another package of the same chip. The others fill in what it left to this stage. None changes a decision of the owner.

| # | Specification | Schematic | Reason |
|---|---|---|---|
| 1 | Inductor of U2: 6.8 to 10 µH, must not saturate at the converter's current limit | 4.7 µH, FXL0630-4R7-M | TI's table recommends 4.7 µH for 3.3 V at 500 kHz (SLUSEA4D, table 10-2). It has lost 30 % of its inductance at 7.5 A, at 25 °C (cjiang FXL series, column MAX, p. 14; definition p. 27), above the converter's limit of 5.8 A at most (p. 6). The same part type with 6.8 µH reaches only 5.2 A. Ripple current is 1.0 A at 12 V |
| 2 | 1 nF across the barrier: to be decided | Populated: C20 from reservoir + to 12 V, C21 from reservoir − to ground, 2 kV, size 1808 | U1 switches at high frequency and pushes noise through its own small transformer. Without a short way back, that current returns through the buried cable and the transformer. The maker's circuit has both (YLPTEC, figure 5, p. 4). At 50 Hz the two pass microamperes (2 nF are 1.6 MΩ). The maker draws 400 VAC types; these are rated 2 kV DC, above U1's test voltage of 1600 V DC. They are no safety capacitors, and need not be: the isolation from the mains is the transformer's |
| 3 | Reservoir of four electrolytic capacitors | Plus 1 µF, 100 V ceramic (C15) at U1's input pins | Takes the converter's switching current, for which electrolytics are slow |
| 4 | Capacitors of the converters left open | U1 output 2 × 10 µF; U2 input 10 µF and 100 nF, output 2 × 22 µF, plus 10 µF and 100 nF at the module | YLPTEC draws 10 µF and allows 330 µF (p. 4 and 1). TI's table 10-2 gives 40 µF typical and 15 µF minimum effective at 3.3 V. Ceramic capacitors lose capacitance under voltage: TI counts 3.45 µF for a 10 µF, 50 V, 1206 part at 24 V (p. 32). With that value and 0.6 A the input ripple is below 0.1 V; at 12 V more is left. The output parts see 3.3 V of their 25 V |
| 5 | 3.3 V | Feedback 47 kΩ and 15 kΩ: 0.8 V × (1 + 47/15) = 3.31 V | TI's example has 31.3 kΩ and 10 kΩ, the same ratio. Both values are JLCPCB basic parts |
| 6 | Frequency and start of U2 not stated | RT open: 500 kHz. EN open: on. Soft start 100 nF, about 15 ms | SLUSEA4D, p. 3, 4, 7 and equation 6 on p. 22. A slow start keeps the charging current of the output capacitors away from U1 |
| 7 | Relay: "a transistor with a pull-down and a flyback diode" | AO3400A, 1 kΩ in series with the gate, 10 kΩ from gate to ground, SS14 as flyback diode | Fully on at 2.5 V gate voltage (AO3400A, p. 1 and 2); the gate gets 3.0 V. The 1 kΩ limits the current into the module's pin if the transistor breaks down. The diode is on the board three times already |
| 8 | Boot pins: GPIO2 and GPIO8 pulled up; GPIO9 to the button | GPIO9 has an external 10 kΩ pull-up too | Its internal pull-up is weak (45 kΩ). Noise on a long track during a reset must not start the boot loader |
| 9 | Two pairs of drain resistors, 2 MΩ each | Each is two resistors of 1 MΩ, 1206, in series | One failed short leaves 1 MΩ, and two bodies in a row give the distance between the sides |
| 10 | Bus voltage divided, 30 V to 2.5 V | 220 kΩ and 20 kΩ, with 100 nF at the pin | Espressif recommends the capacitor for analogue inputs |
| 11 | USB: "two resistors and a protection part" | 5.1 kΩ on each CC contact, USBLC6-2SC6, 1 µF and 1 kΩ from VBUS to ground, shell to ground. U6 clamps into the 3.3 V, not into VBUS | A USB-C source switches its 5 V on only if it sees the resistors and VBUS is near 0 V. While the board runs from 24 VAC, D7 leaks 1.5 µA at 25 °C and 0.1 mA at 75 °C into VBUS (MDD, figure 2), which the 1 kΩ (R25) drains. The module pulls D+ up to 3.3 V; with U6 on VBUS that would have fed it too |
| 12 | LED currents not stated | 2 to 2.4 mA each | Below the 3 mA the LED may carry at 85 °C ([`valve-node-schematic.md`](valve-node-schematic.md#deviations-from-the-specification), deviation 6) |
| 13 | EN: 10 kΩ pull-up and 1 µF | 47 kΩ (R11) and 1 µF | The module must stay in reset until its supply is stable (Espressif, p. 15; below 0.25 × VDD it is surely in reset, p. 22). 10 kΩ is the maker's starting value, to be adapted to the supply (p. 34). With the 15 ms ramp of U2 it would have let EN reach 47 % of the supply at the end of the ramp; with 47 kΩ it is 14 %, and below 25 % also with the slowest ramp and a capacitor 30 % too small |
| 14 | Transceiver THVD2410DR, SO-8 | THVD2410DRBR, VSON-8 of 3 × 3 mm, C5215923 | Changed on 2026-12-17, after the sign-off: JLCPCB had no THVD2410DR left. The same chip with the same pin numbers; its thermal pad goes to ground (TI SLLSF20B, pin functions). The valve node's boards have the SO-8 |

## Pins of the module

The specification's assignment is unchanged. Checked against Espressif's *ESP32-C3 Series
Datasheet*, version 2.5, tables 2-1 (p. 16 and 17) and 2-2 (p. 18):

| Pin | At power-up | With the circuit |
|---|---|---|
| GPIO5, driver enable | No pull-up | 10 kΩ to ground: driver off |
| GPIO6, transmit | Weak pull-up after reset | Harmless, the driver is off |
| GPIO7, relay | Undriven; low for 5 ns | 10 kΩ at the gate: relay off |
| GPIO10, status LED | Low for 5 ns | Not visible |
| GPIO18, USB | High for 50 µs | Harmless, USB data line |
| GPIO1, bus voltage | Analogue input, 0 to 2.5 V (table 5-6, p. 57) | At most 2.07 V at the clamp level of 24.4 V, with 1 % resistors |

## Bill of materials in short

41 lines, 75 parts, all on the top side. 21 lines are JLCPCB basic parts, 20 are extended parts with
a set-up fee per type. Five parts are through-hole: converter module U1, relay K1, terminal block J1,
bus jack J2 and fuse F2. The parts for one board cost about $20 at the lowest quantity tier
(2026-12-16, F1 and F2 on 2026-12-18), without board, assembly and set-up fees. Until 2026-12-18 F1
and F2 were one type; now they are two, which makes one more extended type.

The specification counts 17 extended types. The inductor, the 1 µF 100 V capacitor and the 1 nF
2 kV capacitor come on top; JLCPCB has no basic part for them.

The turns of the parts in JLCPCB's placement were determined at the layout stage
([`controller-layout.md`](controller-layout.md#fabrication-data)).

## Checked against datasheets

Pin assignment of each part, read from the maker's document.

| Part | Confirmed | Document |
|---|---|---|
| URB4812S-6WR3 | 1 −Vin, 2 +Vin, 3 Ctrl (open: on), 5 and 8 not to be connected, 6 +Vout, 7 −Vout; no pin 4 | YLPTEC URB_S-6WR3, p. 2 and 5 |
| TPS62933DRLR | 1 RT, 2 EN, 3 VIN, 4 GND, 5 SW, 6 BST, 7 SS, 8 FB | TI SLUSEA4D, p. 3 and 4 |
| ESP32-C3-MINI-1-H4X | All 53 pads | Espressif ESP32-C3-MINI-1 v2.3, table 3-1 |
| THVD2410DRBR (number by number as the THVD2410DR), LTV-814S-TA1, PSM712-LF-T7, RJHSE-5080 | As on the valve node | [`valve-node-schematic.md`](valve-node-schematic.md#checked-against-datasheets) |
| HF115F/012-2ZS4 | Coil, common, normally open and normally closed contacts by position; hole pattern. The drawing has no pin numbers, 11 to 24 are the symbol's | Hongfa HF115F, 2023 Rev. 2.01, p. 3 and 4 |
| MB10S | 1 +, 2 −, 3 and 4 AC | MDD MB1S thru MB10S, Rev. 2024A2 |
| USBLC6-2SC6 | 1 and 6 first line, 3 and 4 second line, 2 ground, 5 VBUS | STMicroelectronics USBLC6-2 |
| AO3400A | 1 gate, 2 source, 3 drain | Alpha & Omega AO3400A |
| TYPE-C-31-M-12 | 16 contacts and 4 shell tabs | Korean Hroparts drawing |
| TS-1187A-B-A-B | Pads 1-1 and 2-2 joined inside, the button connects 1 with 2 | XKB drawing |
| VZH101M2ATR-1313 | Footprint pad 1, at the chamfered corners, is + | Lelon VZH series |
| KF142R-5.08-2P | Pin pattern, outline, side of the wire openings | Cixi Kefa KF142R-5.08 rev A |
| 0443001.DR (F1) | Land pattern: two pads 3.25 × 3.43 mm, gap 6.10 mm, 12.6 mm over all. The fetched footprint had a gap of 6.15 mm and a courtyard smaller than its pads; both are corrected ([`lib/README.md`](../lib/README.md)). The fuse has no polarity | Littelfuse 443 series, p. 3 |
| RXEF075 (F2) | Two leads of 0.51 mm in holes of 1.0 mm, 5.0 mm apart along the body, against 4.3 to 5.8 mm (dimension C). The datasheet names no dimension for the leads' offset across the body; figure 5 draws the leads at the faces of the body, whose thickness H is 1.17 mm typical. The footprint has 1.2 mm, from JLCPCB's own library, and a hole leaves each lead 0.25 mm of play besides what the bent leads give. Body at most 10.2 × 3.0 mm, the silkscreen outline; courtyard 0.25 mm around it. No polarity | Littelfuse RXEF series, p. 4 and 5 |

Two faults were found this way:

- **Rectifier.** KiCad's symbol for this series (MB6S) counts the pins differently: 1 and 2 are the
  AC pins there, + and − in MDD's datasheet. With it, the transformer would have been connected to
  the DC pins. The board uses a symbol with MDD's numbers.
- **Terminal block.** The fetched 3D model stood turned by 180°, as the four-pole one of the valve
  node did. It is corrected after Kefa's drawing.

## What the review changed

Codex reviewed the schematic on 2026-12-16 against the datasheets. It confirmed every pin, the
polarity of every part and that nothing unintended crosses the barrier. Its findings were checked
one by one.

| Finding | Result |
|---|---|
| While the board runs from 24 VAC, VBUS at the USB socket is not at 0 V | Right. R25 drains it, and U6 clamps into the 3.3 V (deviation 11). A switch that also disconnects the data lines is not adopted: D+ then still carries the module's pull-up, 1 to 2 mA, as on any board with this module |
| The module may leave reset before its supply is up | Right. 47 kΩ instead of 10 kΩ (deviation 13). A supervisor chip is not adopted: the relay and the bus driver are off in every state of the module |
| Datasheet pages, the meaning of the inductor's 7.5 A, the capacitors' bias | Right. Corrected above |
| The spare pair's open jumpers are 0.3 mm apart, the AC class asks for 0.6 mm | Right, and the same on the node, which has a rule of its own for it. Handed to the layout |
| The inductor should be 6.8 to 10 µH, as specified | Not adopted, see deviation 1 |
| +12 V on a bus wire: up to 12.1 V on a TVS rated for 12.0 V stand-off | No change. The TVS breaks down at 13.3 V at least at 25 °C (ProTek, p. 2), by estimate 12.7 V at −20 °C; the supply has at most 12.36 V. The current stays below 1 mA. On wire A about 9 mA flow through R1 into the 3.3 V, less than the module draws |
| On USB alone, 4.35 V at the socket leave no margin at the diode's largest drop | No change. 0.55 V is the drop at 1 A. At the 0.3 A the board draws it is about 0.5 V, which leaves 3.85 V, above the 3.8 V at which U2 starts at the latest; it then runs down to 3.5 V. USB is for the desk, and most ports deliver 4.75 V or more |
| F1 and F2 are rated for DC, not for AC | Was left unchanged; a second check on 2026-12-17 showed that they have to be replaced. Replaced on 2026-12-18, see [below](#f1-and-f2-at-24-vac) |

### F1 and F2 at 24 VAC

Checked again on 2026-12-17, before the order. The two fuses then on the board, BSMD2920-075-60V, were not
shown to be suitable for AC, and credible surges on a tripped one exceed their 60 V. **The owner decided the same
day to replace both ([replacement](#replacement)).** The circuit in `controller.zen` has the new parts since
2026-12-18. An earlier version of this section took
the DC rating as a safe limit for the peak of an AC voltage, because other series carry one number for both.
That does not hold; see "What the makers say".

**What BHFUSE says.** 60 V in a column headed Vdc, 40 A, nothing about AC (BSMD2920 series, revision 2025,
p. 1). The part "should not be used in an application where the maximum voltage or maximum current can
be exceeded in a fault condition"; beyond the ratings it may arc and burn (p. 10, warning 3).

**The voltage across the tripped fuse.** D1 and D2 sit behind F1 and F2. A tripped fuse sees the difference
between its two ends, not the clamp level of one diode. 47 V is the peak at the highest voltage the
specification allows (33 V RMS). 77.4 V at 7.8 A is the diode's clamp level for a 10/1000 µs pulse at 25 °C
(Littelfuse SMBJ series, p. 1 and 2).

| Case | Across the fuse | Against 60 V DC |
|---|---|---|
| F1 or F2 tripped, no surge | 47 V peak; on F2 only while the relay is closed | Below, but AC is not specified |
| F1 tripped by a short behind it, surge from the transformer | 47 V plus the surge. **Nothing limits it:** F1 has cut off D1, and without its supply the relay opens, so D2 is cut off too | Exceeded from 13 V of surge on |
| F2 tripped by a short on the cable, surge from the transformer | D1 through F1: 77.4 V + 7.8 A × 1 Ω = 85 V. 1 Ω was the highest resistance of the resettable F1 an hour after a trip; with the 0443001.DR (0.18 Ω cold, nominal; 443 series, p. 1) it is 79 V | Exceeded |
| F2 tripped, short far away or gone, surge on the cable against the polarity of the transformer | D2 plus the transformer's peak: 77.4 + 47 = 124 V | Exceeded |
| The same with opposite surges on both sides | D1 and D2 add up: about 160 V | Exceeded |
| F2 tripped, relay still closed, F1 or D1 open | As F1: nothing limits a surge from the transformer | Exceeded |

The rows with a number are examples at 7.8 A through each healthy diode, not upper limits. A warm diode
breaks down about 3.5 % higher at 60 °C (0.101 %/K, p. 2) and stands less pulse power; its clamp level when warm is not in the
datasheet. How large a surge through the transformer gets is not known. At the turns ratio of 27.5 to 230 V,
2 kV on the mains would be 240 V; leakage inductance and winding capacitance change that.

F1 stays tripped, with the voltage on it, until the transformer is switched off. What trips it is, among
others, a D1 that a surge has destroyed, so the next surge of the same thunderstorm meets the tripped
fuse. On F2 the voltage ends when the relay opens, within about 3 s if the controller works and detects the
fault; a short that no monitor sees lasts for the valve's run time.

**What the makers say about AC.** They do not agree, so nothing follows for a maker that is silent.
Littelfuse gives the RXEF series the same 72 V as DC and as AC RMS value and 40 A for each (RXEF series,
2018, p. 2). Bel Fuse wants even the peak-to-peak value below the rated voltage (0ZRE series, April 2023,
cautionary note 5); here that is 94 V. No surface-mount resettable fuse with an AC rating and 0.5 A or more
was found at JLCPCB.

#### Replacement

| | F1 | F2 |
|---|---|---|
| Part | Littelfuse 0443001.DR, slow-blow fuse, 1 A, surface-mount, C95352 | Littelfuse RXEF075, resettable, through-hole, C469015 |
| Rating | 250 V AC, interrupts 50 A at 250 V AC (443 series, 2016, p. 1) | 72 V AC RMS, 40 A AC RMS (RXEF series, p. 2) |
| Against this circuit | 33 V RMS; by estimate at most 20 A into a short (33 V into 1.5 Ω + 0.18 Ω) | 33 V RMS; by estimate at most 19 A (1.5 Ω + 0.25 Ω), 13 A with the checked transformer |
| Kind | One-time. A short behind F1 means a broken part on the board, which needs repair anyway | Has to reset after a short on the cable (requirement C8). Holds 0.75 A and trips at 1.5 A at 20 °C; the former BSMD2920 had the same values at 25 °C |
| Surge while open or tripped | Still without a clamp. The rating covers more than seven times the circuit's RMS voltage; a figure for impulses is not in the datasheet | As in the table above, 79 to 160 V in the examples. 72 V AC bring a peak of 102 V in every half-wave; beyond that the datasheet says nothing. Accepted, see below |
| Load | 0.16 A RMS typically, 0.55 to 0.6 A with U1 at its full 6 W output (about 7 W input) and low mains, against 0.7 A continuously at 60 °C (1 A less 25 % and about 5 %, p. 2) | 0.22 A with one valve open, 0.37 A at switch-on, against 0.47 A held at 60 °C (p. 3) |
| Speed | Typically 0.1 to 0.2 s at 10 A (p. 2). Charging the empty reservoir takes 0.3 A²s, 3 % of its nominal melting I²t of 10.2 A²s (p. 1) | At most 6.3 s at 3.75 A; typically about 0.4 s at 8 A and 0.1 s at 14 A (p. 2, curve J). The former BSMD2920: 0.3 s at 8 A in its table, less on its average curve (p. 1 and 4) |
| Stock, price (2026-12-17) | 1,611, $0.96 | 3,037, $0.30 |
| Stock, price (2026-12-18) | 1,611, $0.96 | 3,027, $0.30 |

JLCPCB assembles both in its Economic service, the RXEF075 by wave soldering like the relay.

What stays open:

- **A shorted 12 V pair must not blow F1.** If U1 kept 12 V up to its highest overload limit, about 1.4 A RMS would flow through F1. The
  average curve of the 1 A fuse needs about 2.2 A to open in 100 s, and F3 trips from 0.4 A, below U1's
  lowest limit of 0.55 A. How U1 behaves while it retries is not in its datasheet. The bring-up measures F1's
  current with a short on the 12 V pair, near and far.
- **A surge on a tripped fuse stays possible, and the owner accepts it.** It takes a short and a strong surge at the
  same time; on F2 that is mostly a window of about 3 s. What the replacement settles is the sustained AC voltage and
  the fault current, which the makers of both parts specify. A SMBJ48CA directly across F2 was
  considered and dropped: it limits the surge, but if the surge destroys it, it bridges F2, and the short that tripped F2
  draws its full current again.
- **The jack's and the relay's contacts have no pulse rating** for a short close to the controller
  ([specification](controller-spec.md#faults-on-the-24-vac-side)). With the RXEF075 the pulse can last longer than with the former BSMD2920; the bring-up measures it.

#### Tests at the bring-up

What the replaced fuses have to show on the first board, before the controller feeds the cable for good.

Safety first. A short on the 24 VAC pair draws up to 13 A from the transformer. Make every short through a switch
rated for at least 16 A AC (a mains switch or contactor will do) with wire of at least 1.5 mm², wired in while the
transformer is off; switch it from arm's length and wear safety glasses. Stop at once and switch the transformer off
if anything smokes, smells or a short has not ended after 10 s (24 VAC) or 100 s (12 V).

| Test | How | Passes when |
|---|---|---|
| A shorted 12 V pair must not blow F1 | Short the 12 V wire (green/white, contact 3) against ground (contact 6), once at the controller's jack and once at the far end of the cable. Hold each short for 100 s; measure the RMS current in the 24 VAC input wire with a clamp meter meanwhile | F1 is whole, and the 12 V come back after the short is removed (if not by themselves, after the transformer was off for some minutes). Whether F3 trips or the converter keeps retrying, both are allowed ([specification](controller-spec.md#12-v-bus-output)). The input current stays below 0.7 A apart from moments; more than that for seconds is a reason to look again at F1's rating |
| F2 trips on a short of the 24 VAC pair and resets | Open a valve, so that the relay is closed. Short the 24 VAC pair (contacts 1 and 2) near the controller, then at the far end of the cable. Record the current in the fused wire with a clamp probe on an oscilloscope | Near: the current falls from amperes to some tens of milliamperes while the relay is still closed: that is F2 tripping, not the relay or a collapsing supply. Typically within about 0.1 to 0.4 s at 14 to 8 A; the datasheet guarantees only 6.3 s at 3.75 A (RXEF series, p. 2). Then the relay opens within about 3 s. Far: the cable limits the current; F2 may not trip, and the monitors report the short. After the short is removed and a minute has passed, a valve opens again |
| F2's heat at C4 | Right after the near short, read the surface temperature of F2 and of the reservoir capacitor C4 beside it with an infrared or contact thermometer | C4 is no more than a few kelvin warmer than the other three capacitors. F2's temperature is recorded. A tripped F2 for longer needs two faults at once, welded relay contacts and a lasting short, and is accepted (C1 to C4 are rated up to 105 °C, Lelon VZH series, p. 1) |
| Relay and jack survive the pulse | After the near shorts: transformer off, reservoir discharged (test pads R+ and R−). With the relay off, measure across each normally open contact, K1 pins 11–14 and 21–24, with a multimeter; then switch a valve on and off a few times; look at the jack's contacts 1 and 2 and the plug | Both contacts open with the relay off: U5 cannot see one welded pole while the other opens. The relay switches every time. No marks of burning on the contacts |

What it changes:

- **Specification and schematic:** two other parts, no new net; done on 2026-12-18. F1 has KiCad's
  fuse symbol now, F2 keeps the symbol of a resettable fuse. Both pages were signed off, so both need
  the owner's sign-off again.
- **Layout:** F1 gets the land pattern of the 443 series (body 10.1 × 3.1 mm) at its place. F2 is 10.2 × 3.0 mm and
  15.2 mm high (RXEF, p. 5); it goes to the place of the former F2. The tracks there
  are drawn again, fabrication data and the turn check are redone; done on 2026-12-18
  ([`controller-layout.md`](controller-layout.md#f1-and-f2-rated-for-ac)). For F1 Littelfuse
  recommends copper of 100 µm and tracks of 10 mm, or a body below 80 °C at 25 °C in normal operation (443 series,
  p. 3). That is written for the rated current: at 1 A the fuse drops 234 mV (p. 1) and turns about 0.23 W into heat.
  Here it carries 0.16 A typically and 0.6 A at most, 5 and 65 mW with 0.18 Ω, so the tracks of the AC class are
  enough.
- **Enclosure:** no change expected. The board may be 18 mm high, and the relay has 15.8 mm already. The collision
  check confirmed it with the new parts on 2026-12-18, with F2's leads cut to 2.5 mm below the board. F2 is hot while tripped (typically 0.92 W) and needs distance to the lid and the capacitors. After the owner's review of the
  layout F2 moved away from the terminal block's push buttons, to 4.8 mm from C4 ([layout](controller-layout.md#f1-and-f2-rated-for-ac)).
- **Cost:** $1.02 more parts per board, one more extended type ($3.07), two more through-hole joints: about
  $5 for two assembled boards, $8 for five.

Alternatives that were considered for F2:

| Alternative | For | Against |
|---|---|---|
| RXEF075 with a SMBJ48CA across it | Keeps the surge on F2 at about 77 V | A new fault, see above; more than the risk calls for |
| LVR055S (C1562081, $1.00) | Higher voltage: 240 V AC/DC in operation, 20 A at 135 V (SCD25565, 2016, p. 1) | Holds 0.55 A and may take 26 s at 2.75 A. 21.7 mm high: the box grows from 31 to 38 mm (a trial with a block passed the collision check). Codex found a later series sheet that gives this type only 120 V; it could not be fetched here |
| A one-time fuse as well | Flat, rated 250 V AC | A short on the cable near the shed ends with a soldering iron: against C8 |
| Keep the BSMD2920 and test it | No change | A test shows how one part behaves, not what the series is rated for |

#### Review of this section

Codex checked the calculation and the first proposal against the datasheets on 2026-12-17. It confirmed the
topology, the case of opposite surges and that the order has to wait.

| Finding | Result |
|---|---|
| LVR055S, first proposed for F2: too slow, conflicting voltage ratings, 20 A limit too close | Right. The RXEF075 replaced it |
| AC ratings were turned into impulse ratings | Right, removed. The gap is stated for both |
| The temperature coefficient of the TVS belongs to the breakdown voltage, not to the clamp level | Right, corrected |
| Missing case: F1 or D1 open while F2 is tripped | Right, added |
| A short on the 12 V pair may blow the one-time F1 | Open, a test at the bring-up. By estimate F3 trips first |
| Second round: trip times read from the wrong curve; the diode across F2 can let an existing short flow again | Right, corrected; the diode was dropped afterwards. Codex called the version with the diode a reasonable basis for the decision |
| 3 s hold only for faults the controller detects | Right, corrected |
| The fuse of the node and F2 do not trip in a guaranteed order; a short far away with the spare pair in parallel draws 2 A, not 0.9 A | Right, and true of the signed-off design too. With the RXEF075 both concerns stay. Its hold and trip currents are those of the former BSMD2920, its trip times are not, so the order can change |

#### Review of the replacement

Codex checked the change in source, footprints, parts list and both pages against the two datasheets on
2026-12-18. It confirmed the nets, symbols, part numbers, the land pattern of F1, every rating and trip time cited,
the short-circuit currents, the part counts and the cost. It found no reason to reopen the decision against an
extra diode.

| Finding | Result |
|---|---|
| The leads' offset across F2's body was compared with dimension H, which is the body's thickness; the datasheet gives none | Right. The footprint keeps JLCPCB's 1.2 mm; the page says that it is not from the maker |
| F2's courtyard was the largest body itself, without clearance | Right, now 0.25 mm around it |
| The surge example of 85 V used the 1 Ω of the resettable F1 | Right. 79 V with the new F1; the range is 79 to 160 V |
| F1's thermal recommendation left out the copper thickness, and the full load was not considered | Right, both added. The recommendation is written for the rated current; at most 65 mW here |
| F1's full load: 0.59 to 0.61 A by Codex's model at U1's full 6 W, not 0.55 A | Taken as 0.55 to 0.6 A; below the 0.7 A allowed at 60 °C either way |
| "Today's part" still meant the BSMD2920 in five places | Right, corrected |
| Nominal, maximum and typical values were not marked as such | Right, marked |
| `controller-layout.md` still has the old parts list and order | Right; that page follows with the layout |

## Handed to the layout

What became of each point is in [`controller-layout.md`](controller-layout.md); this is the list as it was
handed over.

- Net classes, the 3 mm between the sides and the isolation gap
  ([specification, "Layout rules"](controller-spec.md#layout-rules)) are not in the source yet.
- The drain resistors bridge the barrier in two steps. Each 1206 body leaves 1.8 mm between its
  pads, 3.6 mm in total, so their middle nets (`DRAIN_1`, `DRAIN_2`) need an exception from the 3 mm
  rule. The 1808 capacitors have pads with a gap of 3.0 mm, set for that rule (KiCad's pattern has
  2.6 mm).
- The pads of an open solder jumper (JP1, JP2) are 0.3 mm apart, the AC class asks for 0.6 mm. The
  node's rule "solder jumper gap" covers it.
- LEDs: Everlight's pin 1 is the anode, pad 1 of the footprint the cathode. The note for the
  assembly preview is in [`valve-node-layout.md`](valve-node-layout.md).
- Footprints that differ from the maker's land pattern and need a decision there:

  | Part | Footprint | Maker |
  |---|---|---|
  | F1, F2 | Gap 4.85 mm, pads 1.93 × 5.45 mm | Gap 4.60 mm, pads 2.0 × 5.3 mm (BHFUSE, p. 7). Settled on 2026-12-18: both parts are replaced, F1 has the maker's land pattern, F2 is through-hole |
  | BR1 | Pads 2.0 × 1.1 mm, rows 6.2 mm apart | Pads 1.84 × 1.2 mm, rows 6.0 mm apart (MDD, p. 3) |
  | L1 | Gap 3.6 mm, pads 3.2 mm high | Gap 3.7 mm, pads 3.5 mm high (cjiang) |
  | U1 | Holes 1.2 mm | Holes 1.0 mm (YLPTEC, p. 5) |
  | J1 | Holes 1.5 mm | 1.4 mm, +0.1 (Kefa) |

- 3D models of the fetched footprints other than J1 are not checked yet: look at each in a render.
- Polarity or pin 1 marks on the silkscreen for U1 to U6, BR1, C1 to C4, K1, J3 and every diode and
  LED. The fetched footprints bring silkscreen of their own that has to be looked at.
- D2, D5 and D6 sit at the bus jack, before any other part on their nets; U6 at the USB socket; C15
  at the input pins of U1; C10 at pin 3 of U2.
- Pins of the module may be swapped if routing asks for it, except USB, GPIO8, GPIO9, and GPIO1,
  which has to stay an analogue input.

## Open points

| Point | Needed for | Who, when |
|---|---|---|
| Stock of the converter module U1, 272 pieces | Order | Before the order. The second source needs a pin comparison first ([specification](controller-spec.md#part-selection)) |
| Do the two capacitors across the barrier keep the noise on the bus cable low enough? The maker's circuit also has a choke, which the board does not | RS485, Wi-Fi reception | Bring-up, with an oscilloscope |
| Does F2 trip and reset with a short on 24 VAC? Does F1 survive a short on the 12 V pair? Do relay and jack survive the pulse? | 24 VAC side | Bring-up, [tests](#tests-at-the-bring-up) |
| The points listed in the specification's "Open points" | | unchanged |
