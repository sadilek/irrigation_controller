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
were mirrored and are corrected ([Board supports](#board-supports)). The owner printed base,
lid and nuts in PETG, not in ASA. On 2026-12-01 the printed inserts did not grip the
cable, however tight the nut, and on 2026-12-02 neither did a stuffing box that followed. The
entries now push the insert into a shallow taper like a cork and squeeze a thin nose around each
cable in a close sleeve, in series so that both carry the same force
([Cable entries](#cable-entries)). A test piece with one entry tries it before
the base is printed again. The water bath test is still open. One dimension (the plug bore) is assumed until the owner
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
| Outside | 114 × 94 × 34 mm over the nuts; the body alone is 114 × 74 mm |
| Inside | 100 × 60 × 27 mm |
| Walls and floor | 3 mm, solid pillars in the four corners |
| Board | screwed straight into four printed standoffs, and on four supports under the connectors |
| Parts | Base, lid, gasket, three cable entries (insert, cone plate and nut each) |
| Hardware | 4 screws M3 × 10 for the lid, 4 heat-set inserts M3 for them (4.6 mm outside, 5.7 mm long), 4 screws M3 × 6 for the board, all stainless or brass |
| Material | PETG for base, lid, nuts and cone plates, as printed (ASA was planned); TPU 95A for gasket and inserts |

Why it has this shape:

- **All three cables enter through one wall.** A cable entry with its tightened nut stands 24 mm out of the wall. With
  entries on two opposite walls the first version was 190 mm long; with all of them on one wall
  the box is as wide as three nuts side by side (114 mm) and as deep as the board plus one entry
  (94 mm).
- **Each bus cable runs straight into its jack.** The cable is stiff and its aluminium strands
  break when bent ([`existing-system.md`](existing-system.md#cable)). The jacks sit on one edge
  of the board, each opposite its entry: the plug is pushed through the entry and into the jack
  along one line, with the nut loose. The valve wires are single flexible leads. Their terminal
  block stands at the far side of the board, behind the third entry, so that 36 mm of each wire
  are free to be held while it is pushed in.
- **14 mm between the board's connector edge and the wall.** The plug stands 9.5 mm out of the
  jack; its rear end lies just inside the wall. The jack's latch is on top (seen in the 3D model
  of the RJHSE-5080 that the footprint carries), so with the lid off it is pressed from above. To
  unplug: take off nut, cone plate and insert, press the latch, pull the cable out through the entry,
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

All three entries are the same: a threaded boss on the wall with a cylindrical seat inside, a
soft insert in the seat, a stiff cone plate in the seat's mouth and a nut. Only insert and plate
differ.

| Insert | Holes | Slit | Cone plate | Used for |
|---|---|---|---|---|
| `bus` | One, the cable's size | Yes, cut with a knife after printing | Two halves | Each of the two bus cables |
| `valve-2` | Two, 7 mm apart | No | One piece | A box with one valve |
| `valve-4` | Four, 7 mm apart | No | One piece | A box with two valves |
| `blank` | None | No | One piece | An entry that is not used: the second bus entry of the last node on the cable |

![The test piece with a valve insert, cut through one column of wires](images/valve-node-enclosure-entry-test.png)

### How it seals: a cork at the inner end, noses in sleeves at the outer end

Two parts, each at one end of the insert, and the nut's force passes through both in turn.

From the inside outwards along the axis:

| Part | Where | What it does |
|---|---|---|
| Plug bore | 15.5 mm across (`PLUG_BORE_D`) | The RJ45 plug passes through it |
| Shoulder | 4 mm from the inside face of the wall (`SEAT_START`) | Stops the insert if the nut pushes it that far |
| Taper | the seat's first 2.6 mm outside the shoulder (`TAPER_L`), narrowing towards the shoulder at 15° (`TAPER_SLOPE`), from 9.2 to 8.5 mm radius; flat roof like the seat | Squeezes the insert's front all round, like a cork in a bottle |
| Body of the insert | 9.0 mm radius, 0.2 mm smaller than the seat (`SEAT_PLAY`), 6.4 mm long; a lead-in of 0.4 mm at its front (`LEAD`); its back face 2 mm in front of the plate (`NOSE_GAP`) | Pushed into the taper by hand; the model shows it squeezed by 0.1 mm behind its lead-in (`TAPER_SQUEEZE`), 1.1 mm before the shoulder |
| Noses of the insert | on its back face, 6.15 mm long (`NOSE_L`), 1.0 mm wall around a valve wire, 1.5 mm around the bus cable | Each runs 4 mm deep in its sleeve, its tip on the cone; pushed lengthwise, it thickens inwards onto its cable |
| Cone plate, PETG | 11 mm thick (`PLATE_T`): 8 mm in the seat (`PLATE_IN`), 3 mm out of it (`PROUD`) | Around each cable a sleeve 4 mm deep with 0.15 mm of play around the nose (`SLEEVE_L`, `SLEEVE_PLAY`), ending in a 45° cone, then a hole just larger than the cable |
| Boss thread | 14 mm, from 4.5 mm outside the wall (`NECK_END`, `BOSS_END`) | The rim and the lid stand 4 mm out of the wall; the nut stays 0.5 mm clear of them |
| Nut | end wall 4.5 mm, 15.5 mm opening, 12 mm of thread (`NUT_THREAD`) | Presses the cone plate |

**The taper (inner end).** The insert is pushed into the taper until it sticks. At 15°, below
the angle of friction of TPU on PETG (25 to 35°, estimated), it stays where it was pushed. How
hard the taper squeezes it is set by the force that pushed it, not by the sizes of the printed
parts: an insert printed 0.2 mm larger or smaller only stops 0.75 mm further out or further in,
and the shoulder catches one that is printed small. The taper was 7° on 2026-12-03 for a few
hours; it let the insert stop anywhere in 1.6 mm per 0.2 mm of size, which the nut's travel had
to cover. The squeezed front of the insert seals at one
cross-section all round: onto the boss, the knife slit of the bus insert pressed shut, and the
insert's hole pressed onto the cable. Until 2026-12-03 a collar at the insert's front pressed into
a 45° chamfer at the shoulder. Its pressure did not reach the cable through 5.5 mm of TPU, and
pushed lengthwise the insert widened, which opens the slit rather than closing it. A band 0.2 mm
smaller than the insert after it would have sealed at a squeeze set by the print's sizes, within
its tolerances (owner, both). The same wedging that let the cable slide in the 9° cone of
2026-12-01 ([Why not a cone](#why-not-a-cone)) is wanted here: the taper only has to seal, not
hold.

**The noses (outer end).** A nose is a stuffing box on a small face. Pushed lengthwise, TPU would
get shorter and wider, its hole too; the sleeve keeps it from widening, so the material can only
go inwards, onto the cable. The pressure is that of the nut's force on the face of the noses,
five times what it was over the whole face of the stuffing box of 2026-12-02
([Estimate](#estimate)). Friction at the sleeve's wall and on the cable takes pressure off from
the sleeve's mouth inwards, within a few millimetres; a sleeve longer than 4 mm would add little.
Until 2026-12-03 the noses were 2.1 mm long and free on the outside, pressed into their cones only
at the tip. The owner cut the collar off a printed insert of that kind and tried two valve wires:
they held somewhat, not as well as wanted. The owner's idea was to use the lengthwise push as
well, which needs the sleeve.

The force runs in series: nut, cone plate, noses, body, taper, boss. Noses and taper carry the
same force, whatever the parts measure after printing. The nut also pushes the insert further
into the taper, until its front meets the shoulder at the most. Should the noses give way by
2.5 mm, the insert's back face lands on the plate and takes the rest. Until 2026-12-03 the plate
sat on the shoulder and a collar at the boss's mouth: the insert rested on both at once, and
whichever touched first took nearly all the force. A print tolerance of 0.2 mm was enough to
leave the other with little (owner's objection, 2026-12-03).

Where water would have to pass, and what stops it:

- **Between the insert and the boss:** the taper.
- **Along a valve wire:** the taper, and its nose, pressed onto the wire in the sleeve.
- **Along the bus cable:** the taper. The bus insert is slit along its whole length, and water
  that enters the slit anywhere runs through it to the cable. Only a cross-section that is
  pressed shut all round, boss, slit and cable at once, stops it, and the taper's is one. The
  insert's lead-in follows the seat's flat roof, so the insert fills the taper all round, its roof
  corners too, right behind the lead-in; `enclosure.py` checks that. The bus nose in its sleeve
  holds the cable.
- **Through the cone plate and past it:** nothing has to. The plate lies outside the seal.

The bus cone plate is split through its axis into an upper and a lower half. A slot would cut the
cone open just where the nose has to be pressed. The two halves go around the cable after the plug
has passed the bore, and the 3 mm of the plate in the seat hold them together.

The valve wires sit 7 mm apart (5 mm until 2026-12-02), so that their sleeves of 5.5 mm fit side
by side in the plate, with 1.5 mm of PETG between them. The plate's holes are 3.5 mm for 2.8 mm wires (`PLATE_ALLOW`): at 3.1 mm the
printed holes of a PETG washer came out too small and the wire did not pass (owner, 2026-12-02);
small holes in PETG print 0.2 to 0.3 mm small. The bus plate keeps 0.3 mm over the cable: its
halves go on from the side. The insert's valve holes are 3.2 mm: the wires slid through the
printed ones with some friction from the start (owner).

Travel. The model shows the insert pushed into the taper by hand until it just squeezes, and the
noses' tips just on their cones. From there the nut has 3 mm to go before its end wall meets the
boss's tip (`TRAVEL` in `enclosure.py`; its thread could go 5 mm). It needs the way the insert
moves on until it is squeezed by 0.25 mm, plus 0.75 mm for an insert printed small, at most
1.1 mm until the shoulder stops it; about 1.1 mm for each valve nose to fill the gap around its
wire (3.2 mm hole, 2.8 mm wire) and in its sleeve, 27 % of its section over its 4 mm in the
sleeve; and 0.5 mm for parts that print short. `enclosure.py` stops below that, 2.7 mm. There is
no stop before that: the nut is turned until it is firm.

Thread on the boss. The plate stands out by the nut's travel, 3 mm, and when the nut first meets
it, 9 mm of the nut's 12 mm of thread are on the boss's; tightened, all of it. On 2026-12-03 the
owner's print had the plate 4 mm out, the insert could not be pushed in further by hand (less than
2 mm with well over 100 N), and a nut with 9.5 mm of thread on 11 mm of boss thread stripped. The
thread now begins 1 mm closer to the wall, as close as the rim and the lid allow, and is 3 mm
longer; the plate goes 8 mm deep into the seat instead of 3, and the insert's body is 6.4 mm long
instead of 8.2.

Assembly. Bus: nut over the plug, plug through the bore into the jack. Then the insert, slit
open, around the cable and pushed into the taper by hand, front first, as far as it goes with a
firm push; the two halves of the cone plate around the cable and into the mouth, cones inwards;
the nut. Valve: the wires are pushed through nut, cone plate (from its outer face), insert (from
its noses) in that order, before they go through the bore to the terminal block; then the insert
is pushed into the taper.

### Why not a cone

Until 2026-12-01 the seat was a cone narrowing towards the inside by 9° per side, with an insert
of the same cone, 14 mm long and printed solid, that stood 4 mm out of the boss when the nut was
hand-tight. The washer stopped on the tip of the boss, a hard stop that was to set the squeeze of
0.64 mm on the radius. The owner printed those inserts (4 mm squeeze, valve holes of 3.2 mm for
2.8 mm wires) on 2026-12-01. The cable went in snugly. With the nut as tight as it would go, the
cable slid with the same force as before, with and without the washer. The nut did not reach its
stop; a gap stayed. Inside nothing showed: the insert had not moved into the bore. It felt as if
little happened, the insert was solid.

The cause is the cone's angle. A cone squeezes only if the insert slides along its wall, and it
slides only if the wall is steeper than the angle of friction of TPU on PETG (about 25 to 35°, for
a friction coefficient of 0.5 to 0.7; estimated, not measured). At 9° the insert wedged: the force
of the hand went into friction at the wall and not into pressure on the cable. A washer and a
harder or softer TPU do not change that; the test with and without washer showed no difference,
and a softer insert wedges the same way. Even at the stop, the model gives a valve hole of 3.2 mm
shrunk to just under 3.0 mm, for a wire of 2.8 mm.

### Why not a stuffing box

From 2026-12-01 to 2026-12-02 the seat was a cylinder, and a 7 mm insert was shut in between two
stiff washers of 6 mm that the nut pushed in like a piston: the TPU could not give way, so the
force was to become pressure on the cable. The owner printed it on the test piece: the wires held
no tighter with the nut tightened than loose, and they had some friction in their holes from the
start, so the holes were not too large. A hole in TPU that is shut in shrinks by about
p · r / (2 G); with a shear modulus G of 10 to 20 MPa for 95A (typical figure, not from the
filament's datasheet) a pressure of 1 to 3 MPa, what a hand on the printed nut gives over the
whole insert face, moves a 1.6 mm hole by a few hundredths to 0.2 mm. Too little. The force has
to go onto a smaller area, and the squeeze has to come from geometry, not from pressure alone.

Considered and not chosen (owner, 2026-12-02): a split clamp block in a window of the wall, its
halves drawn together by two screws by a set amount (a new wall, frames that have to seal against
it); a clamp on the nut that only holds the cable (strain relief), with the entry only sealing;
a collet of slotted fingers like a bought cable gland, which is tightened with a spanner, not by
hand. Kept in reserve: a softer TPU (85A), and the clamp on the nut, if the rings seal but do not
hold the wires well enough.

### Estimate

Not a measurement; the test piece ([Printing](#printing)) is there to measure it.

| Quantity | Value | How |
|---|---|---|
| Force of the nut, by hand | 300 to 750 N | 2 to 4 N·m on the 33 mm nut; friction 0.3 in the thread and under the end wall (assumed) |
| Force on a valve nose | 75 to 190 N | The nut's whole force on four noses, in series with the taper |
| Pressure in a valve nose | about 6 to 14 MPa | That force on the nose's face, 13 mm² (2.6 mm outside, 1.6 mm inside radius). The stuffing box of 2026-12-02 had 1 to 3 MPa over 250 mm² |
| How far its hole would close | 0.2 to 1 mm on the radius, if nothing stopped it | p · r / (2 G), G 10 to 20 MPa for 95A (typical figure). The gap around the wire is 0.2 mm, so it closes |
| Where the pressure acts | mostly in the first 1 to 3 mm of the sleeve | Friction 0.3 to 0.7 on both walls of a 1 mm wall takes it off by a factor e every 0.7 to 1.9 mm |
| Hold on one valve wire | about 30 to 90 N | The nose's force goes into friction on the sleeve and on the wire; the wire gets roughly half |
| Squeeze in the taper, pushed by hand | about 0.4 mm on the radius | Force ≈ π E δ² (μ + tan α) / tan α: 100 N, E 50 MPa, friction 0.5, 15°. Independent of the printed sizes. The owner's push moved the 7° insert less than 2 mm, which fits |
| Pressure in the taper | about 1 to 2 MPa by hand, more under the nut | E δ / r at the front, falling to nothing where the taper starts to touch. Little for holding, plenty against standing water |
| Hoop stress in the taper | small | It presses on the wall's neck, 4 mm of material outside the seat |
| Hoop stress at the boss's tip, bus | up to about 10 MPa across the layers | The bus plate's halves are pushed apart by the nose's cone and press on the seat's last 3 mm, where the wall is 2.0 mm to the thread's root; friction under the nut takes part of it. About what the stuffing box would have given; the test piece shows whether the boss cracks |

So the rings should seal well before they hold the wires hard: what they hold is tens of newtons
per wire, and it depends on how far the nut gets by hand. If the wires still slide, the clamp on
the nut (strain relief) is the addition, not more force on the rings.

### The thread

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
| 4 | Entry: opening, insert, nut | A cone plate between insert and nut | The nut presses the insert's noses into its cones. See [Cable entries](#cable-entries) |
| 5 | One entry per valve | One entry for all valve wires of a box, with a two-hole or four-hole insert | A third and fourth entry would each widen the box by 34 mm |
| 6 | Nut of PETG | Nut of the box's material, PETG | ASA was planned for all stiff parts, with PETG as fallback; the owner printed them in PETG, as the specification has it for the nut |
| 7 | Cable entries on two opposite walls | All on one wall | The owner asked for a box the size of a surface-mounted junction box; see deviation 1 |
| 8 | Valve wires on pluggable screw terminals (specification, "Outline and connectors") | A spring terminal block with push buttons, soldered to the board | The owner asked how a plug comes out. A mated plug (17.6 mm long, 10.6 mm in front of the board) left 3.5 mm to the wall, needed 7 mm to come free, and its corner touched the lid's rib. The box stays as it is. The block stands at the far side of the board, so each wire has 36 mm of free length. Details and the alternatives in [`valve-node-layout.md`](valve-node-layout.md), "The valve terminals" |
| 9 | A conical seat that the nut presses the insert into (specification, "Cable entries") | A cylindrical seat with a shallow taper before the shoulder and a cone plate in its mouth; the insert's noses are pressed in sleeves | The cone of 9° held the printed insert by friction instead of squeezing it (owner, 2026-12-01), and a stuffing box after it did not grip either (2026-12-02). See [Why not a cone](#why-not-a-cone) |

## Printing

| Part | Material | How it lies | Note |
|---|---|---|---|
| `base` | PETG | Floor down | Support only under the three bosses, 5 mm high, against their flat underside. The bores print as bridges, the underside of the rim slopes at 45°: neither needs support |
| `lid` | PETG | Top face down | |
| `nut-3x` | PETG | End wall down | Thread axis upright, no support. 12 mm of thread. Nuts printed with 12 mm of thread and the 4.5 mm end wall before 2026-12-03 fit again; one with 9.5 mm has only 6.5 mm on the boss when it first meets the plate |
| `plate-bus-upper-2x`, `plate-bus-lower-2x`, `plate-valve-4`, `plate-valve-2`, `plate-blank` | PETG | Outer face down, sleeves up | 11 mm. One per entry, the bus plate in two halves. Print the set the box needs |
| `gasket-tpu` | TPU 95A | Flat | 10 layers at 0.2 mm |
| `insert-bus-tpu-2x`, `insert-valve-*-tpu`, `insert-blank-tpu` | TPU 95A | Front face down, noses up | 100 % infill. Goes into the seat roof up, front first. The bus insert is printed closed and slit with a knife |
| `entry-test` | PETG | Its wall's lower edge and the boss's flat underside on the bed | A piece of wall, 37 × 36 mm, with one entry as on the base and a foot to hold it by. No support. With insert, cone plate and a nut it tries the seal without printing the base. Print it again: the test piece of 2026-12-02 lacks the taper before the shoulder, 15 mm deep in the boss |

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
  flanks print without support, the roof is a bridge of 6.4 mm in the bore and 7.6 mm in the
  seat. The roof lies where the top of the circle was, so the opening is nowhere smaller
  than before and the plug passes as it did.

## Checks

| Check | Result |
|---|---|
| Every part is a valid solid | `enclosure.py` stops otherwise |
| Every printed STL is a closed mesh | `enclosure.py` stops if an edge belongs to an odd number of triangles. The boss's smooth neck and its thread first met face to face at the neck's end; the mesh had an open seam there (62 edges on `entry-test`, 12 on `base`) and the slicer dropped layers of the test piece (2026-12-04). The neck is now 0.2 mm wider than the thread, and the thread starts one pitch inside it |
| Populated board (STEP from the layout) against every part (`make collide BOARD=valve-node`) | no overlap |
| The same with the lid lowered by 8 mm into the jacks (`make selftest`) | overlap reported, as it must be |
| The same with the pockets of the board supports filled (`make selftest`) | overlap with the pins of all four connectors reported, as it must be |
| Insert and cone plate against the boss and each other | `enclosure.py` intersects them and stops on any overlap: none, except the insert in the taper; 0.2 mm of play in the seat, the rings 0.01 mm short of their cones |
| Insert fills the taper all round | `enclosure.py` stops if a ring 0.1 mm thick just outside the taper's wall, right behind the insert's lead-in, is not wholly inside the insert. With a round insert instead of one with the seat's flat roof it stops, as it must: the roof corners then stay untouched |
| Travel of the nut | `enclosure.py` stops if the nut has less than 2.7 mm to go from the model: 3 mm, until its end wall meets the boss's tip. It prints the thread on the boss when the nut first meets the plate: 9 mm |
| Nut against boss thread | `enclosure.py` measures the distance between the two solids where the rings touch their cones and stops below the play less 0.05 mm: 0.49 mm for a play of 0.5. A distance works where an intersection of two thread solids returns wrong volumes |
| The same with the coarse loft of the first print (`make selftest`, `--thread-steps 8`) | reported, as it must be |
| Gasket against lid | Not checked: it is meant to be compressed |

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
   test. The rings in series (2026-12-03) are not printed yet. First the test piece
   (`entry-test`, printed again for the taper) with the valve insert, plate and a
   nut: does the wire still slide through with the nut loose, does it hold once the nut is firm,
   how far does the nut get by hand. Then the same with the bus cable, the slit insert and the
   split plate: does the boss's tip crack, and does the slit stay dry (water poured into the
   mouth, the inside of the bore wiped dry). Only when that holds is the base printed again
   with all three entries. The [estimate](#estimate) is not a measurement.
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
| | 114 × 94 × 34 mm | Does the box fit into each valve box next to the valves? |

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
