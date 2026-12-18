# Controller: enclosure and board outline

The printed box the controller hangs in, and the board outline that goes with it. The outline, the
mounting holes and the connector positions in
[`boards/controller/mech.json`](../boards/controller/mech.json) are shared with the layout.

Status: written on 2026-12-17. No part of it has been printed yet. The owner ordered the board on
2026-12-18 without the test fit below ([`controller-layout.md`](controller-layout.md#the-order-2026-12-18));
the fit is tried with the first printed box.

What the owner decided (2026-12-17): the box is screwed to the wall, the cables leave downwards, and
there is room for a box of about 12 × 12 × 4 cm with 10 cm free below it. The requirements come from
[`controller-spec.md`](controller-spec.md#outline-and-connectors).

![The closed box](images/controller-enclosure-closed.png)

## What to review

| Output | Command | Files |
|---|---|---|
| Parts in place, for Fusion | `make enclosure BOARD=controller` | `build/controller/enclosure/*.step` |
| Parts to print, lying as they are printed | same | `build/controller/print/*.stl` |
| Pictures | same | `build/controller/views/*.png` |
| Fit of board, plugs and cables | `make collide BOARD=controller` | report on the terminal |

Source: [`enclosure.py`](../boards/controller/enclosure.py). The pictures on this page are copies of
`build/controller/views/`; they show the real board from the layout.

## The box

![Open, with the cables in their clamps](images/controller-enclosure-open.png)

| | |
|---|---|
| Outside | 110 × 110 × 31 mm, plus a tab of 15 mm above the box |
| Inside | 104 × 104 × 25 mm |
| Walls, floor, lid | 3 mm |
| Parts | Base, lid, two identical clamp bars |
| Hardware | 2 screws M3 × 12 for the lid with 2 heat-set inserts M3 (4.6 mm outside, 5.7 mm long), 4 screws M3 × 6 for the board, 4 screws M3 × 12 for the clamps, 3 wood screws of 4 mm for the wall |
| Material | PETG, the lid in a light colour ([LEDs](#leds-and-buttons)) |

Why it has this shape:

- **All cables enter through the lower wall, from the front.** Each opening is a slot that is open
  towards the lid. A cable with its plug already on is laid in; nothing has to be threaded. A
  tongue on the lid closes the slot again down to the cable.
- **32 mm between the board's lower edge and the lower wall.** That is the room for a USB-C plug of
  25 mm, or for the RJ45 plug pulled 12 mm out of its jack, plus the clamps.
- **No seal.** The shed is dry. The box has no slots either: the slits around the cables are
  narrow, and the board turns 1 to 2 W into heat, for which the specification estimates 10 K.
- **The lid hooks in at the top and is held by two screws at the bottom.** Two ridges on the lid's rim
  sit in pockets of the upper wall. The lid tips open about its upper edge and is free from about 16°.
  Hooks save two screws and two heat-set inserts where the tab and the wall are in the way of a
  screwdriver.

## Cables and plugs

| Cable | Runs | Room |
|---|---|---|
| Bus, 6.4 mm | Straight down from the jack, through its clamp, out of the box | The plug stands 9.5 mm out of the jack, the clamp begins 14.5 mm behind it |
| 24 VAC, two single wires | From the terminal block's openings, 24 mm, through one clamp | The two openings are 5.08 mm apart; the wires come together in the clamp, which sits 1.5 mm beside the block's middle to leave room for the lid screw's pillar |
| USB-C, service only | Straight down from the socket, through its slot | Slot 14 mm wide for a plug of 12.35 × 6.5 mm, the largest overmould the USB-C specification allows. No clamp. With the lid closed the slot is closed |

![The bus cable, cut lengthwise; the wall is at the bottom](images/controller-enclosure-section-bus.png)

**The clamps.** The cable lies on a saddle at the height of its connector, so that it is not bent. A bar
with two ridges is pressed onto it by two screws that bite into plastic. The bar comes to its stop
on the posts: the bus clamp then still holds a cable of 4.0 mm, the 24 VAC clamp one of 1.0 mm. The
clamps take the pull of the hanging cable, not the jack's latch or the terminal's springs.

**Pulling the bus plug** with the board in place: lid off, two screws of the bus clamp out, bar off.
The latch is on the side of the jack that faces the room; press it, pull the plug 12 mm down, lift the
cable out of its slot.

![Lid off: a USB plug in its socket, the bus plug pulled out of its jack](images/controller-enclosure-service.png)

**Releasing the 24 VAC wires:** their push buttons face the room. Press one, pull the wire down.

## LEDs and buttons

The three LEDs (POWER, STATUS, VALVES) each shine through a printed tube onto a spot where the lid is
only 0.4 mm thick. Whether enough light comes through depends on the filament: white or natural
PETG should do, black will not. A groove marks each spot, so that it can be opened with a 4 mm drill.

The two buttons (RESET, BOOT) are reached only with the lid off. They are needed once, if the
module does not start its boot loader over USB by itself, and an opening would let in dust and insects.

## Supports under the board

Where a hand presses on the board there is a block under it that carries the force to the floor: the
terminal block's push buttons, the bus jack, both buttons, and the rear of the USB socket. The blocks
under the two through-hole parts have pockets around every pin, read from the footprints.

## On the wall

One screw through the tab above the box, two through the floor in the cable space, 37 mm apart. The
upper one goes in first; the box hangs on it while it is aligned. The lower two are reached with the lid
off, beside the cables.

The antenna is at the upper left corner of the box. Metal near it costs range: choose a place where no
pipe, cabinet or cable bundle runs behind or beside that corner.

## Printing

| File in `build/controller/print/` | Quantity | Lies on | Supports |
|---|---|---|---|
| `base.stl` | 1 | Its back | None. The pockets for the hooks slope at 45° |
| `lid.stl` | 1 | Its front face | None. Tongues, tubes and rim stand up |
| `clamp-bar-2x.stl` | 2 | Its flat side, ridges up | None |
| `board-dummy.stl` | 1, for the test fit | Its flat side | None |

Layer height 0.2 mm: the light spots are then two layers. The inserts go into the two pillars at the
lower corners, flush with the rim.

## Checks

| Check | Result |
|---|---|
| Board STEP, mated bus plug, bus cable and 24 VAC wires against base, lid and clamp bars (`make collide BOARD=controller`) | no overlap |
| Lid off: USB plug in its socket, bus plug pulled out, against base and clamp bars | no overlap |
| The lid on its way off, tipped in eleven steps up to 28°, against base, clamp bars, cables and the populated board | no overlap |
| Every printed mesh is closed | yes, 4 of 4 |
| Each check can fail (`make selftest`): lid lowered by 4 mm, pockets around the pins filled, hooks of 2.5 mm instead of 1.2 mm, a populated part left out | reported |

Every populated part has a 3D model. Until 2026-12-18 seven had none (USB socket, both buttons, the three fuses and the
transceiver), and blocks of their largest size stood in for them: KiCad 10.0.1 ships no model for four of their
footprints. Those four now carry JLCPCB's models ([`lib/README.md`](../lib/README.md)), the two new fuses bring their own.
The USB socket J3 keeps a block from the maker's drawing besides its model.

## Test fit

Before the order, as for the valve node:

1. `make enclosure BOARD=controller`, then print `base.stl`, `lid.stl`, two `clamp-bar-2x.stl` and
   `board-dummy.stl`. Instead of the dummy, `build/controller/plots/controller-1to1.pdf` on paper at
   100 %; measure the 50 mm line on it.
2. To look at:

| Look at | Expected |
|---|---|
| The four holes | each over its standoff |
| Gap to the left, right and upper wall | 2 mm |
| The notch in the board's upper left corner | free: the antenna stands out over it |
| Dummy on the supports | does not rock |
| The bus cable with its plug | lies straight from the jack block through the clamp; the bar holds it; with the bar off, the plug can be drawn back 12 mm and its latch reached |
| The two transformer wires | go through one slot and reach the terminal block; the bar holds them |
| A USB-C cable you would use for programming | its plug fits through the slot |
| The lid | hooks in, closes, comes off again |

## What does not hold up yet

1. **Nothing has been printed.** Play between hook and pocket (0.3 mm) and between tongue and slot
   (0.3 mm) is the valve node's experience, not a measurement on these parts.
2. **The 24 VAC wires are assumed** at 2.8 mm outside. The clamp holds from 1.0 mm on; the slot
   takes two wires of up to 3.9 mm side by side.
3. **A sheathed two-core cable** from the transformer does not fit the slot if its sheath is wider than
   8 mm; strip the sheath below the box.
4. **The bus plug is a plain block in the model**, without latch or boot. While it is pulled, 2.5 mm are left to
   the clamp. A plug with a rigid boot may not fit: try the real one at the test fit.
5. **The clamp screws cut their own thread.** They are for a few turns in and out, not for daily use.
6. **Temperature and Wi-Fi reception** in the closed box are estimates until the bring-up.

## Deviations from the specification

| # | Specification | This enclosure | Reason |
|---|---|---|---|
| 1 | Sketch: 24 VAC on the left, bus on the right | The other way round | The bus jack's pins: [`controller-layout.md`](controller-layout.md#where-the-parts-sit) |
| 2 | Windows for the LEDs | Thin spots in the closed lid | Keeps dust and insects out; can be opened |
| 3 | The buttons can be reached | With the lid off | Needed once, if at all |
| 4 | Four holes in the corners | One of them 26 mm down the left edge | The antenna needs the corner |

## Sources

| Document | Used for |
|---|---|
| Amphenol, *Modular Jack, RJHSE Series*, and the 3D model of the RJHSE-5080 | Size of the jack, side of the latch |
| Cixi Kefa, drawing *KF142R-5.08*, rev A | Size of the terminal block, wire range, push buttons |
| Korean Hroparts, drawing *TYPE-C-31-M-12*; XKB, drawing *TS-1187A* | Size of socket and buttons |
| USB Implementers Forum, *USB Type-C Cable and Connector Specification* | Largest overmould of a plug, 12.35 × 6.5 mm |
| Espressif, *ESP32-C3-MINI-1 & MINI-1U Datasheet* v2.3, figure 10-1, p. 35 | Clear space around the antenna |
| [`valve-node-enclosure.md`](valve-node-enclosure.md) | Size of the bus cable and of a mated plug, screws and inserts |
