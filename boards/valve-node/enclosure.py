"""Enclosure for the valve node: a sealed box that lies in a valve box in the ground.

    uv run python boards/valve-node/enclosure.py [--no-views] [--lid-drop MM]

Parts: base, lid, gasket, and three identical cable entries on one wall (two bus cables, the valve
wires), each with a nut, a stiff cone plate and a soft insert whose narrow rings the nut presses into
45 degree cones, sealing to the boss and around the cable; and a test piece of wall with one entry. What every dimension is for: docs/valve-node-enclosure.md.

Coordinates match the board STEP: origin at the board's top-left corner (as drawn in KiCad), x
right, y up (the board spans y = -height .. 0), board bottom face at z = 0. Board size, mounting
holes and connector positions come from mech.json, the same file the layout reads.

Written to build/valve-node/:
  enclosure/*.step   every part where it sits in the assembly, nuts where the insert's rings just touch their cones
  print/*.stl        one of each printed part, lying the way it is printed; `board-dummy` is the
                     board's outline with the connectors as blocks, for a test fit before boards exist
  envelope.step      the board as mech.json describes it, with connectors as blocks: stands in
                     for the board STEP in `make collide` until the layout exists
  plugs.step         the two mated RJ45 plugs as blocks; `make collide` checks them too
  plugs-lid-open.step  the programming plug on the UPDI header with its wires, lid open;
                     `make collide` checks it against everything but the lid, and against the board
  views/*.png        pictures; with a board STEP from `make fab` they show the real board

--lid-drop lowers the lid into the box; `make selftest` uses it to prove that the collision check
fails when the lid hits a connector. --updi-shift moves the programming plug along the header;
`make selftest` uses it to prove that a plug that does not sit on its pins is found. --no-pockets
fills the pockets that the board supports leave around the pins; `make selftest` uses it to prove
that the collision check sees the pins below the board. --thread-steps sets the sections per turn
of the threads; `make selftest` uses the coarse loft of the first print (8) to prove that a thread
with too little play is found.
"""
import argparse
import json
import math
import re
import sys
import warnings
from pathlib import Path

from build123d import (
    Align, Box, BuildPart, BuildSketch, Circle, Compound, Cone, Cylinder, Location, Locations, Mode, Plane, Polygon, Pos,
    RectangleRounded, Rot, Sphere, Vector, export_step, export_stl, extrude, loft,
)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
import printthread  # noqa: E402
from printthread import PITCH, PLAY, external_thread, internal_thread  # noqa: E402

warnings.filterwarnings("ignore", message="Boolean operation unable to clean")

args = argparse.ArgumentParser()
args.add_argument("--lid-drop", type=float, default=0.0)
args.add_argument("--updi-shift", type=float, default=0.0)
args.add_argument("--no-pockets", action="store_true")
args.add_argument("--no-views", action="store_true")
args.add_argument("--no-stl", action="store_true")
args.add_argument("--out", type=Path, default=None)
args.add_argument("--thread-steps", type=int, default=printthread.STEPS)
args = args.parse_args()
printthread.STEPS = args.thread_steps

mech = json.loads((HERE / "mech.json").read_text())
W, H, T = (mech["board"][k] for k in ("width", "height", "thickness"))
BOARD_R = mech["board"]["corner_radius"]
GAP = mech["clearance_to_enclosure"]  # board edge to the three walls without cable entries
HOLES = [(x, -y) for x, y in mech["mounting_holes"].values()]  # KiCad y down -> model y up
CONNECTORS = {k: v for k, v in mech["connectors"].items() if not k.startswith("_")}

# --- What the owner still has to measure (assumed until then) -----------------------------------
BUS_CABLE_D = 6.4  # outer diameter of the buried bus cable (measured by the owner)
VALVE_WIRE_D = 2.8  # outer diameter of one valve wire, with insulation (measured by the owner)
PLUG_BORE_D = 15.5  # smallest round hole a crimped RJ45 plug passes through (11.7 x 8.1 mm body plus latch)

# --- Box ----------------------------------------------------------------------------------------
WALL = 3.0
FLOOR = 3.0
STANDOFF = 5.0  # board bottom above the floor; mech.json allows 3.5 mm of pins below the board
CABLE_SPACE = 14.0  # board's connector edge to the entry wall: the plug stands 9.5 mm out of the jack
RIM_Z = 22.0  # top of the base; set by the cable entries, which have to end below the rim's top
INNER_R = 8.0  # corner radius of the cavity: the gasket follows it and leaves the corners to the lid screws
RIM = 7.0  # width of the rim on top of the base, from the cavity outwards
RIM_R = 3.0  # outer corner radius of rim and lid
RIM_T = 4.0  # thickness of the rim where it stands out beyond the wall, before its 45 degree underside
LID_T = 4.0

# Gasket: a flat printed ring in a groove, compressed by a narrow ridge under the lid. The lid
# stops on the rim, so the compression is set by geometry and not by how hard a screw is turned.
GROOVE_IN = 1.5  # from the cavity wall to the groove
GROOVE_W = 3.0
GROOVE_DEPTH = 2.5
GASKET_W = 2.6
GASKET_H = 2.0
TONGUE_W = 1.2
TONGUE_H = 1.0  # reaches 0.5 mm into the gasket
LIP_H = 5.0  # rib under the lid, inside the cavity: centres the lid and keeps it flat between the screws
LIP_W = 2.0
LIP_PLAY = 0.4

# Lid screws: M3 into heat-set inserts in the four corners, outside the gasket so that no screw
# hole leads inside.
SCREW_GAP = 1.0  # between groove and insert hole
INSERT_HOLE_D = 4.0  # hole for an M3 heat-set insert (4.6 mm outer diameter, 5.7 mm long)
INSERT_HOLE_DEPTH = 7.5
SCREW_CLEAR_D = 3.4
# Board screws: M3 x 6 straight into the printed standoffs, without inserts. The board is screwed
# down once, so the screw cuts its own thread into the plastic (owner, 2026-11-27). Through the
# 1.6 mm board that leaves 4.4 mm of thread in the standoff; the hole goes 2.1 mm deeper for the
# chips. At 8 mm the standoff is solid around the hole with five perimeters of 0.45 mm.
STANDOFF_D = 8.0
STANDOFF_HOLE_D = 2.7  # core hole for M3: prints about 0.2 mm smaller, the thread's core is 2.39 mm
STANDOFF_HOLE_DEPTH = 6.5
STANDOFF_LEAD_D = 3.2  # lead-in at the top, as wide as the board's hole, so that the screw starts straight
STANDOFF_LEAD_DEPTH = 0.6
BOARD_SCREW_L = 6.0

# --- Cable entry --------------------------------------------------------------------------------
# Measured along the entry's axis from the inside face of the wall, outwards ("s").
ENTRY_Z = T + 7.0  # axis height: middle of the plug opening of the bus jack
THREAD_D = 26.4
NECK_END = WALL + 4.5  # plain neck: the rim and the lid stand 4 mm out of the wall, the nut stays 0.5 mm clear of them
BOSS_END = NECK_END + 14.0  # tip of the threaded part; 11 mm of thread from WALL + 5.5 until 2026-12-03
# The seal has two parts. Inner end, like a cork: the seat narrows towards the shoulder in a
# shallow taper, and the insert is pushed in until it sticks. At 7 degrees, far below the angle
# of friction of TPU on PETG, it stays where it is pushed, and how hard the taper squeezes it is
# set by the force, not by the parts' sizes: a print tolerance moves only where it stops. The
# squeezed front of the insert seals all round at one cross-section: onto the boss, the knife
# slit of the bus insert shut, and the hole onto the cable. (Until 2026-12-03 a collar at the
# insert's front pressed into a 45 degree chamfer at the shoulder; it did not reach through to
# the cable, and pushed lengthwise the body widened, which opened the slit. A band 0.2 mm smaller
# than the insert after it would have depended on the print's sizes. Owner, both.) Outer end: a
# stiff cone plate sits in the mouth of the seat and stands out of it; the nut presses it
# directly. Around each cable it has a close sleeve that ends in a 45 degree cone, and the insert
# has a thin-walled nose around each cable that runs in the sleeve, its tip on the cone. Pushed
# lengthwise, the nose cannot widen in the sleeve, so it thickens inwards, onto the cable, over
# the sleeve's length: a stuffing box on the small face of one nose. (Until 2026-12-03 the noses
# were 2.1 mm long and free outside; with the collar cut off a printed insert, two valve wires
# held somewhat, not as well as wanted, owner. A free lip pushed lengthwise widens, hole and
# all.) The force runs nut - plate - noses - insert - taper - boss: in series, so noses and taper
# carry the same force, however the parts come out of the printer. (Until 2026-12-03 the insert
# rested on its noses at one end and a collar at the other at once, and whichever touched first
# took the force. Owner's objection.) The nut pushes the insert further into the taper as well;
# the shoulder stops it there. History: until 2026-12-01 the seat was a cone of 9 degrees with a
# solid 14 mm insert, which wedged and did not grip the cable; until 2026-12-02 a 7 mm insert
# shut in between washers (a stuffing box), which a nut turned by hand could not press hard
# enough to grip the cable (owner, both printed). Why: docs/valve-node-enclosure.md, "Cable
# entries".
SEAT_R = 9.2  # radius of the seat, with the flat roof of `teardrop`; 2.8 mm of wall to the thread's root
SEAT_PLAY = 0.2  # radial play of insert and cone plate in the seat: each goes in by hand
SEAT_START = 4.0  # the shoulder: seat on the outside, plug bore on the inside
INSERT_R = SEAT_R - SEAT_PLAY
TAPER_SLOPE = 0.27  # radius per length: 15 degrees, below the angle of friction; 7 degrees until 2026-12-03
TAPER_IN_R = 8.5  # at the shoulder: outside the corners of the plug bore's roof (8.39 mm)
TAPER_L = (SEAT_R - TAPER_IN_R) / TAPER_SLOPE  # from the shoulder outwards
TAPER_SQUEEZE = 0.1  # the model shows the insert pushed in by hand until it is squeezed this much behind its lead-in
SQUEEZE = 0.25  # what the nut is to reach
TOLERANCE = 0.2  # an insert printed this much smaller on the radius goes this much / TAPER_SLOPE further in
LEAD = 0.4  # the insert's front edge is bevelled by this much, with the seat's flat roof, as a lead-in
S_FRONT = SEAT_START + (INSERT_R - TAPER_SQUEEZE - TAPER_IN_R) / TAPER_SLOPE - LEAD  # the insert's front face
TOUCH = 0.01  # modelled gap where two parts are meant to just touch
# The cone plate stands PROUD out of the boss and the nut's end wall presses it. From the modelled
# position the nut pushes the insert further into the taper, to SQUEEZE and TOLERANCE more, at
# most until its front meets the shoulder, and presses the noses by about NOSE_CLOSE: 1.1 mm fills
# the gaps around a valve wire and in the sleeve. The plate stands out by no more than that
# travel, so that the nut has 9 mm of thread on the boss when it first meets the plate (owner,
# 2026-12-03: with the plate 4 mm out and 9.5 mm of nut thread, a nut stripped). PROUD +
# (BOSS_END - NECK_END) - NUT_THREAD has to be a whole number of pitches (`nut`).
PROUD = 3.0
PLATE_IN = 8.0  # length of the plate inside the seat: it takes the room the insert's body does not need (3 mm until 2026-12-03)
PLATE_T = PLATE_IN + PROUD
S_PLATE = BOSS_END - PLATE_IN  # inner face of the cone plate, where its sleeves open
SLEEVE_L = 4.0  # longer gains little: friction at the sleeve's wall takes the pressure off further in
SLEEVE_PLAY = 0.15  # radial, nose in sleeve: PETG holes print 0.2 to 0.3 mm small, so less in the print
PLATE_FLOOR = 1.0  # least PETG between a cone's narrow end and the plate's outer face
NOSE_GAP = 2.0  # from the insert's back face to the plate while the tips just touch
NOSE_L = NOSE_GAP + SLEEVE_L + SLEEVE_PLAY  # the tip's edge meets the cone SLEEVE_PLAY below the sleeve
S_BACK = S_PLATE - NOSE_GAP  # the insert's back face
NOSE_CLOSE = 1.1
CREEP = min((SQUEEZE - TAPER_SQUEEZE + TOLERANCE) / TAPER_SLOPE, S_FRONT - SEAT_START)  # the insert's way on into the taper
CLOSE = NOSE_CLOSE + CREEP / 2  # typical way of the nut from the model to tightened
NUT_D = 33.0
NUT_WALL = 4.5  # end wall; 3.0 mm until 2026-12-01
NUT_THREAD = 12.0  # 9.5 mm for a few hours on 2026-12-03
# Printing. The base lies on its floor, so the entries print lying down.
FLAT_R = 11.8  # the boss's underside is cut flat this far below the axis, 0.2 mm into the thread's core:
# the support under it comes off a plane instead of out of the thread

x0, x1 = -GAP, W + GAP  # cavity
y0, y1 = -H - CABLE_SPACE, GAP  # the entry wall is the one at y0, facing the board's connector edge
z_floor = -STANDOFF
z_bottom = z_floor - FLOOR
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def slab(grow: float, z_from: float, z_to: float, radius: float = None):
    """The cavity's outline grown by `grow` (negative: shrunk), as a solid between two heights."""
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(z_from)):
            with Locations((cx, cy)):
                RectangleRounded(x1 - x0 + 2 * grow, y1 - y0 + 2 * grow, radius if radius else max(INNER_R + grow, 0.2))
        extrude(amount=z_to - z_from)
    return p.part


def ring(grow_in: float, grow_out: float, z_from: float, z_to: float):
    return slab(grow_out, z_from, z_to) - slab(grow_in, z_from - 0.01, z_to + 0.01)


def corners():
    """(x, y, sx, sy) of the cavity's four corners; sx and sy point outwards."""
    return [(x, y, sx, sy) for x, sx in ((x0, -1), (x1, 1)) for y, sy in ((y0, -1), (y1, 1))]


def screw_points():
    """On each corner's diagonal, just outside the gasket groove."""
    reach = (INNER_R + GROOVE_IN + GROOVE_W + SCREW_GAP + INSERT_HOLE_D / 2) / math.sqrt(2) - INNER_R
    return [(x + sx * reach, y + sy * reach) for x, y, sx, sy in corners()]


def pillars(z_from: float, z_to: float):
    """The rim's outline carried down to the floor at the four corners: solid material for the lid screws."""
    size = INNER_R + RIM
    out = None
    for x, y, sx, sy in corners():
        block = Pos(x + sx * (RIM - size / 2), y + sy * (RIM - size / 2), z_from) * Box(size, size, z_to - z_from, align=ZMIN)
        out = block if out is None else out + block
    return slab(RIM, z_from, z_to, RIM_R) & out


def entry_frame(x: float) -> Location:
    """Local frame of a cable entry: origin on the inside face of the entry wall, z pointing outwards."""
    return Location(Plane(origin=(x, y0, ENTRY_Z), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))


def entry_boss():
    """What an entry adds to the wall (in the entry's frame), with a flat underside."""
    # The thread starts one pitch inside the neck, which is 0.2 mm wider than the thread: with the
    # two meeting face to face at NECK_END, the printed mesh had a seam of open edges there, and
    # the slicer dropped layers of the test piece (owner, 2026-12-04). The nut's thread is too
    # narrow to pass onto the neck either way.
    neck = Cylinder(THREAD_D / 2 + 0.2, NECK_END, align=ZMIN)
    boss = neck + Pos(0, 0, NECK_END - PITCH) * external_thread(THREAD_D, BOSS_END - NECK_END + PITCH)
    return boss - Pos(0, -FLAT_R - 10, -1) * Box(THREAD_D + 2, 20, BOSS_END + 2, align=ZMIN)


def teardrop(r: float, z: float):
    """A circle of radius `r` with a flat roof (in the entry's frame: local y is up).

    The roof is the circle's top tangent, from 45 degree flanks that touch the circle: nothing
    overhangs more than 45 degrees, the roof is a bridge 0.83 r wide, and the opening is nowhere
    narrower or higher than the circle.
    """
    k, t = math.sqrt(0.5), math.sqrt(2) - 1
    with BuildSketch(Plane.XY.offset(z)) as sketch:
        Circle(r)
        Polygon((0, 0), (k * r, k * r), (t * r, r), (-t * r, r), (-k * r, k * r), align=None)
    return sketch.sketch


def entry_bore():
    """What an entry removes: a bore the plug passes through, widening into the seat at a shoulder.

    Both lie down when the base is printed, so both have the flat roof of `teardrop`; insert and
    cone plate have the same outline with SEAT_PLAY less and go in one way only, roof up. The
    shoulder is chamfered at 45 degrees, round, down to the plug bore, which still prints: nothing
    of it overhangs more than that.
    """
    bore = extrude(teardrop(PLUG_BORE_D / 2, -1), amount=SEAT_START + 1 + 0.5)
    taper = loft([teardrop(TAPER_IN_R, SEAT_START), teardrop(SEAT_R, SEAT_START + TAPER_L)])
    seat = extrude(teardrop(SEAT_R, SEAT_START + TAPER_L - 0.01), amount=BOSS_END + 0.5 - SEAT_START - TAPER_L + 0.01)
    return bore + taper + seat


# Hole patterns: (diameter, [(u, v), ...], slit, allowance of the insert's holes, wall of its noses).
# A slit lets the insert go around a cable that already carries a plug; wires with free ends are
# pushed through closed holes. The bus insert's hole has the cable's size; a valve hole is 0.4 mm
# larger than the wire, since a small hole in TPU prints about that much smaller and a wire went
# only 1 mm into a smaller one (owner, 2026-12-01). The valve wires are 7 mm apart, so that the
# cones around them fit side by side in the plate. The insert's slit is cut with a knife after
# printing, from the middle of its roof into the hole: a printed slit of a few tenths in TPU closes
# up or strings. So the model of the insert has none.
PATTERNS = {
    "bus": (BUS_CABLE_D, [(0, 0)], True, 0.0, 1.5),
    "valve-2": (VALVE_WIRE_D, [(-3.5, 0), (3.5, 0)], False, 0.4, 1.0),
    "valve-4": (VALVE_WIRE_D, [(-3.5, -3.5), (3.5, -3.5), (-3.5, 3.5), (3.5, 3.5)], False, 0.4, 1.0),
    "blank": (0, [], False, 0, 0),
}
# The cone plate's holes are just larger than the cable. A valve wire is pushed through PETG: at
# 0.3 mm over the wire (3.1 mm) the printed hole came out too small and the wire did not pass
# (owner, 2026-12-02); small holes in PETG print 0.2 to 0.3 mm small, so 3.5 mm. The bus plate's
# halves go on from the side and keep 0.3 mm.
PLATE_ALLOW = {"bus": 0.3, "valve-2": 0.7, "valve-4": 0.7, "blank": 0}


def holes(pattern: str, squeeze: float, z_from: float, length: float, slot: int = 0):
    """Cutter for a hole pattern. `squeeze` < 0 makes the holes smaller than the cable, > 0 larger.

    `slot` 1 or -1 adds a slot from the hole up through the roof or down through the floor.
    """
    d, points = PATTERNS[pattern][:2]
    cutter = None
    for u, v in points:
        c = Pos(u, v, z_from - 1) * Cylinder((d + squeeze) / 2, length + 2, align=ZMIN)
        cutter = c if cutter is None else cutter + c
    if slot:
        cutter = cutter + Pos(0, slot * 10, z_from - 1) * Box(d + squeeze, 20, length + 2, align=ZMIN)
    return cutter


def seat_fill(z: float, length: float):
    """The seat's shape less SEAT_PLAY, from z to z + length: the outline of insert and cone plate."""
    return extrude(teardrop(SEAT_R - SEAT_PLAY, z), amount=length)


def nose_tip_r(pattern: str) -> float:
    """Outer radius of a nose: the hole of the insert plus the nose's wall."""
    d, _, _, allow, wall = PATTERNS[pattern]
    return (d + allow) / 2 + wall


def cone_plate(pattern: str, half: int = 0):
    """Stiff plate in the mouth of the seat with a sleeve around each cable, ending in a 45 degree cone.

    It stands PROUD out of the boss, and the nut's end wall presses it. The bus plate is split
    through its axis into two halves (`half` 1: upper, -1: lower) that go around the cable after
    the plug has passed: a slot would cut the cone open where the nose has to be pressed. The seat
    holds the halves together.
    """
    body = seat_fill(S_PLATE, PLATE_T)
    exit_r = (PATTERNS[pattern][0] + PLATE_ALLOW[pattern]) / 2
    sleeve_r = nose_tip_r(pattern) + SLEEVE_PLAY
    depth = sleeve_r - exit_r
    if PATTERNS[pattern][1]:
        assert SLEEVE_L + depth + PLATE_FLOOR <= PLATE_T + 1e-9, f"{pattern} cone plate too thin for its sleeves"
    for u, v in PATTERNS[pattern][1]:
        body = body - Pos(u, v, S_PLATE - 1) * Cylinder(exit_r, PLATE_T + 2, align=ZMIN)
        body = body - Pos(u, v, S_PLATE - 1) * Cylinder(sleeve_r, SLEEVE_L + 1, align=ZMIN)
        body = body - Pos(u, v, S_PLATE + SLEEVE_L) * Cone(sleeve_r, exit_r, depth, align=ZMIN)
    if half:
        body = body & Pos(0, half * 15, S_PLATE - 1) * Box(30, 30, PLATE_T + 2, align=ZMIN)
    return body


def insert(pattern: str):
    """Soft insert pushed into the taper by hand, its noses' tips just on their cones."""
    length = S_BACK - S_FRONT
    lead = loft([teardrop(INSERT_R - LEAD, S_FRONT), teardrop(INSERT_R, S_FRONT + LEAD)])
    body = lead + seat_fill(S_FRONT + LEAD - 0.01, length - LEAD + 0.01)
    for u, v in PATTERNS[pattern][1]:
        body = body + Pos(u, v, S_BACK - 0.5) * Cylinder(nose_tip_r(pattern), NOSE_L + 0.5 - TOUCH, align=ZMIN)
    cutter = holes(pattern, PATTERNS[pattern][3], S_FRONT, length + NOSE_L)
    return body - cutter if cutter is not None else body


def plates(pattern: str):
    """Cone plate of one entry in place; a bus plate as its two halves."""
    return [cone_plate(pattern, 1), cone_plate(pattern, -1)] if PATTERNS[pattern][2] else [cone_plate(pattern)]


def nut():
    """Where the insert's rings just touch their cones. The skirt starts a whole number of pitches after the boss thread, so both threads are in phase."""
    start = BOSS_END + PROUD - NUT_THREAD  # the end wall closes on the cone plate
    turns = (start - NECK_END) / PITCH
    assert start > NECK_END and abs(turns - round(turns)) < 1e-6, "nut thread out of phase with the boss thread"
    body = Pos(0, 0, start) * internal_thread(THREAD_D, NUT_THREAD, NUT_D)
    end_wall = Pos(0, 0, start + NUT_THREAD) * (Cylinder(NUT_D / 2, NUT_WALL, align=ZMIN) - Cylinder(PLUG_BORE_D / 2, NUT_WALL, align=ZMIN))
    body = body + end_wall
    for i in range(12):  # grip flutes
        a = math.radians(i * 30)
        body = body - Pos((NUT_D / 2 + 0.7) * math.cos(a), (NUT_D / 2 + 0.7) * math.sin(a), start - 1) * Cylinder(1.5, NUT_THREAD + NUT_WALL + 2, align=ZMIN)
    return body


# --- Entries, all on the wall that faces the board's connector edge ---------------------------------
bus_x = sorted(CONNECTORS[name]["at"][0] for name in ("J_IN", "J_OUT"))
valve_x = 2 * bus_x[1] - bus_x[0]  # the third entry at the same spacing; the valve terminal block stands behind it, at the far side of the board
ENTRIES = [(bus_x[0], "bus"), (bus_x[1], "bus"), (valve_x, "valve-4")]

# --- Base ---------------------------------------------------------------------------------------
one_boss = entry_boss()
one_bore = entry_bore()
base = slab(WALL, z_bottom, RIM_Z)
overhang = RIM - WALL
# The rim stands out beyond the wall. Its underside slopes at 45 degrees, so it prints without support.
z_rim = RIM_Z - RIM_T
with BuildSketch(Plane.XY.offset(z_rim - overhang)) as low:
    with Locations((cx, cy)):
        RectangleRounded(x1 - x0 + 2 * WALL, y1 - y0 + 2 * WALL, INNER_R + WALL)
with BuildSketch(Plane.XY.offset(z_rim)) as high:
    with Locations((cx, cy)):
        RectangleRounded(x1 - x0 + 2 * RIM, y1 - y0 + 2 * RIM, RIM_R)
rim = loft([low.sketch, high.sketch]) + slab(RIM, z_rim, RIM_Z, RIM_R)
base = base + rim + pillars(z_bottom, RIM_Z)
base = base - slab(0, z_floor, RIM_Z + 1)
for x, y in screw_points():
    base = base - Pos(x, y, RIM_Z - INSERT_HOLE_DEPTH) * Cylinder(INSERT_HOLE_D / 2, INSERT_HOLE_DEPTH + 1, align=ZMIN)
for x, y in HOLES:
    base = base + Pos(x, y, z_floor) * Cylinder(STANDOFF_D / 2, STANDOFF, align=ZMIN)
for x, y in HOLES:
    base = base - Pos(x, y, -STANDOFF_HOLE_DEPTH) * Cylinder(STANDOFF_HOLE_D / 2, STANDOFF_HOLE_DEPTH + 1, align=ZMIN)
    base = base - Pos(x, y, -STANDOFF_LEAD_DEPTH) * Cylinder(STANDOFF_LEAD_D / 2, STANDOFF_LEAD_DEPTH + 1, align=ZMIN)

# --- Lid ----------------------------------------------------------------------------------------
lid_z = RIM_Z - args.lid_drop
lid = slab(RIM, lid_z, lid_z + LID_T, RIM_R)
tongue_in = GROOVE_IN + (GROOVE_W - TONGUE_W) / 2
lid = lid + ring(tongue_in, tongue_in + TONGUE_W, lid_z - TONGUE_H, lid_z + 0.01)
lid = lid + ring(-LIP_PLAY - LIP_W, -LIP_PLAY, lid_z - LIP_H, lid_z + 0.01)
for x, y in screw_points():
    lid = lid - Pos(x, y, lid_z - 1) * Cylinder(SCREW_CLEAR_D / 2, LID_T + 2, align=ZMIN)

gasket_in = GROOVE_IN + (GROOVE_W - GASKET_W) / 2
gasket = ring(gasket_in, gasket_in + GASKET_W, RIM_Z - GROOVE_DEPTH, RIM_Z - GROOVE_DEPTH + GASKET_H)

# --- Entry parts in place ---------------------------------------------------------------------------
one_nut = nut()
# The nut's thread is the boss's grown by PLAY, but the solids are lofts through sections and can
# come closer than that between the sections. Measured on the solids themselves: a distance works
# where a boolean between two thread solids does not.
thread_gap = one_boss.distance_to(one_nut)
if thread_gap < PLAY - 0.05:
    sys.exit(f"enclosure: nut thread comes within {thread_gap:.2f} mm of the boss thread, play is {PLAY} mm")
print(f"enclosure: nut thread to boss thread {thread_gap:.2f} mm at the closest point (play {PLAY} mm)")
# Travel of the nut from the modelled position: until the nut's end wall meets the tip of the
# boss or its thread runs onto the plain neck, whichever comes first. It has to cover the insert
# moving on into the taper until the shoulder stops it, the noses' NOSE_CLOSE, and 0.5 mm for
# parts that print short.
TRAVEL = min(PROUD, BOSS_END + PROUD - NUT_THREAD - NECK_END)
NEEDED = CREEP + NOSE_CLOSE + 0.5
if TRAVEL < NEEDED:
    sys.exit(f"enclosure: the nut has {TRAVEL:.1f} mm to go, {NEEDED:.1f} mm needed")
# Insert and cone plate sit in the seat with SEAT_PLAY around them, and the noses end TOUCH short
# of their cones: nothing may overlap the base or another part, except the insert in the taper,
# which it has to fill all round: a thin ring just outside the taper's wall, just behind the
# insert's lead-in, must lie wholly inside the insert.
# The seat and taper sit wholly inside the boss's neck cylinder (r <= SEAT_R < THREAD_D/2 - DEPTH),
# so checking against a plain outer cylinder with the exact same bore is geometrically identical
# and avoids carrying the lofted thread surface through every boolean.
boss_seat = Cylinder(THREAD_D / 2, BOSS_END, align=ZMIN) - one_bore
taper_zone = Pos(0, 0, S_FRONT - 0.1) * Cylinder(SEAT_R + 2, SEAT_START + TAPER_L - S_FRONT + 0.2, align=ZMIN)
SHIFT = (SQUEEZE - TAPER_SQUEEZE) / TAPER_SLOPE  # the insert moved on to SQUEEZE for this check
z_ring = S_FRONT - SHIFT + LEAD + 0.1
r_ring = TAPER_IN_R + TAPER_SLOPE * (z_ring + 0.05 - SEAT_START)  # the taper's wall at the ring's far side
taper_ring = extrude(teardrop(r_ring + 0.1, z_ring), amount=0.05) - extrude(teardrop(r_ring, z_ring - 0.1), amount=0.25)
INSERTS = {pattern: insert(pattern) for pattern in PATTERNS}
PLATES = {pattern: plates(pattern) for pattern in PATTERNS}
for pattern in PATTERNS:
    soft, stiff = INSERTS[pattern], PLATES[pattern]
    for name, a, b in [("insert", soft - taper_zone, boss_seat)] + [("stiff part", part, boss_seat) for part in stiff] + [("insert", soft, part) for part in stiff]:
        touch = a & b
        if touch is not None and touch.volume > 1e-3:
            sys.exit(f"enclosure: a {pattern} {name} overlaps by {touch.volume:.3f} mm3")
    gap = taper_ring - Pos(0, 0, -SHIFT) * soft
    if gap is not None and gap.volume > 1e-3:
        sys.exit(f"enclosure: a {pattern} insert leaves {gap.volume:.3f} mm3 of the taper's wall untouched")
    squeezed = (soft & boss_seat).volume
    print(f"enclosure: {pattern} insert squeezed by the taper: {squeezed:.1f} mm3")
print(f"enclosure: nut travel {TRAVEL:.1f} mm from the model, {NEEDED:.1f} mm needed; {NUT_THREAD - PROUD:.1f} mm of thread on the boss when the nut meets the plate; insert and cone plate clear of the boss and of each other")
nuts = [entry_frame(x) * one_nut for x, _ in ENTRIES]
cone_plates = [entry_frame(x) * w for x, p in ENTRIES for w in PLATES[p]]
inserts = [entry_frame(x) * INSERTS[p] for x, p in ENTRIES]

# Test piece: one entry on a piece of wall, to try insert, cone plate and nut without printing the
# whole base. Boss, seat, shoulder and bore are those of the base, and it prints the same way: axis
# lying, the boss's flat underside and the wall's lower edge on the bed (no support needed), a
# foot on the inside to hold it by.
TEST_HALF_W = NUT_D / 2 + 2
TEST_TOP = 24.0  # wall height above the axis
TEST_FOOT = 20.0


def entry_test():
    plate = Pos(0, (TEST_TOP - FLAT_R) / 2, 0) * Box(2 * TEST_HALF_W, TEST_TOP + FLAT_R, WALL, align=ZMIN)
    foot = Pos(0, -FLAT_R + WALL / 2, -TEST_FOOT) * Box(2 * TEST_HALF_W, WALL, TEST_FOOT, align=ZMIN)
    return plate + foot + one_boss - one_bore


test_piece = entry_test()


def compound(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


# --- Board envelope -------------------------------------------------------------------------------
# Connector bodies in footprint coordinates (x0, x1, y0, y1, height above the board, pin length
# below, y0 and y1 of the pin field).
BODIES = {
    "J_IN": (-7.87, 7.87, -6.49, 8.51, 13.2, 3.3, -2.0, 4.5),  # Amphenol RJHSE-5080
    "J_OUT": (-7.87, 7.87, -6.49, 8.51, 13.2, 3.3, -2.0, 4.5),
    "J_VALVES": (-10.87, 11.99, -5.61, 8.59, 13.7, 3.3, -4.9, 4.9),  # KF142R-5.08-4P, height with its push buttons (Kefa drawing KF142R-5.08 rev A)
    "J_UPDI": (-1.27, 1.27, -1.27, 6.35, 8.5, 1.4, -1.27, 6.35),  # 1x3 header, 2.5 mm insulator and 6 mm pins; 3 mm below the insulator (C49257 listing)
}


def to_model(name: str, lx: float, ly: float):
    """Footprint coordinates -> model coordinates, with KiCad's counter-clockwise rotation."""
    c = CONNECTORS[name]
    a = math.radians(c["rotation"])
    kx = c["at"][0] + lx * math.cos(a) + ly * math.sin(a)
    ky = c["at"][1] - lx * math.sin(a) + ly * math.cos(a)
    return kx, -ky


def connector_block(name: str):
    lx0, lx1, ly0, ly1, height, pins, pin_y0, pin_y1 = BODIES[name]
    (ax, ay), (bx, by) = to_model(name, lx0, ly0), to_model(name, lx1, ly1)
    body = Pos(min(ax, bx), min(ay, by), T) * Box(abs(bx - ax), abs(by - ay), height, align=Align.MIN)
    (px, py), (qx, qy) = to_model(name, lx0, pin_y0), to_model(name, lx1, pin_y1)  # pin field, generous
    below = Pos(min(px, qx), min(py, qy), -pins) * Box(abs(qx - px), abs(qy - py), pins, align=Align.MIN)
    return body, below


with BuildPart() as board_plate:
    with BuildSketch():
        with Locations((W / 2, -H / 2)):
            RectangleRounded(W, H, BOARD_R)
        with Locations(*HOLES):
            Circle(1.6, mode=Mode.SUBTRACT)
    extrude(amount=T)
blocks = [connector_block(name) for name in BODIES]
envelope = [board_plate.part] + [b for pair in blocks for b in pair]

# --- Board supports -------------------------------------------------------------------------------
# The board rests on its four standoffs and spans 88 mm between them. Where a hand presses on it
# (the push buttons of the valve terminal block, an RJ45 plug with its latch, the programming plug),
# a block under the board carries the force to the floor, level with the standoffs. Each block
# leaves a pocket around every pin and solder joint below the board. Rectangles and pins in
# footprint coordinates; pins as (x, y, pad diameter), read from the footprints on the board.
POCKET_GAP = 1.0  # from a pad's edge to the block: room for the solder fillet


def footprint_pads(name: str):
    """(x, y, pad diameter) of every pad of an LCSC footprint in lib/, in footprint coordinates.

    Read from the file rather than typed in: a hand-typed list of the jack's contacts had the
    two rows of its zigzag mirrored (the upper row to the right instead of the left), and the
    overlapping pockets hid it from the collision check. The owner saw it on the print.
    """
    text = (REPO / "lib" / "lcsc" / "lcsc.pretty" / (name + ".kicad_mod")).read_text()
    pads = re.findall(r'\(pad "[^"]*" \w+ \w+\s*\(at (-?[\d.]+) (-?[\d.]+)(?: -?[\d.]+)?\)\s*\(size ([\d.]+) ([\d.]+)\)', text)
    if not pads:
        sys.exit("enclosure: no pads read from footprint %s" % name)
    return [(float(x), float(y), max(float(w), float(h))) for x, y, w, h in pads]


RJ45_PINS = footprint_pads("RJ45-TH_RJHSE-5080")  # 8 contacts in two rows, 2 plastic pegs
SUPPORTS = {
    "J_IN": ((-7.4, 7.4, -6.0, 8.0), RJ45_PINS),  # the jack's body, 0.5 mm inside the board edge
    "J_OUT": ((-7.4, 7.4, -6.0, 8.0), RJ45_PINS),
    "J_VALVES": ((-10.4, 11.5, -5.1, 8.1), footprint_pads("CONN-TH_4P-P5.08_KF142R-5.08-4P")),
    "J_UPDI": ((-4.5, 4.5, -3.0, 8.1), [(0, 2.54 * k, 1.7) for k in range(3)]),  # wider than the header: the pockets leave 2.6 mm each side
}


def board_support(name: str):
    (lx0, lx1, ly0, ly1), pins = SUPPORTS[name]
    (ax, ay), (bx, by) = to_model(name, lx0, ly0), to_model(name, lx1, ly1)
    block = Pos(min(ax, bx), min(ay, by), z_floor - 0.01) * Box(abs(bx - ax), abs(by - ay), STANDOFF + 0.01, align=Align.MIN)
    if args.no_pockets:
        return block
    for lx, ly, d in pins:
        px, py = to_model(name, lx, ly)
        block = block - Pos(px, py, z_floor - 1) * Cylinder(d / 2 + POCKET_GAP, STANDOFF + 2, align=ZMIN)
    return block


supports = [board_support(name) for name in SUPPORTS]
base = base + compound(supports)
# Add the threaded bosses, then cut their bores and the gasket groove (whose outer wall meets the top of each boss).
for x, _ in ENTRIES:
    base = base + entry_frame(x) * one_boss
for x, _ in ENTRIES:
    base = base - entry_frame(x) * one_bore
base = base - ring(GROOVE_IN, GROOVE_IN + GROOVE_W, RIM_Z - GROOVE_DEPTH, RIM_Z + 1)

# --- Mated plugs ----------------------------------------------------------------------------------
# What stands in front of the board's connector edge once the cables are plugged in. Not on the
# board, so not in its STEP: written to plugs.step, which `make collide` checks as well. The valve
# wires end in a terminal block on the board and add nothing here. (Pluggable screw terminals
# stood at the board edge before: a mated plug reached to 3.5 mm before the wall and could not be
# pulled.)
BUS_PLUG_OUT = 9.5  # an RJ45 plug stands this far out of the jack (assumed with the plug's cross-section, see above)
bus_plugs = [Pos(CONNECTORS[n]["at"][0] - 5.85, -H - BUS_PLUG_OUT, ENTRY_Z - 4) * Box(11.7, BUS_PLUG_OUT, 8.1, align=Align.MIN) for n in ("J_IN", "J_OUT")]

# The programming plug: a 3-pin Dupont housing (2.54 mm pitch, 14 mm long) on the UPDI header,
# with its three wires straight up. It is plugged and pulled with the lid off, so it is checked
# against the base and the parts in it, and against the board, but not against the lid. The
# housing has a hole over each pin, so it overlaps the board only if it misses its pins or meets a
# neighbour. The wires stand for the 6 mm of travel the plug needs to come off the pins as well.
DUPONT_H = 14.0
DUPONT_Z = T + 2.6  # on the header's insulator (2.54 mm in KiCad's model), with 0.06 mm to spare
UPDI_WIRE_D = 1.4
UPDI_WIRE_L = 40.0


def updi_plug(shift: float = 0.0, wire_length: float = UPDI_WIRE_L):
    pins = [to_model("J_UPDI", 0, k * 2.54) for k in range(3)]
    xs, ys = [p[0] for p in pins], [p[1] for p in pins]
    cx_, cy_ = (min(xs) + max(xs)) / 2 + shift, (min(ys) + max(ys)) / 2
    along_x = max(xs) - min(xs) > max(ys) - min(ys)
    lx, ly = (7.5, 2.5) if along_x else (2.5, 7.5)
    housing = Pos(cx_, cy_, DUPONT_Z) * Box(lx, ly, DUPONT_H, align=ZMIN)
    for px, py in pins:  # the contact's opening: deeper than the pin is long
        housing = housing - Pos(px + shift, py, DUPONT_Z - 0.1) * Box(1.0, 1.0, 6.6, align=ZMIN)
    wires = [Pos(px + shift, py, DUPONT_Z + DUPONT_H) * Cylinder(UPDI_WIRE_D / 2, wire_length, align=ZMIN) for px, py in pins]
    return housing, wires


updi_housing, updi_wires = updi_plug(args.updi_shift)

# --- Output ---------------------------------------------------------------------------------------
BUILD = args.out if args.out is not None else REPO / "build" / HERE.name
for sub in ("enclosure", "print", "views"):
    (BUILD / sub).mkdir(parents=True, exist_ok=True)
    if sub != "views":
        for stale in (BUILD / sub).iterdir():  # a renamed or dropped part must not stay behind for the collision check
            stale.unlink()

assembly = {
    "base": base, "lid": lid, "gasket": gasket,
    "nuts": compound(nuts), "plates": compound(cone_plates), "inserts": compound(inserts),
}
for name, part in assembly.items():
    if not part.is_valid:
        sys.exit(f"enclosure: {name} is not a valid solid")
    export_step(part, str(BUILD / "enclosure" / f"{name}.step"))
    bb = part.bounding_box()
    print(f"enclosure: {name}: {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm, {part.volume / 1000:.1f} cm3")
export_step(compound(envelope), str(BUILD / "envelope.step"))
export_step(compound(bus_plugs), str(BUILD / "plugs.step"))
export_step(compound([updi_housing] + updi_wires), str(BUILD / "plugs-lid-open.step"))

# Printed parts, each lying the way it is printed. Material and count per enclosure in the name.
flip = Rot(180, 0, 0)
PRINT = {
    "base": base,
    "lid": flip * lid,  # top face on the bed, gasket ridge up
    "gasket-tpu": gasket,
    "nut-3x": flip * one_nut,  # end wall on the bed, thread axis upright
}
# Stand-in for the board in a test fit: the outline with its holes and the connectors as blocks.
PRINT["board-dummy"] = compound([board_plate.part] + [body for body, _ in blocks])
for pattern in PATTERNS:
    count = "-2x" if pattern == "bus" else ""  # two bus entries per box
    PRINT[f"insert-{pattern}-tpu{count}"] = INSERTS[pattern]  # front face down, noses up
    if PATTERNS[pattern][2]:
        PRINT[f"plate-{pattern}-upper{count}"] = flip * PLATES[pattern][0]  # outer face down, cones up
        PRINT[f"plate-{pattern}-lower{count}"] = flip * PLATES[pattern][1]
    else:
        PRINT[f"plate-{pattern}"] = flip * PLATES[pattern][0]
PRINT["entry-test"] = entry_frame(0) * test_piece  # axis lying, the boss's flat on the bed
if not args.lid_drop and not args.no_stl:
    for name, part in PRINT.items():
        bb = part.bounding_box()
        export_stl(Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * part, str(BUILD / "print" / f"{name}.stl"), tolerance=0.03, angular_tolerance=0.5)
    # A valid solid can still give a mesh with open edges where two faces meet; a slicer then drops
    # layers (the test piece of 2026-12-04). Every edge of a closed mesh belongs to an even number of
    # triangles: two, or four where two surfaces touch along a line, as at 14 edges of the nut's
    # thread loft, which have printed well since 2026-11-16. An edge of one triangle is open.
    import numpy as np  # noqa: E402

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
with_nuts = Compound([base] + nuts).bounding_box()
# The nuts are modelled where everything just touches; tightened, they stand about CLOSE closer to the wall.
print(f"enclosure: outside {with_nuts.size.X:.0f} x {with_nuts.size.Y - CLOSE:.0f} x {outer.size.Z + LID_T:.0f} mm over the tightened nuts "
      f"({with_nuts.size.Y:.0f} mm loose), "
      f"{outer.size.X:.0f} x {y1 - y0 + 2 * RIM:.0f} mm without them; inside {x1 - x0:.0f} x {y1 - y0:.0f} x {RIM_Z - z_floor:.0f} mm")

# --- Views ----------------------------------------------------------------------------------------
if not args.no_views and not args.lid_drop:
    from render3d import cut, render  # noqa: E402

    BODY, LID, SOFT, NUT, PLATE = (92, 98, 108), (150, 158, 170), (236, 120, 40), (60, 64, 72), (205, 210, 216)
    PCB, PART, CABLE = (40, 130, 70), (40, 40, 44), (120, 150, 190)
    board_items = [(board_plate.part, PCB)] + [(b, PART) for b, _ in blocks]
    board_step = BUILD / "fab" / f"{HERE.name}.step"
    if board_step.exists():  # with a layout, show the real board instead of the blocks
        from build123d import import_step

        solids = import_step(str(board_step)).solids()
        plate = max(solids, key=lambda s: s.bounding_box().size.X * s.bounding_box().size.Y)
        board_items = [(s, PCB if s is plate else PART) for s in solids]
    entry_items = [(n, NUT) for n in nuts] + [(w, PLATE) for w in cone_plates] + [(i, SOFT) for i in inserts]
    cables = [entry_frame(x) * Pos(0, 0, -(CABLE_SPACE - BUS_PLUG_OUT)) * Cylinder(BUS_CABLE_D / 2, 70, align=ZMIN) for x, p in ENTRIES if p == "bus"]
    plugs = bus_plugs
    # Valve wires: straight from the insert's holes to the block's wire openings, over the board.
    WIRE_OPENING_Z = T + 3.3  # middle of an opening above the board's top (3D model of the KF142R)
    WIRE_POLES = (-7.62, -2.54, 2.54, 7.62)  # the four openings, in the block's footprint coordinates
    face = BODIES["J_VALVES"][3]
    wires = []
    for (u, v), pole in zip(sorted(PATTERNS["valve-4"][1]), WIRE_POLES):
        start = Vector(valve_x + u, y0, ENTRY_Z + v)
        px, py = to_model("J_VALVES", pole, face - 1.0)
        end = Vector(px, py, WIRE_OPENING_Z)
        wires.append(entry_frame(valve_x) * Pos(u, v, 0) * Cylinder(VALVE_WIRE_D / 2, 70, align=ZMIN))
        wires.append(Location(Plane(origin=start, z_dir=end - start)) * Cylinder(VALVE_WIRE_D / 2, (end - start).length, align=ZMIN))
        wires.append(Pos(start) * Sphere(VALVE_WIRE_D / 2))
    cable_items = [(c, CABLE) for c in cables] + [(p, (225, 225, 225)) for p in plugs] + [(w, (200, 60, 50)) for w in wires]
    # The programming plug, drawn with short wires so that the board stays visible from above.
    _, short = updi_plug(args.updi_shift, wire_length=12)
    updi_items = [(updi_housing, (30, 30, 34))] + [(w, c) for w, c in zip(short, ((230, 200, 40), (200, 60, 50), (40, 40, 44)))]

    V = BUILD / "views"
    inside = [(base, BODY), (gasket, SOFT)] + entry_items + board_items + cable_items + updi_items
    render([(base, BODY), (lid, LID)] + entry_items + cable_items, V / "closed.png", view=(-0.7, -1.3, 0.9))
    render(inside, V / "open.png", view=(-0.6, -1.0, 1.4))
    render(inside, V / "top.png", view=(0, 0, 1), up=(0, 1, 0))

    # Section along a bus cable: everything on the far side of the plane through the entry axis.
    x_cut = bus_x[0]
    everything = [(base, BODY), (lid, LID), (gasket, SOFT)] + entry_items + board_items + cable_items
    render(cut(everything, Pos(x_cut + 100, cy, 0) * Box(200, 400, 200)), V / "section.png", view=(-1, 0, 0), size=(1600, 640))
    near = Pos(x_cut + 100, y0 - 5, ENTRY_Z) * Box(200, 62, 60)
    render(cut(everything, near), V / "section-entry.png", view=(-1, 0, 0), size=(1600, 1100))
    # The same through the valve entry and on to the terminal block, cut at the block's third pole.
    x_valve = CONNECTORS["J_VALVES"]["at"][0] + 2.54
    render(cut(everything, Pos(x_valve + 100, cy, 0) * Box(200, 400, 200)), V / "section-valve.png", view=(-1, 0, 0), size=(1600, 640))

    # One bus entry taken apart along its axis, seen from outside, in the order the parts go in:
    # insert, the two halves of the cone plate, nut. Each part moves out by the same gap.
    frame = entry_frame(bus_x[0])
    halves = PLATES["bus"]
    order = [(INSERTS["bus"], SOFT), (halves[0] + halves[1], PLATE), (one_nut, NUT)]
    apart, end = [], BOSS_END
    for part, colour in order:
        bb = part.bounding_box()
        shift = end + 5 - bb.min.Z
        end = bb.max.Z + shift
        apart.append((frame * Pos(0, 0, shift) * part, colour))
    apart.append((frame * Pos(0, 0, -4) * Cylinder(BUS_CABLE_D / 2, 130, align=ZMIN), CABLE))
    keep = Pos(bus_x[0] - 3, y0, ENTRY_Z) * Box(40, 50, 80)
    render(cut([(base, BODY)], keep) + apart, V / "entry-parts.png", view=(-1.1, -1.0, 0.8), size=(1600, 1000))
    # The test piece with a valve insert, cone plate and nut, cut through one column of wires.
    tf = entry_frame(0)
    half = Pos(PATTERNS["valve-4"][1][1][0] + 50, 0, 0) * Box(100, 200, 200)
    valve_wires = [Pos(u, v, -25) * Cylinder(VALVE_WIRE_D / 2, 70, align=ZMIN) for u, v in PATTERNS["valve-4"][1]]
    test_items = [(test_piece, BODY), (one_nut, NUT), (INSERTS["valve-4"], SOFT)] + [(w, PLATE) for w in PLATES["valve-4"]]
    test_items += [(w, (200, 60, 50)) for w in valve_wires]
    # The wall piece itself is cut through its axis: OpenCascade returned an empty solid for it cut
    # through the wires' plane.
    pieces = cut([(tf * test_piece, BODY)], tf * Pos(50, 0, 0) * Box(100, 200, 200)) + cut([(tf * shape, colour) for shape, colour in test_items[1:]], tf * half)
    render(pieces, V / "entry-test.png", view=(-1, -0.35, 0.5), size=(1600, 1000))
    # The programming plug on its header, lid off, with what stands around it.
    ux, uy = to_model("J_UPDI", 0, 2.54)
    render(cut([(base, BODY)] + board_items + updi_items, Pos(ux, uy, 0) * Box(36, 26, 80)), V / "updi.png", view=(-0.9, -1.2, 0.9), size=(1400, 1000))
    # The floor without the board: standoffs and the supports under the connectors.
    render([(base, BODY)], V / "supports.png", view=(-0.5, -0.9, 1.6), size=(1600, 1100))
    # The entry wall from outside and a little below: the flat underside of each boss, the flat
    # roof of each bore.
    render([(base, BODY)], V / "entries-front.png", view=(0, -1, -0.25), up=(0, 0, 1), size=(1600, 800))
    # Section through a board standoff with its screw: M3 x 6 through the board into the core hole.
    hx, hy = HOLES[0]
    SCREW = (175, 178, 184)
    screw = Pos(hx, hy, T) * Cylinder(2.75, 3.0, align=ZMIN) + Pos(hx, hy, T - BOARD_SCREW_L) * Cylinder(1.5, BOARD_SCREW_L, align=ZMIN)
    near = Pos(hx + 9, hy, (z_bottom + T + 3) / 2) * Box(18, 22, T + 3 - z_bottom + 1)
    render(cut([(base, BODY), (screw, SCREW)] + board_items, near), V / "standoff.png", view=(-1, -0.25, 0.15), up=(0, 0, 1), size=(1200, 1000))
    print(f"enclosure: 12 views -> build/{HERE.name}/views/")
