# Valve node: enclosure and board outline

The sealed box the valve node lies in, and the board outline that follows from it. The outline,
the mounting holes and the connector positions in
[`boards/valve-node/mech.json`](../boards/valve-node/mech.json) are the input to the layout.

Status: approved by the owner on 2026-11-14 as input to the layout (second version: a box the
size of a surface-mounted junction box, no cable entry for the moisture sensor). The layout
([`valve-node-layout.md`](valve-node-layout.md)) was approved by the owner on 2026-11-15. The valve wires end in a terminal block on the board
instead of two pluggable screw terminals (owner, 2026-11-15): a mated plug did not fit in front of
the board, see deviation 8. The block stands at the far side of the board and the fourth mounting
hole moved into the corner it left (owner, 2026-11-15).
The owner made a first test print on 2026-11-16. Three changes followed from it: the bosses of the
cable entries have a flat underside for the support to come off, the bores have a flat roof that
prints as a bridge ([Printing](#printing)), and the board rests on supports under the connectors
it is pressed on ([Board supports](#board-supports)). The owner printed them and did the test fit
with the 1:1 paper print of the board on 2026-11-16: it fits; the pockets under the RJ45 jacks
were mirrored and are corrected ([Board supports](#board-supports)). The water bath test is still
open. One dimension (the plug bore) is assumed until the owner
has measured it ([To measure](#to-measure)); all three are parameters at the top of
[`enclosure.py`](../boards/valve-node/enclosure.py), and one command rebuilds everything.

The requirements come from [`valve-node-spec.md`](valve-node-spec.md), "Outline and connectors"
and "Cable entries". Where this page departs from them, [Deviations](#deviations-from-the-specification)
says why.

![The closed enclosure](images/valve-node-enclosure-closed.png)

## What to review

| Output | Command | Files |
|---|---|---|
| Parts in place, for Fusion | `make enclosure BOARD=valve-node` | `build/valve-node/enclosure/*.step` |
| Parts to print, lying as they are printed | same | `build/valve-node/print/*.stl` |
| Pictures | same | `build/valve-node/views/*.png` |
| Fit of board and connectors | `make collide BOARD=valve-node` | report on the terminal |

The command takes about 40 seconds. STEP and STL files are not committed: they are 20 MB per
revision, and the model, not its output, is the source. The pictures on this page are copies of
`build/valve-node/views/`.

## The box

![Open, with the board and the programming plug on its header](images/valve-node-enclosure-open.png)

| | |
|---|---|
| Outside | 114 × 92 × 34 mm over the tightened nuts (96 mm hand-tight on new inserts); the body alone is 114 × 74 mm |
| Inside | 100 × 60 × 27 mm |
| Walls and floor | 3 mm, solid pillars in the four corners |
| Board | screwed straight into four printed standoffs, and on four supports under the connectors |
| Parts | Base, lid, gasket, three cable entries (nut, washer and insert each) |
| Hardware | 4 screws M3 × 10 for the lid, 4 heat-set inserts M3 for them (4.6 mm outside, 5.7 mm long), 4 screws M3 × 6 for the board, all stainless or brass |
| Material | ASA for base, lid, nuts and washers (PETG as fallback); TPU 95A for gasket and inserts |

Why it has this shape:

- **All three cables enter through one wall.** A cable entry with its tightened nut is 21.5 mm long. With
  entries on two opposite walls the first version was 190 mm long; with all of them on one wall
  the box is as wide as three nuts side by side (114 mm) and as deep as the board plus one entry
  (92 mm).
- **Each bus cable runs straight into its jack.** The cable is stiff and its aluminium strands
  break when bent ([`existing-system.md`](existing-system.md#cable)). The jacks sit on one edge
  of the board, each opposite its entry: the plug is pushed through the entry and into the jack
  along one line, with the nut loose. The valve wires are single flexible leads. Their terminal
  block stands at the far side of the board, behind the third entry, so that 36 mm of each wire
  are free to be held while it is pushed in.
- **14 mm between the board's connector edge and the wall.** The plug stands 9.5 mm out of the
  jack; its rear end lies just inside the wall. The jack's latch is on top (seen in the 3D model
  of the RJHSE-5080 that the footprint carries), so with the lid off it is pressed from above. To
  unplug: take off nut, washer and insert, press the latch, pull the cable out through the entry,
  the way it went in. The board stays in place.
- **Lid screws in the corners, inside the outline.** The cavity's corners are rounded with 8 mm.
  The gasket follows that curve, and each corner outside it is a solid pillar that takes a
  heat-set insert. Nothing stands out beyond the rim except the nuts.
- **The cable entries set the height.** An entry that an RJ45 plug passes through needs a thread
  of 26 mm and a nut of 33 mm. The entry's axis is at the jack's opening, the nut's lower edge
  ends level with the underside of the box, and the rim of the base lies just above the entry.
  That gives 20 mm of room above the board where the jacks need 13 mm.

## Seal between base and lid

![Section through a bus entry and the rim](images/valve-node-enclosure-section-entry.png)

A flat ring of TPU, 2.6 mm wide and 2.0 mm high, lies in a groove in the rim of the base (3.0 mm
wide, 2.5 mm deep). A ridge under the lid, 1.2 mm wide, reaches 1.0 mm into the groove and
presses 0.5 mm into the ring.

- The lid stops on the rim. How far the gasket is compressed is set by the geometry and not by
  how hard a screw is turned, and the screws cannot crush it.
- A narrow ridge and not a flat face: TPU 95A is hard for a gasket. The same screw force on a
  narrow line gives a higher pressure, and a 2 mm ring compressed over its full width would hold
  the lid open.
- The screws sit outside the gasket. No screw hole leads inside, so the heat-set inserts need no
  sealing.
- Four screws, 106 and 66 mm apart. That is far for a gasket, so the lid is 4 mm thick and
  carries a rib of 2 × 5 mm all around, just inside the wall, which keeps it flat between the
  screws and centres it in the box. Whether that is enough is one of the things the water bath
  test answers; the fix would be a softer gasket (printed with less infill) or a shallower ridge.
- The fallback, if a printed ring does not seal: a 2.5 mm round cord of silicone or EPDM fits the
  same groove; the ridge under the lid is then shortened to 0.5 mm (`TONGUE_H`).

## Cable entries

![One entry taken apart](images/valve-node-enclosure-entry-parts.png)

All three entries are the same: a threaded boss on the wall with a conical seat inside, a soft
insert, a stiff washer and a nut. Only the insert and its washer differ.

| Insert | Holes | Slit | Used for |
|---|---|---|---|
| `bus` | One, for the cable jacket | Yes, cut with a knife after printing | Each of the two bus cables |
| `valve-2` | Two, one per wire | No | A box with one valve |
| `valve-4` | Four | No | A box with two valves |
| `blank` | None | No | An entry that is not used: the second bus entry of the last node on the cable |

How it seals. The seat is a cone that narrows towards the inside by 9° per side. The insert has
the same cone and stands 4 mm out of the boss when the nut is hand-tight. Tightening the nut
pushes it in until the washer meets the tip of the boss; the cone squeezes the insert by 0.64 mm
on its radius, onto the cable and against the seat. As with the lid, the stop is a hard face and
not a feeling. The insert is 14 mm long, 20.5 mm across at its large end.

The holes differ by kind. The bus insert's hole is 0.2 mm smaller than the cable: the slit insert
is put around the cable and closes on it. The valve inserts' holes are closed and the wires are
pushed through them, so each is 0.4 mm larger than the wire (3.2 mm for 2.8 mm); a small hole in
TPU prints about that much smaller, and the squeeze of the cone closes what is left.

Both were different until 2026-12-01, and the first printed inserts showed it (owner). The insert
stood 1.5 mm out in the model. Printed, it stood about 1 mm out when put in loosely and could be
pushed in further by hand, past the tip of the boss: the nut then stopped on the boss and squeezed
the insert hardly at all. At 9° a tenth of a millimetre on the radius is 0.6 mm along the axis, so
a printed cone sits deeper or shallower by about a millimetre; a squeeze of 1.5 mm left no margin
for that. The squeeze is now 4 mm (the next value at which nut and boss thread stay in phase). The
valve holes were 0.2 mm smaller than the wire, like the bus hole, and a wire went only about 1 mm
into the insert. Only the inserts have to be printed again; base, nut and washer are unchanged,
and the tightened nut stands where it did.

The seat is not quite round: its top is a flat roof between two 45° flanks (the bore's shape in
[Printing](#printing)), so that it prints without support. The insert has the same shape. Every
side of that shape, roof and flanks included, is a tangent to the round seat, so the cone squeezes
the insert by the same 0.64 mm all around. The insert goes in one way only, roof up; on the bus
insert that is where the slit is.

The bus insert is printed as a closed ring and slit with a knife afterwards: one straight cut from
the middle of the roof into the cable hole, along the whole insert. A printed slit of 0.4 mm in TPU
closes up or strings (owner, 2026-11-16), and a cut leaves no gap to seal.

Why a washer. The nut's opening has to be as large as the plug (15.5 mm), which leaves a ring of
2 mm to press on a 20 mm insert; the soft material would bulge out through the opening. The
washer closes the opening down to the cable. The bus washer has a slot from its rim to its centre,
as wide as the cable, and is pushed onto the cable from the side; the nut, whose opening the plug
passes through, is threaded over the plug before that.

Why the thread is its own. A printed thread needs a coarse pitch and play
([`tools/printthread.py`](../tools/printthread.py)): 2.5 mm pitch, 1.2 mm deep, 0.5 mm of play on
every side. No bought nut fits, and none is meant to.

The play was 0.3 mm on paper until 2026-11-16 and less in the model. The printed nuts ran freely
for the first turns and then took a lot of force to reach the stop, without insert (owner, after
the first test print). Two causes. The thread is a loft through cross-sections, 8 per turn; between
them the surface is an interpolation, and nut and boss came within 0.14 mm of each other. And the
more turns are engaged, the more such spots rub. The loft now has 24 sections per turn, which
keeps the closest point within 0.02 mm of the play, and the play is 0.5 mm.

Only the nut has to be printed again. The play is cut into the nut alone; the boss's thread kept
its profile and only became smoother. A new nut on a boss from the old loft keeps at least
0.44 mm (measured on the solids, with the old 8 sections for the boss).

## Board supports

![The floor without the board: standoffs and the four supports](images/valve-node-enclosure-supports.png)

The board is screwed onto four standoffs in its corners and spans 88 mm between them. Before the
test print, nothing else was under it. The push buttons of the valve terminal block take a firm
press, an RJ45 plug is pushed in and its latch pressed down, and the programming plug is pushed
onto its header. Each of them pressed the board down between the standoffs (owner, after
the test print), and the board is not meant to carry that.

Under each of these four connectors a block now stands on the floor, as high as the standoffs, so
the board rests on it and the force goes into the floor. Each block covers the connector's body
and leaves a pocket around every pin that comes through the board, 1 mm wider than the pad on
every side, for the pin end and its solder fillet. The pin positions are read from the footprint
files in `lib/lcsc/` (`footprint_pads` in `enclosure.py`); the programming header's three pins are
a straight row. Until 2026-11-16 the jack's contacts were a list typed by hand, with the two rows
of its zigzag swapped: the owner saw on the print that the upper row of pockets stood further
right, where the jack's upper row of pins is further left. The pockets of neighbouring contacts
overlap into one slot, so the collision check passed with the wrong list.

| Connector | Block under the board | What it carries |
|---|---|---|
| Valve terminal block | 22 × 13 mm, around 8 pins | The push buttons, pressed with a screwdriver or a fingertip |
| Each RJ45 jack | 15 × 14 mm, around 8 contacts and 2 plastic pegs | Plugging in, pressing the latch |
| Programming header | 9 × 11 mm, around 3 pins | Pushing the plug on |

The bottom side of the board has no parts, only tracks, vias and the ground zone under solder
mask, so a block may touch it anywhere outside the pockets. The collision check compares the
blocks with the real board's pins; `make selftest` fills the pockets and expects it to fail. If a
part ever moves to the bottom side, the check finds it.

The blocks carry pressure from above. The force of pushing an RJ45 plug in is along the board and
goes into the four screws, as before.

### Screws into the plastic

![Section through a standoff: M3 × 6 through the board into the core hole](images/valve-node-enclosure-standoff.png)

The board is screwed down once and stays (owner, 2026-11-27). Its four M3 × 6 screws therefore go
straight into the printed standoffs and cut their own thread; until then each standoff took a
heat-set insert. The lid keeps its inserts: it is opened to service the box, and a thread cut into
plastic wears each time a screw comes out and goes back in.

| | Value | Why |
|---|---|---|
| Core hole | 2.7 mm (`STANDOFF_HOLE_D`), 6.5 mm deep from the top of the standoff | An upright printed hole comes out about 0.2 mm small. The screw's core is 2.39 mm, its outside 3.0 mm, so it cuts most of the thread's depth |
| Thread in the standoff | 4.4 mm | 6 mm screw less the 1.6 mm board. The hole goes 2.1 mm deeper for the chips; its bottom leaves 1.5 mm of floor |
| Lead-in | 3.2 mm, 0.6 mm deep | As wide as the board's hole, so that the screw starts straight |
| Standoff | 8 mm | Five perimeters of 0.45 mm make it solid around the hole, so it does not split |

Screw it in by hand with a screwdriver, not with a drill: it gets firm once the head is on the
board, and turning on strips the printed thread. If the screw goes in too hard, drill the hole
to 2.8 mm. If a thread is ever stripped, a heat-set insert of 4.6 mm still goes into the
standoff after drilling it out to 4.0 mm.

## Board outline

![Top view](images/valve-node-enclosure-top.png)

| Item | Value | Reason |
|---|---|---|
| Board | 96 × 44 mm, corners 3 mm, 1.6 mm thick | See deviation 1. The same area as 75 × 56 mm |
| Clearance to the walls | 2 mm on three sides, 14 mm on the connector edge | Board drops in without tilting; the rounded corners of the cavity clear the board's corners by 0.8 mm |
| Mounting holes | (4, 4), (92, 4), (4, 40), (92, 40), 3.2 mm for M3 | The four corners. The fourth was at (92, 26) while the valve terminal block occupied its corner |
| Bus jacks | Front face on the bottom edge (y = 44), centres at x = 17 and x = 51 | 34 mm apart: two 33 mm nuts side by side. Fixed: the entries are aligned with them |
| Valve terminal block | Wire face at y = 22.1, towards the entries, 22.86 mm long, its middle at x = 84.3 | The entry is at x = 85 and 35.9 mm in front of the block; the block ends 0.3 mm before the board's right edge. Four poles: valve 1, common, valve 2, common. Why it is not on the edge: [`valve-node-layout.md`](valve-node-layout.md), "Where the block stands" |
| Keep-out, top | 7 mm circle around each hole | Screw head |
| Keep-out, bottom | 9 mm circle around each hole | Standoff, 8 mm |
| Height above the board | 18 mm | Lid underside at 20.4 mm |
| Depth below the board | 3.5 mm | Floor at 5 mm |

All cables enter over one edge. From left to right: jack, jack, valve wires. The 24 VAC side of
the board is its right part, around the valve terminal block; the logic is the left part. Whether the circuit fits on 96 × 44 mm with that split is for the layout to
show; the area is that of the outline the specification proposed.

## Deviations from the specification

| # | Specification | This design | Reason |
|---|---|---|---|
| 1 | Board about 75 × 52 mm, jacks side by side on one short edge, valve headers on the opposite one, holes in the four corners | 96 × 44 mm, all cables over one long edge, jacks 34 mm apart | All cables through one wall makes the box 114 mm long instead of 190 mm. Two entries that a plug passes through cannot be closer than their nuts, so the jacks are 34 mm apart; the pass-through between them is about 18 mm long instead of a few millimetres, and the surge protection still sits between the jacks |
| 2 | Valve inserts with a slit per hole | Closed holes | These wires have free ends and are pushed through. A closed hole seals better than a slit one, and only the bus cable carries a plug |
| 3 | Cable entry and terminal on the edge for a moisture sensor | No entry and no terminal | Owner, 2026-11-14: the sensor never worked properly. The schematic dropped the input as well ([schematic deviation 5](valve-node-schematic.md#deviations-from-the-specification)) |
| 4 | Entry: opening, insert, nut | A washer between nut and insert | See [Cable entries](#cable-entries) |
| 5 | One entry per valve | One entry for all valve wires of a box, with a two-hole or four-hole insert | A third and fourth entry would each widen the box by 34 mm |
| 6 | Nut of PETG | Nut of the box's material (ASA) | One material for all stiff parts; PETG remains the fallback for all of them |
| 7 | Cable entries on two opposite walls | All on one wall | The owner asked for a box the size of a surface-mounted junction box; see deviation 1 |
| 8 | Valve wires on pluggable screw terminals (specification, "Outline and connectors") | A spring terminal block with push buttons, soldered to the board | The owner asked how a plug comes out. A mated plug (17.6 mm long, 10.6 mm in front of the board) left 3.5 mm to the wall, needed 7 mm to come free, and its corner touched the lid's rib. The box stays as it is. The block stands at the far side of the board, so each wire has 36 mm of free length. Details and the alternatives in [`valve-node-layout.md`](valve-node-layout.md), "The valve terminals" |

## Printing

| Part | Material | How it lies | Note |
|---|---|---|---|
| `base` | ASA | Floor down | Support only under the three bosses, 5 mm high, against their flat underside. The bores print as bridges, the underside of the rim slopes at 45°: neither needs support |
| `lid` | ASA | Top face down | |
| `nut-3x` | ASA | End wall down | Thread axis upright, no support |
| `washer-*` | ASA | Flat | |
| `gasket-tpu` | TPU 95A | Flat | 10 layers at 0.2 mm |
| `insert-*-tpu` | TPU 95A | Large end down | 100 % infill. Goes into the seat roof up. The bus insert is printed closed and slit with a knife |

For water-tightness: at least 5 perimeters (the walls are then solid), 100 % infill for the base
and the lid, 0.2 mm layers. The bosses print lying down, so their thread is the roughest surface
of the print; the play is sized for that.

![The entry wall from outside and below: flat underside of each boss, flat roof in each bore](images/valve-node-enclosure-entries-front.png)

Two features of the cable entries exist for printing; the first test print (2026-11-16) needed
support at both places, and it did not come off.

- **Flat underside of the bosses.** A boss lies on its side, and its thread hangs 3.4 mm above the
  bed. Support under a thread fills the grooves and can only be broken out, which took the thread
  with it. The boss is now cut flat 11.8 mm below its axis (`FLAT_R`), 0.2 mm into the thread's
  core, along its whole length from the wall to the tip. The support stands under a plane about
  12 mm wide and comes off it. The nut loses the thread over about 53° at the bottom, a seventh of its
  turn; it still runs on the rest, and the seal is in the seat, not in the thread.
- **Flat roof in the bores.** The bore and the seat are round holes lying on their side. Their
  top overhangs more than 45° and needed support inside, where it is hard to reach. Each now has
  a flat roof between two 45° flanks that touch the circle (`teardrop` in `enclosure.py`): the
  flanks print without support, the roof is a bridge of 6.4 mm in the bore and 6.4 to 8.0 mm in
  the seat. The roof lies where the top of the circle was, so the opening is nowhere smaller
  than before and the plug passes as it did. The seat's roof rises outwards by 9° with the cone;
  the slicer prints it as a series of short bridges.

## Checks

| Check | Result |
|---|---|
| Every part is a valid solid | `enclosure.py` stops otherwise |
| Populated board (STEP from the layout) against every part (`make collide BOARD=valve-node`) | no overlap |
| The same with the lid lowered by 8 mm into the jacks (`make selftest`) | overlap reported, as it must be |
| The same with the pockets of the board supports filled (`make selftest`) | overlap with the pins of all four connectors reported, as it must be |
| Insert against seat (by hand, from the STEP files) | no overlap at hand-tight; pushed in by 4 mm, 479 mm³ of about 3,300 mm³ per insert are compressed (154 mm³ at the earlier 1.5 mm) |
| Nut against boss thread | `enclosure.py` measures the distance between the two solids at hand-tight and stops below the play less 0.05 mm: 0.49 mm for a play of 0.5. A distance works where an intersection of two thread solids returns wrong volumes |
| The same with the coarse loft of the first print (`make selftest`, `--thread-steps 8`) | reported, as it must be |
| Soft parts against stiff parts | Not checked: gasket and inserts are meant to be compressed |

The collision check uses the board STEP that `make fab` writes. Without it (a board that has no
layout yet) it falls back to `build/valve-node/envelope.step`: the board outline from `mech.json`
with each connector as a block of its datasheet size. The same blocks are the printable
`board-dummy.stl` for the test fit ([`valve-node-layout.md`](valve-node-layout.md), "Test fit").
The pictures on this page show the real board.

## What does not hold up yet

1. **The changes after the first test print are not printed.** Whether the slit bus insert, the
   printed gasket and the printed thread seal is decided by the water bath test (24 h under
   water, paper towel inside), with the real cable in the entries. Print one base, one lid and the
   entry parts before the board is ordered: the same print is the test fit before the order.
   Whether a flat-roofed insert seals at its two edges as well as a round one is part of that
   test. The inserts of 2026-12-01 (4 mm squeeze, larger valve holes) are not printed yet: whether
   the nut can still be turned to its stop by hand, and whether the wires slide through, is the
   first thing to try with them.
2. **One dimension is assumed:** the plug bore ([To measure](#to-measure)).
3. **The nuts are 1 mm apart.** They turn, but fingers do not fit between them; each is gripped
   from above and below.
4. **Four lid screws for 320 mm of gasket.** See [Seal between base and lid](#seal-between-base-and-lid).
5. **The height of the jack's plug opening was assumed** (7 mm above the board, the middle of a
   13.2 mm body). The section picture above now shows the jack's own 3D model: the drawn plug
   meets the opening. The bore is 15.5 mm for a 6.4 mm cable, so a few millimetres do not matter.
6. **Plugs were not in the collision check, and the valve plugs did not fit.** The 14 mm in
   front of the valve headers were an allowance for plugs that nobody had measured. A mated screw
   plug stands 10.6 mm out and needs 7 mm more to come free (deviation 8). The two RJ45 plugs are
   now blocks in `build/valve-node/plugs.step`, and `make collide` checks them with the board.
   Their size is still the assumed one ([To measure](#to-measure)).

## To measure

The owner, with a caliper, before the first print. Each value is one line at the top of
`enclosure.py`. Two are measured (owner, 2026-11-15); the plug is not bought yet.

| Parameter | Value | What to measure |
|---|---|---|
| `BUS_CABLE_D` | 6.4 mm, measured (assumed 6.0 mm before) | Outer diameter of the bus cable |
| `VALVE_WIRE_D` | 2.8 mm, measured (assumed 2.2 mm before) | Outer diameter of one valve wire with insulation |
| `PLUG_BORE_D` | 15.5 mm, assumed | Diagonal of the crimped RJ45 plug including the pressed-down latch, plus 1 mm |
| | 114 × 92 × 34 mm (96 mm with the nuts hand-tight) | Does the box fit into each valve box next to the valves? |

## Handed to the layout

- `mech.json` is the interface: outline, holes, connector positions with rotation, keep-outs,
  height limits. `tools/kilayout.py` reads outline and holes today; connectors and keep-outs are
  new keys for the layout script to use.
- Connectors are keyed by their name in the Zener source (`J_IN`, `J_VALVES`), because Zener
  renumbers reference designators.
- The rotation is 0° for the three cable connectors: the footprints' plug or wire side is +y, which
  is the board's bottom edge. Confirmed in the board render and in the section picture above.
- The UPDI header (`J_UPDI`, rotation 90°, `faces: top`) joined `mech.json` when it was populated
  (2026-11-15). Its plug goes on from above with the lid off; `enclosure.py` writes it with its
  wires to `plugs-lid-open.step`, which `make collide` checks against everything but the lid
  ([`valve-node-layout.md`](valve-node-layout.md#the-programming-header)).
- When the layout moves a connector that is not `fixed`, it changes `mech.json`, and
  `make enclosure collide` has to pass again.
