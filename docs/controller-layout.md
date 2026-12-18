# Controller: layout and fabrication data

The third of three hold points for the controller, together with the box
([`controller-enclosure.md`](controller-enclosure.md)). Only the owner orders, and only after the test
fit.

Status: waiting for the owner's sign-off. Written on 2026-12-17, [routed anew](#routed-anew-with-the-current-router)
the same day. On 2026-12-18 the fuses F1 and F2 were replaced by types rated for AC
([below](#f1-and-f2-rated-for-ac); reasons in
[`controller-schematic.md`](controller-schematic.md#f1-and-f2-at-24-vac)).

The circuit is in [`controller-spec.md`](controller-spec.md) and
[`controller-schematic.md`](controller-schematic.md). This page says where the parts sit and why, how
24 VAC is kept away from the logic, what was checked, what the order costs and how it is placed.

![The board](images/controller-layout-angle.png)

## What to review

One command builds everything: `make all BOARD=controller`.

| Output | Command | File |
|---|---|---|
| Renders: top, bottom, at an angle | `make render BOARD=controller` | `build/controller/render-*.png` |
| Copper by net class, both layers | `make plots BOARD=controller` | `build/controller/plots/classes.svg` |
| Copper per side, assembly drawing with reference designators | same | `build/controller/plots/copper-*.svg`, `assembly-top.svg` |
| 1:1 print of the board for a test fit | same | `build/controller/plots/controller-1to1.pdf` |
| Design rules check | `make drc BOARD=controller` | `build/controller/drc.rpt` |
| Gerber and drill files, JLCPCB BOM and placement file, board STEP | `make fab BOARD=controller` | `build/controller/fab/` |
| Board in the box, pictures and collision check | `make enclosure collide BOARD=controller` | `build/controller/views/`, terminal |

Sources: [`layout.py`](../boards/controller/layout.py) (every position, every rule, every scripted
track), [`mech.json`](../boards/controller/mech.json) (outline, holes, connector positions),
[`tools/kilayout.py`](../tools/kilayout.py) and [`tools/gridroute.py`](../tools/gridroute.py).

## Where the parts sit

![Top view](images/controller-layout-top.png)

100 × 70 mm, two layers, every part on the top side.

| Area | Parts | Why there |
|---|---|---|
| Right half | Terminal block, fuses F1 and F2, TVS D1, rectifier, the four reservoir capacitors, relay contacts | The 24 VAC side. The current goes up from the terminal block through fuse, TVS and rectifier to the reservoir, and left from F2 through the relay to the jack |
| On the boundary, x = 50 mm | Converter module U1, relay K1, optocoupler U5, the drain resistors, the capacitors C20 and C21, the bus jack | The only parts with a pin on each side |
| Lower edge | USB socket, bus jack, terminal block | All cables leave downwards |
| Between USB socket and jack | 12 V fuse, TVS and diode, RS485 TVS, transceiver | Each TVS is the first part behind the jack on its net |
| Upper left corner | ESP32-C3 module, its antenna over a notch in the board | As far from relay, converter module and cables as the board allows |
| Below the module | 3.3 V converter U2, LEDs, buttons | |

**Logic on the left, 24 VAC on the right.** The specification's sketch has it the other way round. The
jack decides it: with its opening down and its parts on top, its contacts 1 and 2 (24 VAC) are on the
right and 7 and 8 (RS485) on the left. The other way round, every wire of the bus cable would cross the
boundary once.

**The antenna's notch.** Espressif asks for the antenna to stand outside the board, its feed point at a
board corner, and for 15 mm without copper or parts beside it (ESP32-C3-MINI-1 datasheet v2.3,
figure 10-1, p. 35). The board is cut out by 34.8 × 5.3 mm under and beside the antenna. The mounting
hole of that corner moved 26 mm down the left edge.

## 24 VAC and logic

![Copper by net class](images/controller-layout-classes.png)

The rules of the specification ("Layout rules") are design rules in
`boards/controller/eda/controller.kicad_dru`, written by `layout.py`. KiCad's DRC checks them on every
run:

| Rule | Value | How it is met |
|---|---|---|
| 24 VAC to anything else | 3.0 mm | The ground zones end at x = 48.4 mm, the reservoir's zones begin at 51.6 mm |
| Inside the 24 VAC side | 0.6 mm, tracks 0.8 mm | Fused paths 1.0 to 1.5 mm, reservoir as a zone on each layer: + on top, − below. A rule of its own besides the net class, because KiCad prefers a zone's own setting to the class ([review](#what-the-review-changed)) |
| No copper in the isolation gap, either layer | 3 mm strip, 12.2 mm wide under the relay, 7.2 mm under the optocoupler | Only the middle nets of the drain resistors lie in it |
| Drain resistors, middle net | 1.5 mm to either side | Each body has 1.8 mm between its pads, 3.6 mm in a row |
| Bus power | 0.8 mm | +12 V from fuse to jack, ground from the jack to the TVS |
| Ground zones on the logic side only | | Two zones, top and bottom |

### Exceptions

| Where | Value | Smallest distance on the board |
|---|---|---|
| 24 VAC to logic, both items inside the jack | 0.4 mm | 0.64 mm (pads of contacts 1 and 3). The same as on the valve node |
| Spare wire 2 past 24 VAC contact 1, both on the 24 VAC side | 0.3 mm | 0.35 mm. The contact is in the jack's front row; its track goes round contact 1 on the bottom layer, 0.8 mm wide, between the contact and the jack's peg |
| At the open jumpers JP1 and JP2 | 0.2 mm between the pads, 0.3 mm to tracks | 0.3 mm, KiCad's pattern |

The valve node lets a 0.2 mm track of spare wire 2 pass 0.22 mm beside the ground pin. The controller does
not need that: no 24 VAC copper comes closer to the logic than the jack's own contacts.

### Surge paths

| Pair | Path |
|---|---|
| 24 VAC input | Terminal block, F1, then through the pad of D1 to the rectifier. D1 sits between the fused wire and the other wire |
| 24 VAC at the jack | Jack, 5 mm to the pads of D2, then the relay. The monitor, the drain resistor and the jumpers branch off behind D2 |
| +12 V | Jack, 18 mm of 0.8 mm track round the jack's peg, pad of D5, then fuse F3. D5's ground pad goes to the jack's ground contact over 0.8 mm copper, with three vias into the ground zones |
| RS485 | 9 to 10 mm from the jack to the pads of D6, its ground pad on two vias; the transceiver and the bias behind it |

## The 3.3 V converter

After TI's layout guidelines (SLUSEA4D, 12.1): input capacitors, VIN and GND pins on one line on the top
layer, the 100 nF capacitor 2 mm from the pins, five ground vias beside them. The switch node is 4.5 mm
long and 0.8 mm wide, under no signal. The feedback divider sits on the other side of the chip from the
inductor and has its own wire to the output capacitors; the supply of the transceiver starts there
separately. No logic track runs below the inductor.

## The logic side

`layout.py` draws 24 VAC, supplies, the converter, the USB pair and the long signals by coordinates; the
grid router ([`toolchain.md`](toolchain.md), "Routing") connects the rest.

- The **USB pair** runs side by side on the top layer, 0.25 mm wide, from the socket through U6 to the
  module, 63 mm. Ground lies under it except where signals cross on the bottom layer, at a right angle; the
  widest crossing is the 6 mm of the four lanes below the module.
- The **bus voltage's** filter capacitor sits at the module's analogue input.
- Transmit, receive, driver enable and relay run as **four lanes on the bottom layer** around the
  converter. The two slow inputs, bus voltage and 24 VAC monitor, run down the left side.
- **No pin of the module was swapped**; the specification's assignment stands.

## Routed anew with the current router

The owner decided on 2026-12-17 that the controller is routed with the current `tools/gridroute.py`. Commit
ac05d56 had rewritten the router's search for speed. Costs and rules are the same as before, but among paths
it rates equally it looks at another one first. `layout.py` did not change, yet `make all` no longer produced the
committed board. The board is now the output of the current router; nothing was moved by hand. Proof of the cause:
the old router with only the new order among equals draws exactly the new board.

Compared through pcbnew, old board against new:

| | Before | Now |
|---|---|---|
| Footprints, pads, nets, silkscreen, solder mask, paste, zone outlines, BOM, placement file | | the same |
| 24 VAC side: tracks, vias, zone fills | | the same |
| Track segments | 658 | 662: 18 gone, 22 new |
| Vias | 139 | 140: 4 gone, 5 new |
| Ground fill, top | 1,875.8 mm² | 1,871.7 mm² |
| Ground fill, bottom | 2,532.5 mm² | 2,534.2 mm², still one piece |

Three nets changed, in two places, both on the logic side:

| Net | What changed | Consequence |
|---|---|---|
| +3V3 at the transceiver U4 | The supply ran on the top layer up to pin 8. It now dives to the bottom layer for 1.8 mm, over the vias (35.8, 48.1) and (36.8, 49.1), and comes back up 1 mm before the pin | Two vias more in the supply of U4. Its capacitor C16 still sits on the pin, on the top layer, unchanged |
| BUS_A | The branch from U4 to test pad A ran on the bottom layer. It now runs on the top layer for most of its way. In the line from U4 to the TVS D6 one via moved by 0.4 mm | The way from U4 to the jack is as long as before |
| LED | The via below the module's pin 16 moved by 0.6 mm, to 0.28 mm from the USB pair (0.69 mm before) | 2.3 mm² of ground on the top layer between the module's vias and the USB pair are gone: a strip of 5 mm whose only connection was where the via is now. The ground under the pair is as before |

![The changed copper, before and now](images/controller-layout-reroute.png)

Distances, measured between the copper outlines of both boards:

| Distance | Rule | Before | Now |
|---|---|---|---|
| 24 VAC to logic | 3.0 mm | 3.00 mm (pads of C20 and C21) | the same |
| 24 VAC to logic inside the jack | 0.4 mm | 0.64 mm | the same |
| Middle nets of the drain resistors to either side | 1.5 mm | 1.50 mm | the same |
| Changed copper to the nearest 24 VAC copper | 3.0 mm | 10.5 mm | 10.5 mm |
| Changed copper to other nets | 0.2 mm | 0.20 mm (ground zone) | 0.20 mm (ground zone; via (36.8, 49.1) to the ground track at U4) |

KiCad's DRC reports 0 violations and 0 unconnected pads.

Codex (`codex exec`, read-only) compared both boards on 2026-12-17 and recommends keeping the new routing:

| Finding | Result |
|---|---|
| Two more vias in the supply of U4 in front of C16; the way from C16 to pin 8 is uninterrupted on the top layer | Accepted |
| BUS_A runs 4.9 mm more on the top layer, at the same total length | Accepted, 9600 baud |
| LED via closer to the USB pair, 0.28 mm | Accepted, the rule is 0.2 mm |
| Two parallel +3V3 tracks beside the module (x = 9.20 and 9.75 mm, y = 10.5 to 13.6 mm) are 0.15 mm apart, at the bend above 0.06 mm. JLCPCB asks for 0.25 mm on the same net | Right, and older than this change. Harmless if the gap closes, since both are +3V3. In [Open points](#open-points) |

Deleting the board and running `make all BOARD=controller` twice gave the same board both times: pads, tracks, vias
and the area of every zone. The valve node, whose boards are ordered, was checked the same way: the current router
reproduces its committed board exactly, so nothing changed there.

## F1 and F2 rated for AC

On 2026-12-18 F1 became a Littelfuse 0443001.DR (1 A slow-blow, 250 V AC, surface-mount) and F2 a Littelfuse
RXEF075 (resettable, 72 V AC, through-hole), after the owner signed the change of specification and schematic off.

| | Before | Now |
|---|---|---|
| F1 | BSMD2920, 2920 package, at (81.4, 43), turned by 90° | 0443001.DR at the same place. Its pads reach 6.3 mm from the centre instead of 4.35 mm; the track to D1 starts 1.3 mm higher |
| F2 | BSMD2920 at (78, 51) | RXEF075 at (78, 51.5), 0.5 mm lower, so that its body keeps clear of F1's pad. Its pads are 5.0 mm apart and 1.2 mm across the body; the one towards the relay sits 0.9 mm further right than before, and the track's two vias moved with it |
| Track from F2 to F1 (AC_IN_A) | Straight up | Up, then 45° to F1's pad, 0.9 mm to the right |
| Everything else | | the same: compared through pcbnew, 9 track segments are gone and 10 new, all on AC_IN_A, AC_F1 and AC_F2, and 2 vias moved. The logic side, every other 24 VAC track and the zone outlines are unchanged |

**Height and heat.** F2 stands 15.5 mm high in its 3D model (15.2 mm in the datasheet, RXEF series p. 5), below
the relay's 15.8 mm; 2.5 mm are left to the lid. Tripped, it turns typically 0.92 W into heat (p. 2). It stays tripped only
while the relay is closed: U5 reports the missing voltage and the relay opens within about 3 s
([specification](controller-spec.md#faults-on-the-24-vac-side)), and if the module hangs, its watchdog restart opens the
relay. Around it: F1's body 2 mm away, the terminal block 2.8 mm, D1 6 mm, the nearest reservoir capacitor more
than 15 mm. F1 carries 0.16 A typically and turns 5 mW into heat.

**F2's leads.** The RXEF075 comes with leads of at least 7.6 mm below the kink its body sits on (p. 5). As fetched, its 3D model ended
6.2 mm below the board, and the collision check found the leads in the floor of the box, which allows 4 mm. JLCPCB cuts
leads in its through-hole process; the length is not stated, so the order asks for at most 2.5 mm
([Ordering](#ordering), step 5), and the leads are measured on arrival (step 7). The model in `lib/` is cut there, as the other through-hole parts are, and the box
does not change.

**Turns.** Both footprints are JLCPCB's own (fetched from EasyEDA); F1's pads moved inwards by 0.025 mm each, around the
same centre. Both are symmetric about their centre, so a turn by 180° looks the same: no correction in
`lib/jlcpcb-parts.csv`. Neither fuse has a polarity.

**Review.** Codex measured both boards, the placement file and the board STEP on 2026-12-18. It confirmed pads, nets,
the changed tracks and vias, that nothing else changed, the turns, F2's 15.5 mm above and 2.5 mm below the board, the
distances above, the cost and the order's remark. What it found:

| Finding | Result |
|---|---|
| The short-circuit tests at the bring-up were unsafe as written | Right. A switch rated for 16 A AC, safety glasses, limits after which the test stops ([tests](controller-schematic.md#tests-at-the-bring-up)) |
| U5 cannot show a welded relay: one welded pole is enough to keep 24 VAC away | Right. Both contacts are measured with the transformer off |
| U5 losing the voltage does not show that F2 tripped | Right. The test records the current |
| The 12 V test required F3 to trip; the specification allows the converter to keep retrying | Right, both pass now |
| The lead length is only asked for | Right. The leads are measured on arrival, and cut if longer than 4 mm |
| F1's pads and F2's moved pad were described wrongly | Right, corrected |
| Figure 5 gives the lead offset as H, 1.17 mm | Not adopted as a fact: in its first review Codex read H as the body's thickness. The drawing puts the leads at the faces of the body, which supports about 1.17 mm |
| J3's four shield tabs are through-hole joints too | Not changed: J3 is placed and soldered with the surface-mount parts, not charged per through-hole joint |

## Silkscreen

Function labels instead of reference designators, as on the valve node: LEDs, buttons, test pads, fuses
with their rating, both connectors with a warning, and the line LOGIC | 24VAC along the boundary. Every
polarised part shows its orientation ([list](#ordering), step 4).

## Checks

| Check | Result |
|---|---|
| KiCad DRC, all severities, with the rules above | 0 violations, 0 unconnected pads |
| Each of these can fail (`make selftest`): a ground track 2.3 mm from 24 VAC, a track of the reservoir's minus on the copper of its plus, a track in the isolation gap, a track under a screw head | reported |
| Board STEP, plugs and cables against the box | no overlap ([enclosure](controller-enclosure.md#checks)) |
| Height: 15.8 mm above the board, 2.5 mm below | limits 18 and 4 mm. F2 15.5 mm, its leads 2.5 mm if cut as asked |
| Every populated part has an LCSC number (`make fab`) | 41 BOM lines, 75 placements |
| JLCPCB's own footprints laid onto ours, pad by pad, for 23 parts | four needed a turn, see [below](#fabrication-data) |
| Stock at JLCPCB, 2026-12-17; F1 and F2 on 2026-12-18 | all in stock. Fewest: the converter module U1 with 294, F1 with 1,611, the capacitors C1 to C4 with 1,956 |

## What the review changed

Codex (OpenAI, `codex exec`, read-only) measured the board and read the fabrication files on 2026-12-17. It
recommended to hold the order. Each finding was checked. A second round the same day measured the changed
board and found no defect that stands against the order; what it left open is in the table.

| # | Finding | Result |
|---|---|---|
| 1 | The reservoir's copper came within 0.25 mm of the opposite pole; the class asks for 0.6 mm, and DRC said nothing | Right. A zone's own clearance (0.15 mm by default) goes before its net class in KiCad 10.0.1. The zones have 0.6 mm now, an explicit rule checks it, and `make selftest` proves the rule |
| 2 | Monitor, drain resistor and jumpers hung on the jack's contacts in front of the TVS D2 | Right. They branch off behind it |
| 3 | An open via in the pad under U4 draws the solder away | Right. Two vias beside the pad |
| 4 | The USB pair ran above the four signal lanes, without ground under it | Right. The pair moved to the left of them. Below the module it still crosses them once, 6 mm without ground under it: accepted for full speed USB |
| 5 | The converter's feedback shared its wire with the transceiver's supply | Right. Its own wire |
| 6 | The filter capacitor of the bus voltage was 60 mm from the analogue input | Right. Moved to the input. The divider stays at the bus |
| 7 | Spare wires 0.5 mm wide, with a neck of 0.2 mm | Right for the pair: 0.8 mm throughout. The branch to the drain resistors stays 0.5 mm; it carries microamperes |
| 8 | No pin 1 mark on J1, J2, J3; those of U1 and K1 lie under the part | Right. Dots beside all five |
| 9 | Seven parts have no 3D model and were missing in the collision check | Right. They are blocks now, `make collide` fails if a part is in neither, and the tipping lid is checked against the populated board |
| 10 | Capacitors 0.2 mm apart and 0.2 mm from the board edge | Right. 0.5 mm apart, 1.1 mm from the edge |
| 11 | Slots of the USB socket 0.6 mm wide, in JLCPCB's library 0.8 mm | Not changed. The maker's drawing has 0.60 mm. It also has the board edge closer to the pegs, so the socket moved |
| 12 | Long ways at the transceiver's capacitor, long surge returns | The capacitor is on the pin directly, with two ground vias. The returns stay, 11 mm from D6 to the jack's ground contact: the surge test shows whether that is enough |
| 13 | The model of the plug has no latch; the lid was checked against the connectors only | Lid: see 9. The latch is for the test fit with a real plug |
| 14 | JLCPCB could put a process rail into the notch | Not found in its rules. A remark goes with the order |
| 15 | Temperatures and the fuses' behaviour are calculated | Bring-up, as before |

## Deviations

| # | Before | This layout | Reason |
|---|---|---|---|
| 1 | Transceiver THVD2410DR in an SO-8 package | THVD2410DRBR, the same chip in a VSON-8 of 3 × 3 mm (C5215923) | JLCPCB had no THVD2410DR left on 2026-12-17. Pins and ratings are the same; the thermal pad goes to ground (TI SLLSF20B, pin functions) |
| 2 | 24 VAC on the left | On the right | The jack's contacts |
| 3 | Rectangular outline, holes in the corners | A notch at the antenna, one hole moved | Antenna |
| 4 | Footprint of the reservoir capacitor as fetched | Silkscreen outline drawn in by 0.1 mm, a stray circle removed, 3D model set upright | The outline touched pads. The model lay on its side; the collision check had passed with it |
| 5 | Module footprint as fetched | Silkscreen around the antenna removed | It was drawn over the notch, outside the board |
| 6 | USB socket, KiCad's footprint | Silkscreen ends inside the board edge; the socket stands 0.45 mm over it | DRC; the maker's drawing puts the edge 5.79 mm from the pegs |
| 7 | BR1, L1, U1, J1: land patterns differ from the maker's ([schematic](controller-schematic.md#handed-to-the-layout)); F1 and F2 did too until they were replaced on 2026-12-18 | Kept | Differences of 0.1 to 0.3 mm. KiCad's are the IPC patterns for reflow; the fetched ones are the patterns JLCPCB's library uses for the same part. The holes of U1 and J1 are larger than the pins need, not smaller |
| 8 | Footprint of the rectifier as fetched | 3D model turned by 180° (rotation 270° instead of 90°) | The model showed + and − at the lower edge, away from pins 1 and 2 and the silkscreen dot (MDD MB1S thru MB10S, Rev. 2024A2, p. 1). Pads, silkscreen and the placement file were right and did not change |
| 9 | 3D model of F2 as fetched, leads 6.2 mm below the board | Leads cut 2.5 mm below the board | The length JLCPCB is asked for ([above](#f1-and-f2-rated-for-ac)) |

## Fabrication data

`make fab BOARD=controller` writes to `build/controller/fab/`:

| File | Content |
|---|---|
| `controller-gerbers.zip` | Copper, mask, paste, silkscreen, outline, drill files for plated and unplated holes |
| `controller-bom-jlcpcb.csv` | 41 lines with LCSC numbers |
| `controller-cpl-jlcpcb.csv` | 75 placements, all on the top side |
| `controller.step` | The populated board, used by the collision check |

**Turns in the placement file.** JLCPCB places a part by its own footprint. Those footprints were
fetched from EasyEDA and laid onto ours pad by pad, the method that the valve node's order proved
([`valve-node-layout.md`](valve-node-layout.md), "Check before the order"). Corrections in
`lib/jlcpcb-parts.csv`: AO3400A 180°, TPS62933 180°, USBLC6-2SC6 270°, relay HF115F 90°; the PSM712 and
the optocoupler had theirs from the valve node.

### Ordering

At jlcpcb.com, by the owner:

1. Upload `controller-gerbers.zip`. Keep what JLCPCB reads from it (2 layers, 100 × 70 mm) and choose:
   FR-4, quantity 5, single PCB, 1.6 mm, any colour, lead-free HASL, 1 oz, tented vias, "Mark on PCB" left
   empty.
2. Switch on PCB Assembly: Economic, top side, the number of boards to assemble ([cost](#cost-estimate)),
   and "Confirm Parts Placement".
3. Upload `controller-bom-jlcpcb.csv` and `controller-cpl-jlcpcb.csv`. All 41 lines have to be matched.
   JLCPCB lists as not placed: H1 to H4, JP1, JP2, TP1 to TP12. That is correct.
4. In the placement preview look at every polarised part:

   | Part | Has to show |
   |---|---|
   | U1 converter module | Its two input pins on the right, towards the capacitors; pin 1 at the dot |
   | K1 relay | Its two coil pins on the left; the dot is above the first |
   | U5 optocoupler | Pin 1 at the lower right, at the dot |
   | U3 module | Antenna at the upper edge, over the notch |
   | U2, U4, U6, Q1 | Pins on the pads, pin 1 at the mark |
   | BR1 rectifier | Seen with the terminal block and the jack at the lower edge: the two pins on the upper side are + (upper right, beside the silkscreen dot) and − (upper left); the two AC pins (~) are on the lower side. The + on the body and JLCPCB's pin 1 mark sit at the upper right. + at the lower left with ~ on top is the part turned by 180° |
   | C1 to C4 | Bevelled corners of the base at the +: down on C1 to C3, up on C4. The black band on the can is − |
   | D3, D4, D7, D8, D5 | Band at the bar of the silkscreen |
   | D6 | Single pin up |
   | D9 to D11 LEDs | Cathode at the bar. JLCPCB's magenta dot marks the anode |
   | J1, J2, J3 | Openings down, at the board edge; each has a dot on the side of contact 1 |

   A part that shows turned is rotated in the preview; the correction goes into
   `lib/jlcpcb-parts.csv` afterwards. D1, D2 and the fuses have no polarity.
5. Through-hole parts (U1, K1, J1, J2, F2): JLCPCB solders them; accept the fee. In the remark field: "U3's antenna
   overhangs the notch in the upper left corner. Keep process rails, tabs and neighbouring boards out of
   the notch. F2 (RXEF075): cut its leads to at most 2.5 mm below the board."
6. Check the quote against the estimate below, then pay.
7. When the boards arrive, measure F2's leads below the board. Longer than 4 mm, they are cut to 2.5 mm with side
   cutters before the board goes into the box.

## Cost estimate

One controller is needed; a second is the spare. JLCPCB makes at least five bare boards. Fees as for the
valve node ([source](valve-node-layout.md#sources)), part prices from JLCPCB's catalogue on 2026-12-17.
US dollars, without shipping and import VAT. F1 and F2 at their prices of 2026-12-18.

| Item | 2 of 5 assembled | 5 assembled |
|---|---|---|
| Bare boards, five, 100 × 70 mm, 2 layers; lead-free HASL assumed at $3 | 5 | 5 |
| Set-up 8.18, stencil 1.53, placement confirmation 0.45 | 10.16 | 10.16 |
| Extended parts: 20 types × 3.07 | 61.40 | 61.40 |
| Surface-mount joints: about 240 per board × 0.0016 | 0.77 | 1.92 |
| Parts, about $21 per board | 42 | 105 |
| Through-hole soldering: 3.58 per order, 29 joints per board × 0.0164 | 4.53 | 5.96 |
| **Sum** | **about 124** | **about 189** |

With shipping ($15 to $25 assumed) and 19 % import VAT: about $165 to $180 for two, $245 to $255 for five. The
replaced fuses add about $5 for two and $8 for five: $1.02 more parts per board, one more extended type and two
more through-hole joints.
Whether JLCPCB offers two assembled boards out of five is shown in its order form; it was not looked up.

The converter module ($6.10), the Wi-Fi module ($3.11) and the relay ($2.84) are 60 % of the parts. Not in
the sum: transformer, RJ45 plug, screws, inserts, filament.

## What does not hold up yet

1. **No board of this design exists.** Footprints, rectifier polarity and converter are checked on paper.
2. **The corrections of four turns are calculated**, not seen. The preview is the check.
3. **F2's lead pattern across the body (1.2 mm) is JLCPCB's.** The maker names no such dimension; its drawing suggests
   about 1.17 mm. Whether its leads are cut to 2.5 mm is asked in the order, not confirmed: step 7 of the order checks it.
4. **Stock of U1 is thin.** With fewer than the boards need, the order waits; a second source has another
   pinout to be compared first ([specification](controller-spec.md#part-selection)).
5. **Bottom ground is not whole.** The four lanes cut it between module and transceiver. Both ends are
   tied to the top zone by vias.
6. **Wi-Fi range, heat in the closed box and noise of the converter module on the bus** show only at the
   bring-up.
7. **No reference designators on the board.** Fault finding needs the assembly drawing.

![Assembly drawing](images/controller-layout-assembly.png)

## Open points

| Point | Needed for | Who, when |
|---|---|---|
| Sign-off of layout, box and fabrication data with the replaced F1 and F2 | Order | Owner |
| Two +3V3 tracks beside the module 0.06 to 0.15 mm apart ([found](#routed-anew-with-the-current-router)): join or separate them | Tidiness, not function | Not done with F1 and F2: it changes what the grid router draws on the logic side, which then has to be compared and reviewed again. Before a next revision |
| Test fit with a printed box ([steps](controller-enclosure.md#test-fit)) | Order | Owner |
| How many boards to assemble | Order | Owner |
| Turns in JLCPCB's preview | Order | Owner, while ordering |
| Stock of U1 | Order | Right before the order |
| The points listed in the specification's and the schematic's "Open points" | | unchanged |

## Sources

| Document | Used for |
|---|---|
| Espressif, *ESP32-C3-MINI-1 & MINI-1U Datasheet* v2.3, figure 10-1, p. 35 | Antenna at the board edge |
| Texas Instruments, *TPS62933*, SLUSEA4D, 12.1 | Placement around the converter |
| Texas Instruments, *THVD2410, THVD2450*, SLLSF20B | Pins of the VSON-8 package, TVS placement |
| JLCPCB, assembly price page and parts catalogue, as in [`valve-node-layout.md`](valve-node-layout.md#sources) | Cost |
