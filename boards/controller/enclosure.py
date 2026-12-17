"""Enclosure for the controller: a printed box on the wall of a dry shed, cables leaving downwards.

    uv run python boards/controller/enclosure.py [--no-views] [--lid-drop MM] [--no-pockets] [--hook MM]

Parts: base, lid, and two identical clamp bars (bus cable, 24 VAC wires). What every dimension is
for: docs/controller-enclosure.md.

Coordinates match the board STEP: origin at the board's top-left corner (as drawn in KiCad), x
right, y up (the board spans y = -height .. 0), board bottom face at z = 0. On the wall, y points up
and z points into the room. Board size, mounting holes and connector positions come from
mech.json, the same file the layout reads.

Written to build/controller/:
  enclosure/*.step   every part where it sits in the assembly, the clamp bars where they just touch
                     their cables
  print/*.stl        one of each printed part, lying the way it is printed; `board-dummy` is the
                     board's outline with the connectors as blocks, for a test fit before boards exist
  envelope.step      the board as mech.json describes it, with connectors as blocks: stands in for
                     the board STEP in `make collide` until the layout exists
  plugs.step         the mated RJ45 plug, the bus cable and the two 24 VAC wires up to the box's outside
  plugs-lid-open.step  the USB-C plug with its cable and the RJ45 plug pulled out of its jack, lid
                     off; `make collide` checks them against everything but the lid
  stand-ins.step     blocks for the populated parts that have no 3D model and are therefore missing in the
                     board STEP; stand-ins.json names them, and `make collide` fails if one is forgotten
  views/*.png        pictures; with a board STEP from `make fab` they show the real board

--lid-drop lowers the lid into the box, --no-pockets fills the pockets that the board supports leave
around the pins, --hook makes the lid's hooks longer than their way out of the base: `make selftest`
uses them to prove that the checks for a lid that hits a part, for a support that meets a pin and for a
lid that cannot be taken off can fail.
"""
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

from build123d import (
    Align, Axis, Box, BuildPart, BuildSketch, Circle, Compound, Cylinder, Location, Locations, Mode, Plane, Polygon, Pos,
    RectangleRounded, Rot, Text, Vector, export_step, export_stl, extrude, import_step,
)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))

args = argparse.ArgumentParser()
args.add_argument("--lid-drop", type=float, default=0.0)
args.add_argument("--no-pockets", action="store_true")
args.add_argument("--no-views", action="store_true")
args.add_argument("--no-stl", action="store_true")
args.add_argument("--out", type=Path, default=None)
args.add_argument("--hook", type=float, default=1.2)
args = args.parse_args()

mech = json.loads((HERE / "mech.json").read_text())
W, H, T = (mech["board"][k] for k in ("width", "height", "thickness"))
BOARD_R = mech["board"]["corner_radius"]
NOTCH = mech["board"]["notch"]
GAP = mech["clearance_to_enclosure"]  # board edge to the walls, except the one the cables pass
HOLES = [(x, -y) for x, y in mech["mounting_holes"].values()]  # KiCad y down -> model y up
CONNECTORS = {k: v for k, v in mech["connectors"].items() if not k.startswith("_")}

# --- Cables -------------------------------------------------------------------------------------
BUS_CABLE_D = 6.4  # the buried bus cable (measured by the owner for the valve node)
AC_WIRE_D = 2.8  # assumed: one wire with insulation, as the valve wires; the terminal takes up to 1.5 mm2
BUS_PLUG_OUT = 9.5  # a mated RJ45 plug stands this far out of the jack (as for the valve node)
BUS_PLUG_TRAVEL = 12.0  # way until the plug is free of the jack
USB_PLUG = (12.35, 6.5, 25.0)  # overmould of a USB-C plug: the largest the USB-C specification allows, assumed length
USB_CABLE_D = 5.0

# --- Box ----------------------------------------------------------------------------------------
WALL = 3.0
FLOOR = 3.0
STANDOFF = 5.0  # board bottom above the floor; mech.json allows 4 mm of pins below the board
CABLE_SPACE = 32.0  # board's connector edge to the lower wall: USB plug 25 mm, or RJ45 plug pulled out 21.5 mm
RIM_Z = T + mech["height_limits"]["top"]  # top of the base: the lid's underside
LID_T = 3.0
INNER_R = 3.0
OUTER_R = INNER_R + WALL

# Lid: two ridges on its lip hook into the upper wall, two screws hold it at the lower corners.
LIP_H = 5.0
LIP_W = 1.6
LIP_PLAY = 0.3
HOOK = args.hook  # how far a ridge stands out from the lip; both its faces slope at 45 degrees
HOOK_X = ((24.0, 40.0), (70.0, 86.0))
HOOK_Z = RIM_Z - LIP_H + 1.8  # middle of the ridge
HOOK_PLAY = 0.3
PILLAR = 7.0  # corner pillars for the lid screws
INSERT_HOLE_D = 4.0  # M3 heat-set insert, 4.6 mm outer diameter, 5.7 mm long (as on the valve node)
INSERT_HOLE_DEPTH = 10.5  # an M3 x 12 reaches 9 mm below the lid
SCREW_CLEAR_D = 3.4

# Board screws: M3 x 6 straight into the standoffs, as on the valve node.
STANDOFF_D = 8.0
STANDOFF_HOLE_D = 2.7
STANDOFF_HOLE_DEPTH = 6.5
STANDOFF_LEAD_D = 3.2
STANDOFF_LEAD_DEPTH = 0.6
BOARD_SCREW_L = 6.0

# --- Cable openings and clamps --------------------------------------------------------------------
# Every opening is a slot from the rim down, so that a cable with its plug on is laid in from the
# front. A tongue on the lid closes each slot again.
JACK_Z = T + 7.0  # middle of the plug opening of the bus jack
TERMINAL_Z = T + 3.3  # middle of the terminal's wire openings (3D model of the KF142R)
USB_Z = T + 1.63  # middle of the USB-C socket (shell 3.26 mm high)
SLOT_W = 8.0
USB_SLOT_W = 14.0
TONGUE_PLAY = 0.3
CLAMP_SCREW_X = 8.0  # clamp screws, either side of the cable
CLAMP_L = 8.0  # along the cable
BAR = (23.0, CLAMP_L, 4.0)
RIDGE = 1.0  # two ridges across the bar's underside, 45 degrees, that dig into the cable
POST_W = 7.5
CLAMP_SCREW_L = 12.0


class Clamp:
    """A saddle behind the slot that the cable lies on, and a post with a screw either side of it."""

    def __init__(self, x, axis_z, d, post):
        self.x, self.d = x, d
        self.saddle = axis_z - d / 2  # the cable runs straight to its connector
        self.post = self.saddle + post  # the bar stops here: the thinnest cable it still holds
        self.bar_z = self.saddle + d + RIDGE  # underside of the bar while its ridges just touch
        self.bite = CLAMP_SCREW_L - BAR[2] - (self.bar_z - self.post)  # thread in the post when the screw starts to press


CLAMPS = {
    "bus": Clamp(CONNECTORS["J2"]["at"][0], JACK_Z, BUS_CABLE_D, 5.0),
    "24vac": Clamp(CONNECTORS["J1"]["at"][0] - 1.5, TERMINAL_Z, AC_WIRE_D, 2.0),  # 1.5 mm off the terminal's middle: room to the pillar
}
USB_X = CONNECTORS["J3"]["at"][0]
for name, c in CLAMPS.items():
    if c.bite < 5.0:
        sys.exit(f"enclosure: the {name} clamp's screws hold in only {c.bite:.1f} mm of plastic")
    print(f"enclosure: {name} clamp holds from {c.post - c.saddle - RIDGE:.1f} mm, modelled at {c.d} mm with {c.bite:.1f} mm of thread")

x0, x1 = -GAP, W + GAP  # cavity
y0, y1 = -H - CABLE_SPACE, GAP
z_floor = -STANDOFF
z_bottom = z_floor - FLOOR
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def box(xa, xb, ya, yb, za, zb):
    return Pos(xa, ya, za) * Box(xb - xa, yb - ya, zb - za, align=Align.MIN)


def slab(grow, z_from, z_to, radius=None):
    """The cavity's outline grown by `grow` (negative: shrunk), as a solid between two heights."""
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(z_from)):
            with Locations((cx, cy)):
                RectangleRounded(x1 - x0 + 2 * grow, y1 - y0 + 2 * grow, radius if radius else max(INNER_R + grow, 0.5))
        extrude(amount=z_to - z_from)
    return p.part


def ridge_x(xa, xb, y, z, size):
    """A bar along x with a triangular section: its edge points to +y, both faces at 45 degrees."""
    plane = Plane(origin=(xa, y, z), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    return extrude(plane * Polygon((-0.5, -size - 0.5), (size, 0), (-0.5, size + 0.5), align=None), amount=xb - xa)


def compound(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


# --- Base ---------------------------------------------------------------------------------------
PILLARS = [(x0 + PILLAR / 2, y0 + PILLAR / 2), (x1 - PILLAR / 2, y0 + PILLAR / 2)]
base = slab(WALL, z_bottom, RIM_Z) - slab(0, z_floor, RIM_Z + 1)
for px, py in PILLARS:
    sx = -1 if px < cx else 1
    block = box(px - PILLAR / 2 - (1 if sx < 0 else 0), px + PILLAR / 2 + (1 if sx > 0 else 0), y0 - 1, y0 + PILLAR, z_floor - 0.5, RIM_Z)
    base = base + (block & slab(WALL, z_floor - 0.5, RIM_Z))
    base = base - Pos(px, py, RIM_Z - INSERT_HOLE_DEPTH) * Cylinder(INSERT_HOLE_D / 2, INSERT_HOLE_DEPTH + 1, align=ZMIN)
for x, y in HOLES:
    base = base + Pos(x, y, z_floor - 0.5) * Cylinder(STANDOFF_D / 2, STANDOFF + 0.5, align=ZMIN)
for x, y in HOLES:
    base = base - Pos(x, y, -STANDOFF_HOLE_DEPTH) * Cylinder(STANDOFF_HOLE_D / 2, STANDOFF_HOLE_DEPTH + 1, align=ZMIN)
    base = base - Pos(x, y, -STANDOFF_LEAD_DEPTH) * Cylinder(STANDOFF_LEAD_D / 2, STANDOFF_LEAD_DEPTH + 1, align=ZMIN)
# Pockets for the lid's hooks in the upper wall.
for xa, xb in HOOK_X:
    base = base - ridge_x(xa - 0.5, xb + 0.5, y1, HOOK_Z, HOOK - LIP_PLAY + HOOK_PLAY)
# Saddles, posts and slots.
for c in CLAMPS.values():
    base = base + box(c.x - CLAMP_SCREW_X - POST_W / 2, c.x + CLAMP_SCREW_X + POST_W / 2, y0 - 0.5, y0 + CLAMP_L, z_floor - 0.5, c.post)
    base = base - box(c.x - SLOT_W / 2, c.x + SLOT_W / 2, y0 - WALL - 1, y0 + CLAMP_L + 1, c.saddle, RIM_Z + 1)
    for side in (-1, 1):
        depth = CLAMP_SCREW_L - BAR[2] + 1.0
        base = base - Pos(c.x + side * CLAMP_SCREW_X, y0 + CLAMP_L / 2, c.post - depth) * Cylinder(STANDOFF_HOLE_D / 2, depth + 1, align=ZMIN)
USB_SLOT_Z = USB_Z - USB_PLUG[1] / 2 - 1.0
base = base - box(USB_X - USB_SLOT_W / 2, USB_X + USB_SLOT_W / 2, y0 - WALL - 1, y0 + 1, USB_SLOT_Z, RIM_Z + 1)

# On the wall: one screw through a tab above the box, two in the cable space, reached with the lid off.
TAB_W, TAB_H, TAB_T = 22.0, 15.0, 5.0
WALL_SCREW_D, WALL_SCREW_HEAD_D = 4.5, 9.0  # 4 mm wood screw, countersunk or pan head
tab_y = y1 + WALL + 7.5
with BuildSketch(Plane.XY.offset(z_bottom)) as tab_sketch:
    with Locations((cx, y1 + WALL + TAB_H / 2 - 2)):
        RectangleRounded(TAB_W, TAB_H + 4, 4)
tab = extrude(tab_sketch.sketch, amount=TAB_T) - slab(WALL - 0.5, z_bottom - 1, RIM_Z)
tab_hole = Pos(cx, tab_y, z_bottom - 1) * Cylinder(WALL_SCREW_D / 2, TAB_T + 2, align=ZMIN)
base = base + tab - tab_hole - Pos(cx, tab_y, z_bottom + 2.5) * Cylinder(WALL_SCREW_HEAD_D / 2, TAB_T, align=ZMIN)
WALL_SCREWS = [(30.0, y0 + 17.0), (67.0, y0 + 17.0)]
for x, y in WALL_SCREWS:
    base = base - Pos(x, y, z_bottom - 1) * Cylinder(WALL_SCREW_D / 2, FLOOR + 2, align=ZMIN)

# --- Board supports -------------------------------------------------------------------------------
# Where a hand presses on the board (the terminal's push buttons, the RJ45 plug and its latch, the
# two buttons, the USB plug), a block under the board carries the force to the floor. Pockets around
# the pins come from the footprints' pads.
POCKET_GAP = 1.0  # from a pad's edge to the block: room for the solder fillet


def footprint_pads(name):
    """(x, y, pad diameter) of every pad of an LCSC footprint in lib/, in footprint coordinates."""
    text = (REPO / "lib" / "lcsc" / "lcsc.pretty" / (name + ".kicad_mod")).read_text()
    pads = re.findall(r'\(pad "[^"]*" \w+ \w+\s*\(at (-?[\d.]+) (-?[\d.]+)(?: -?[\d.]+)?\)\s*\(size ([\d.]+) ([\d.]+)\)', text)
    if not pads:
        sys.exit("enclosure: no pads read from footprint %s" % name)
    return [(float(x), float(y), max(float(w), float(h))) for x, y, w, h in pads]


SUPPORTS = [  # x0, x1, y0, y1 around the footprint's origin (y down), pins
    ("J2", (-7.4, 7.4, -6.0, 8.0), footprint_pads("RJ45-TH_RJHSE-5080")),
    ("J1", (-5.7, 6.8, -5.1, 8.1), footprint_pads("CONN-TH_2P-P5.08_KF142R-5.08-2P")),
    ("SW1", (-3.5, 3.5, -3.5, 3.5), []),  # surface-mounted: nothing comes through the board
    ("SW2", (-3.5, 3.5, -3.5, 3.5), []),
    ("J3", (-4.5, 4.5, -10.0, -5.5), []),  # behind the socket's legs
]
for name, (lx0, lx1, ly0, ly1), pins in SUPPORTS:
    ox, oy = CONNECTORS[name]["at"]
    block = box(ox + lx0, ox + lx1, -(oy + ly1), -(oy + ly0), z_floor - 0.5, 0)
    if not args.no_pockets:
        for lx, ly, d in pins:
            block = block - Pos(ox + lx, -(oy + ly), z_floor) * Cylinder(d / 2 + POCKET_GAP, STANDOFF + 1, align=ZMIN)
    base = base + block

# --- Lid ------------------------------------------------------------------------------------------
lid_low = RIM_Z
lid = slab(WALL, lid_low, lid_low + LID_T, OUTER_R)
lip = slab(-LIP_PLAY, lid_low - LIP_H, lid_low + 0.5) - slab(-LIP_PLAY - LIP_W, lid_low - LIP_H - 1, lid_low + 1)
lid = lid + lip - box(x0 - 1, x1 + 1, y0 - 1, y0 + PILLAR + 1.0, lid_low - LIP_H - 1, lid_low)  # no lip along the lower wall: pillars and tongues are there
for xa, xb in HOOK_X:
    lid = lid + ridge_x(xa, xb, y1 - LIP_PLAY, HOOK_Z, HOOK)
for px, py in PILLARS:
    lid = lid - Pos(px, py, lid_low - 1) * Cylinder(SCREW_CLEAR_D / 2, LID_T + 2, align=ZMIN)
TONGUES = [(USB_X, USB_SLOT_W, USB_SLOT_Z + 0.5), (CLAMPS["bus"].x, SLOT_W, JACK_Z + BUS_CABLE_D / 2 + 0.5),
           (CLAMPS["24vac"].x, SLOT_W, CLAMPS["24vac"].saddle + BUS_CABLE_D + 0.5)]
for x, w, z in TONGUES:
    lid = lid + box(x - w / 2 + TONGUE_PLAY, x + w / 2 - TONGUE_PLAY, y0 - WALL, y0 - 0.2, z, lid_low + 0.5)
# A light tube from each LED to a thin place in the lid that lets the light through.
LEDS = {"D9": "POWER", "D10": "STATUS", "D11": "VALVES"}
TUBE_D, TUBE_BORE, TUBE_Z, WINDOW = 5.6, 3.2, T + 2.0, 0.4
for name in LEDS:
    x, y = CONNECTORS[name]["at"]
    lid = lid + Pos(x, -y, TUBE_Z) * Cylinder(TUBE_D / 2, lid_low - TUBE_Z + 0.5, align=ZMIN)
for name in LEDS:
    x, y = CONNECTORS[name]["at"]
    lid = lid - Pos(x, -y, TUBE_Z - 1) * Cylinder(TUBE_BORE / 2, lid_low + LID_T - WINDOW - TUBE_Z + 1, align=ZMIN)
lid_plain = lid  # before subtracting the outer-face engravings: strict superset of lid_closed, ~50x fewer faces
ENGRAVE = 0.6


def engrave(text, x, y, size, angle=0.0, align=(Align.CENTER, Align.CENTER)):
    plane = Plane.XY.offset(lid_low + LID_T - ENGRAVE) * Location((x, y, 0), (0, 0, angle))
    return extrude(plane * Text(text, size, font="Arial", align=align), amount=ENGRAVE + 1)


for name, label in LEDS.items():
    x, y = CONNECTORS[name]["at"]
    lid = lid - engrave(label, x, -y + 4.5, 5.5, 90, (Align.MIN, Align.CENTER))
    # A groove around the thin place shows where the light comes through, and where to open it if the plastic lets none through.
    lid = lid - Pos(x, -y, lid_low + LID_T - ENGRAVE) * (Cylinder(2.9, 2, align=ZMIN) - Cylinder(2.1, 2, align=ZMIN))
for x, label in ((USB_X + 3, "USB"), (CLAMPS["bus"].x, "BUS"), (CLAMPS["24vac"].x - 3, "24 V~")):
    lid = lid - engrave(label, x, y0 + 12, 7)
lid_closed = lid
lid = Pos(0, 0, -args.lid_drop) * lid

# --- Clamp bar ------------------------------------------------------------------------------------


def clamp_bar():
    """One bar, underside at z = 0, ridges down; both clamps use the same."""
    bar = Pos(0, 0, 0) * Box(*BAR, align=ZMIN)
    for y in (-2.2, 2.2):
        plane = Plane(origin=(-SLOT_W / 2 + 0.3, y, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        bar = bar + extrude(plane * Polygon((-RIDGE - 0.2, 0.2), (0, -RIDGE), (RIDGE + 0.2, 0.2), align=None), amount=SLOT_W - 0.6)
    for side in (-1, 1):
        bar = bar - Pos(side * CLAMP_SCREW_X, 0, -1) * Cylinder(SCREW_CLEAR_D / 2, BAR[2] + 2, align=ZMIN)
    return bar


one_bar = clamp_bar()
bars = {name: Pos(c.x, y0 + CLAMP_L / 2 + 0.2, c.bar_z + 0.01) * one_bar for name, c in CLAMPS.items()}

# --- Board envelope -------------------------------------------------------------------------------
# Connector bodies in footprint coordinates (x0, x1, y0, y1, height above the board, pin length
# below, y0 and y1 of the pin field).
BODIES = {
    "J2": (-7.87, 7.87, -6.49, 8.51, 13.2, 3.3, -2.0, 4.5),  # Amphenol RJHSE-5080
    "J1": (-5.8, 6.9, -5.61, 8.59, 13.7, 3.3, -4.9, 4.9),  # KF142R-5.08-2P, height with its push buttons (Kefa drawing KF142R-5.08 rev A)
    "J3": (-4.47, 4.47, -3.65, 3.65, 3.3, 0.6, -3.65, 3.65),
}


def connector_block(name):
    ox, oy = CONNECTORS[name]["at"]
    lx0, lx1, ly0, ly1, height, pins, py0, py1 = BODIES[name]
    return box(ox + lx0, ox + lx1, -(oy + ly1), -(oy + ly0), T, T + height), box(ox + lx0, ox + lx1, -(oy + py1), -(oy + py0), -pins, 0)


with BuildPart() as board_plate:
    with BuildSketch():
        with Locations((W / 2, -H / 2)):
            RectangleRounded(W, H, BOARD_R)
        with Locations((NOTCH["width"] / 2 - 5, -NOTCH["height"] / 2 + 5)):
            RectangleRounded(NOTCH["width"] + 10, NOTCH["height"] + 10, NOTCH["inner_radius"], mode=Mode.SUBTRACT)
        with Locations(*HOLES):
            Circle(1.6, mode=Mode.SUBTRACT)
    extrude(amount=T)
blocks = [connector_block(name) for name in BODIES]

# Parts whose footprint brings no 3D model: length, width, height, as large as the maker's drawing or, for the fuses
# and U4, the package allows. Where they sit comes from the placement file of `make fab`.
STAND_INS = {"F1": (7.98, 5.44, 2.0), "F2": (7.98, 5.44, 2.0), "F3": (4.73, 3.41, 1.5), "U4": (3.1, 3.1, 1.0),
             "SW1": (6.75, 5.15, 1.65), "SW2": (6.75, 5.15, 1.65)}
stand_ins = {"J3": connector_block("J3")[0]}
placement = REPO / "build" / HERE.name / "fab" / f"{HERE.name}-cpl-jlcpcb.csv"
if placement.exists():
    for row in csv.DictReader(placement.open()):
        if row["Designator"] in STAND_INS:
            l, w, h = STAND_INS[row["Designator"]]
            at = [float(row[k].removesuffix("mm")) for k in ("Mid X", "Mid Y")]
            stand_ins[row["Designator"]] = Pos(*at, T) * Rot(0, 0, float(row["Rotation"])) * Box(l, w, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
envelope = [board_plate.part] + [b for pair in blocks for b in pair]

# --- Cables and plugs -----------------------------------------------------------------------------
OUT = 30.0  # shown and checked this far below the box


def down(x, z, d, y_from, y_to=y0 - WALL - OUT):
    """A cable straight down from y_from."""
    return Location(Plane(origin=(x, y_from, z), z_dir=(0, -1, 0))) * Cylinder(d / 2, y_from - y_to, align=ZMIN)


def bus_plug(out):
    x = CONNECTORS["J2"]["at"][0]
    return box(x - 5.85, x + 5.85, -H - out, -H, JACK_Z - 4, JACK_Z + 4.1), down(x, JACK_Z, BUS_CABLE_D - 0.02, -H - out)


ac = CLAMPS["24vac"]
ac_wires = []
for side in (-1, 1):
    a = Vector(ac.x + side * (AC_WIRE_D / 2 + 0.05), y0 + CLAMP_L + 1, TERMINAL_Z)
    b = Vector(CONNECTORS["J1"]["at"][0] + side * 2.54, -H + 0.6, TERMINAL_Z)
    ac_wires += [down(a.X, a.Z, AC_WIRE_D - 0.02, a.Y), Location(Plane(origin=a, z_dir=b - a)) * Cylinder(AC_WIRE_D / 2 - 0.01, (b - a).length, align=ZMIN)]
mated = list(bus_plug(BUS_PLUG_OUT)) + ac_wires
usb = [box(USB_X - USB_PLUG[0] / 2, USB_X + USB_PLUG[0] / 2, -H - 0.5 - USB_PLUG[2], -H - 0.5, USB_Z - USB_PLUG[1] / 2, USB_Z + USB_PLUG[1] / 2),
       down(USB_X, USB_Z, USB_CABLE_D, -H - 0.5 - USB_PLUG[2])]
pulled = list(bus_plug(BUS_PLUG_OUT + BUS_PLUG_TRAVEL))

# --- The lid comes off -----------------------------------------------------------------------------
# It tips about the upper edge of the rim until its hooks are out of their pockets, then it is free.
# Checked against the base, the bars, the cables and the populated board at each step.
TILT_FREE = None
board_step = REPO / "build" / HERE.name / "fab" / f"{HERE.name}.step"
board_solids = import_step(str(board_step)).solids() if board_step.exists() else []
pivot = Axis((0, y1 + WALL, RIM_Z), (1, 0, 0))
still = {"base": base, **{f"{n} bar": b for n, b in bars.items()}, **{f"block {i}": b for i, (b, _) in enumerate(blocks)}, **stand_ins,
         **{f"cable {i}": c for i, c in enumerate(mated)}}
for i, solid in enumerate(board_solids):
    if solid.bounding_box().max.Z > T + 0.1:  # not the plate and what only hangs below it
        still[f"board solid {i}"] = solid
if not args.lid_drop and not args.no_pockets:
    from collide import _candidates, solid_bboxes  # noqa: E402

    still_names = list(still.keys())
    still_parts = list(still.values())
    still_sbbs = solid_bboxes(still_parts)
    worst = 0.0
    for angle in (0, 1, 2, 4, 6, 9, 12, 16, 20, 24, 28):
        tipped = lid_plain.rotate(pivot, -angle) if angle else lid_plain
        cand_idxs = [i for i in _candidates(still_parts, still_sbbs, tipped)
                     if not (still_names[i].startswith("board") and still_sbbs[i, 5] < TUBE_Z and angle == 0)]
        if not cand_idxs:
            continue
        # Test all candidates together first against the plain (un-engraved) lid; only if anything
        # exceeds the threshold do we check individually (and confirm against the engraved lid).
        all_common = tipped & Compound([still_parts[i] for i in cand_idxs])
        total_vol = all_common.volume if all_common is not None else 0.0
        worst = max(worst, total_vol)
        if total_vol > 0.5:
            tipped_exact = lid_closed.rotate(pivot, -angle) if angle else lid_closed
            for i in cand_idxs:
                name, part = still_names[i], still_parts[i]
                common = tipped & part
                volume = common.volume if common is not None else 0.0
                if volume > 0.5:
                    exact = tipped_exact & part
                    volume = exact.volume if exact is not None else 0.0
                    if volume > 0.5:
                        sys.exit(f"enclosure: the lid meets the {name} with {volume:.1f} mm3 when tipped by {angle} degrees")
    depth = (HOOK - LIP_PLAY)  # ridge behind the wall's face
    TILT_FREE = math.degrees(math.asin(min(1.0, depth / (RIM_Z - HOOK_Z))))
    print(f"enclosure: the lid tips open about its upper edge without meeting anything (largest overlap {worst:.2f} mm3); its hooks are free from about {TILT_FREE:.0f} degrees")

# --- Output ---------------------------------------------------------------------------------------
BUILD = args.out if args.out is not None else REPO / "build" / HERE.name
for sub in ("enclosure", "print", "views"):
    (BUILD / sub).mkdir(parents=True, exist_ok=True)
    if sub != "views":
        for stale in (BUILD / sub).iterdir():  # a renamed or dropped part must not stay behind for the collision check
            stale.unlink()

assembly = {"base": base, "lid": lid, "clamp-bars": compound(list(bars.values()))}
for name, part in assembly.items():
    if not part.is_valid:
        sys.exit(f"enclosure: {name} is not a valid solid")
    export_step(part, str(BUILD / "enclosure" / f"{name}.step"))
    bb = part.bounding_box()
    print(f"enclosure: {name}: {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm, {part.volume / 1000:.1f} cm3")
export_step(compound(envelope), str(BUILD / "envelope.step"))
export_step(compound(mated), str(BUILD / "plugs.step"))
export_step(compound(list(stand_ins.values())), str(BUILD / "stand-ins.step"))
(BUILD / "stand-ins.json").write_text(json.dumps(sorted(stand_ins)))
export_step(compound(usb + pulled), str(BUILD / "plugs-lid-open.step"))

PRINT = {
    "base": base,
    "lid": Rot(180, 0, 0) * lid,  # front face on the bed, tongues and light tubes up
    "clamp-bar-2x": Rot(180, 0, 0) * one_bar,  # ridges up
    "board-dummy": compound([board_plate.part] + [body for body, _ in blocks]),
}
if not args.lid_drop and not args.no_stl:
    import numpy as np  # noqa: E402

    for name, part in PRINT.items():
        bb = part.bounding_box()
        export_stl(Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * part, str(BUILD / "print" / f"{name}.stl"), tolerance=0.03, angular_tolerance=0.3)
    # Every edge of a closed mesh belongs to an even number of triangles (why: the valve node's script).
    open_meshes = []
    for name in PRINT:
        raw = (BUILD / "print" / f"{name}.stl").read_bytes()
        count = int(np.frombuffer(raw[80:84], dtype="<u4")[0])
        tris = np.frombuffer(raw[84:84 + 50 * count], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))["v"]
        verts = np.ascontiguousarray(np.rint(tris.reshape(-1, 3) * 1e4).astype(np.int32))
        _, index = np.unique(verts.view(np.dtype((np.void, 12))).ravel(), return_inverse=True)
        faces = index.reshape(-1, 3).astype(np.uint64)
        a = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
        b = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
        packed = (np.minimum(a, b) << np.uint64(32)) | np.maximum(a, b)
        _, uses = np.unique(packed, return_counts=True)
        if (uses % 2).any():
            open_meshes.append(f"{name} ({int((uses % 2).sum())} edges)")
    if open_meshes:
        sys.exit("enclosure: printed parts with open meshes: " + ", ".join(open_meshes))
    print(f"enclosure: all {len(PRINT)} printed meshes closed")
    print(f"enclosure: {len(assembly)} STEP files -> build/{HERE.name}/enclosure/, {len(PRINT)} STL files -> build/{HERE.name}/print/")
outer = base.bounding_box()
print(f"enclosure: outside {outer.size.X:.0f} x {y1 - y0 + 2 * WALL:.0f} mm ({outer.size.Y:.0f} mm with the tab above), {RIM_Z + LID_T - z_bottom:.0f} mm deep; inside {x1 - x0:.0f} x {y1 - y0:.0f} x {RIM_Z - z_floor:.0f} mm")

# --- Views ------------------------------------------------------------------------------------------
if not args.no_views and not args.lid_drop:
    from render3d import cut, render  # noqa: E402

    BODY, LID, BARC = (92, 98, 108), (160, 168, 180), (236, 120, 40)
    PCB, PART, CABLE, WHITE, RED, METAL = (40, 130, 70), (40, 40, 44), (120, 150, 190), (225, 225, 225), (200, 60, 50), (175, 178, 184)
    board_items = [(board_plate.part, PCB)] + [(b, PART) for b, _ in blocks]
    if board_solids:  # with a layout, show the real board instead of the blocks
        plate = max(board_solids, key=lambda s: s.bounding_box().size.X * s.bounding_box().size.Y)
        board_items = [(s, PCB if s is plate else PART) for s in board_solids]
        board_items += [(b, METAL) for b in stand_ins.values()]
    bar_items = [(b, BARC) for b in bars.values()]
    cable_items = [(mated[0], WHITE), (mated[1], CABLE)] + [(w, RED) for w in ac_wires] 
    screws = []
    for c in CLAMPS.values():
        for side in (-1, 1):
            screws.append((Pos(c.x + side * CLAMP_SCREW_X, y0 + CLAMP_L / 2, c.bar_z + BAR[2]) * Cylinder(2.75, 2.0, align=ZMIN), METAL))
    for x, y in HOLES:
        screws.append((Pos(x, y, T) * Cylinder(2.75, 2.0, align=ZMIN), METAL))

    V = BUILD / "views"
    UP = (0, 1, 0)  # on the wall, y is up
    inside = [(base, BODY)] + bar_items + board_items + cable_items + screws
    everything = inside + [(lid, LID)]
    render([(base, BODY), (lid, LID)] + cable_items, V / "closed.png", view=(-0.5, -0.55, 1.0), up=UP, size=(1300, 1300))
    render(inside, V / "open.png", view=(-0.45, -0.6, 1.0), up=UP, size=(1300, 1300))
    render(inside, V / "top.png", view=(0, 0, 1), up=UP, size=(1300, 1400))
    # The service case: lid off, USB plug in its socket, RJ45 plug pulled out.
    service = [(base, BODY)] + board_items + [(u, PART) for u in usb] + [(pulled[0], WHITE), (pulled[1], CABLE)] + [(w, RED) for w in ac_wires] + [(bars["24vac"], BARC)]
    render(cut(service, box(-10, 110, y0 - 30, -50, -20, 40)), V / "service.png", view=(-0.35, -0.8, 1.0), up=UP, size=(1600, 1000))
    render([(lid, LID)], V / "lid-inside.png", view=(-0.5, -0.6, -1.0), up=UP, size=(1300, 1300))
    render([(base, BODY)], V / "base.png", view=(-0.45, -0.6, 1.0), up=UP, size=(1300, 1300))
    # Sections seen from the left, wall at the bottom of the picture.
    for name, x_cut in (("bus", CLAMPS["bus"].x), ("24vac", ac.x + AC_WIRE_D / 2), ("usb", USB_X)):
        items = everything if name != "usb" else [(base, BODY), (lid, LID)] + board_items
        render(cut(items, box(x_cut, 200, -200, 100, -50, 100)), V / f"section-{name}.png", view=(-1, 0, 0), size=(1600, 520))
    # The hook, closed and tipped.
    keep = box((HOOK_X[0][0] + HOOK_X[0][1]) / 2, 100, -16, 12, 2, 40)
    render(cut([(base, BODY), (lid, LID)], keep), V / "hook-closed.png", view=(-1, 0, 0), size=(900, 800))
    render(cut([(base, BODY), (lid_closed.rotate(pivot, -24), LID)], keep), V / "hook-tipped.png", view=(-1, 0, 0), size=(900, 800))
    print(f"enclosure: {len(list(V.glob('*.png')))} views -> build/{HERE.name}/views/")
