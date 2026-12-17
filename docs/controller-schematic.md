# Controller: schematic and bill of materials

The second of three hold points for the controller. The layout does not start before the owner
signed this page off, together with the schematic PDF and the bill of materials.

Status: signed off by the owner on 2026-12-17. Written on 2026-12-16, the day the owner signed the
specification off. After the sign-off the transceiver changed its package ([deviation
14](#deviations-from-the-specification)); nothing else in the circuit changed. The layout is in
[`controller-layout.md`](controller-layout.md).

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
| Every populated part has a row in `lib/jlcpcb-parts.csv` | 40 lines, 75 parts, no footprint without a part |
| Run twice, `make apply` writes the same schematic byte for byte | yes |
| Nets that touch both sides of the isolation barrier, read from the netlist | none; only U1, K1, U5, the drain resistors and the two capacitors have a pin on each side |
| Pin assignment of every part with more than two pins against its datasheet | all confirmed, see [below](#checked-against-datasheets) |
| Review by Codex against the datasheets, 2026-12-16 | every pin confirmed; its findings are [below](#what-the-review-changed) |
| Stock and class of every part at JLCPCB, 2026-12-16 | all in stock; lowest the converter module U1 with 272 |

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

40 lines, 75 parts, all on the top side. 21 lines are JLCPCB basic parts, 19 are extended parts with
a set-up fee per type. Four parts are through-hole: converter module U1, relay K1, terminal block J1
and bus jack J2. The parts for one board cost about $19 at the lowest quantity tier
(2026-12-16), without board, assembly and set-up fees.

The specification counted 16 extended types. The inductor, the 1 µF 100 V capacitor and the 1 nF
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
| F1 and F2 are rated for DC, not for AC | No change, see [below](#no-datasheet-value-for-ac). The bring-up tries a short behind each fuse |

### No datasheet value for AC

F1 and F2 have no AC value in their datasheet: BHFUSE gives 60 V and 40 A in a column headed Vdc
(BSMD2920 series, p. 1) and says nothing about AC. The other surface-mount types of this size that
were looked at (Littelfuse, Schurter) are rated for DC only as well (2026-12-17).

Resettable fuses with an AC rating exist for mains voltage, as through-hole parts. They fit worse
here. The 0.75 A types interrupt 5 to 7.5 A at most and may take 6 to 18 s to trip at 3.75 A
(Fuzetec catalogue 2020, series FRV and FRVL, 240 and 120 VAC/DC). A short on the board drives up
to 14 A RMS ([specification](controller-spec.md#transformer)); F1 and F2 are rated for 40 A and trip
within 0.3 s at 8 A.

Those series carry one number for AC and DC, 240 V for both, so the same part stands a peak of 340 V
in AC use. That supports reading a DC rating as a safe limit for the peak of an AC voltage; here the
peak is 47 V at most against 60 V. It is an argument, not a guarantee by BHFUSE.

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
  | F1, F2 | Gap 4.85 mm, pads 1.93 × 5.45 mm | Gap 4.60 mm, pads 2.0 × 5.3 mm (BHFUSE, p. 7) |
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
| Do F1 and F2 trip and reset with a short on 24 VAC? | 24 VAC side | Bring-up |
| The points listed in the specification's "Open points" | | unchanged |
