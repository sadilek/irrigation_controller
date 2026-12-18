"""Placement and routing of the controller. Run via `make layout BOARD=controller`.

The reasoning for every decision is in docs/controller-layout.md. In short:

  * Logic on the left, 24 VAC on the right, because the bus jack has its pins in that order. The
    boundary runs down x = 50 and ends in the jack. The converter module, the relay, the
    optocoupler, the drain resistors and two capacitors are the only parts that stand across it.
  * Everything that carries 24 VAC, the reservoir, the surge paths and the switching loop of the
    3.3 V converter are drawn here by coordinates. What is left on the logic side is connected by
    the grid router (tools/gridroute.py), inside a region that ends 3 mm before any 24 VAC copper.

Coordinates: millimetres from the top-left corner of the board's bounding rectangle, x right, y down.
"""
import os

import pcbnew
from kilayout import Layout, write_rules

HERE = os.path.dirname(os.path.abspath(__file__))
F, B = pcbnew.F_Cu, pcbnew.B_Cu

# --- Rules --------------------------------------------------------------------------------------
# Net classes (docs/controller-spec.md, "Layout rules").
CLASSES = {
    "AC": {"clearance": 0.6, "track_width": 0.8, "via_diameter": 0.8, "via_drill": 0.4},
    "Drain": {"clearance": 0.2, "track_width": 0.5},
    "BusPower": {"clearance": 0.2, "track_width": 0.8, "via_diameter": 0.8, "via_drill": 0.4},
    "Power": {"clearance": 0.2, "track_width": 0.5},
}
PATTERNS = [
    # The 24 VAC pair, before and behind fuses and relay. Not "AC_*": a net gets the rules of every
    # pattern it matches, and AC_OK, the monitor's answer, is on the logic side of U5.
    ("AC_?", "AC"),
    ("AC_F?", "AC"),
    ("AC_IN_?", "AC"),
    ("RES_?", "AC"),  # the reservoir
    ("SPARE_?", "AC"),  # carries 24 VAC once its two solder jumpers are bridged
    ("MON_LED", "AC"),
    ("NC_K1_*", "AC"),  # the relay's unused contacts
    ("NC_U1_Remote", "AC"),  # U1's remote pin belongs to its input side
    ("DRAIN_?", "Drain"),  # the middle of each pair of drain resistors
    ("BUS_12V", "BusPower"),
    ("V12_D3", "BusPower"),
    ("+12V", "Power"),
    ("VSYS", "Power"),
    ("+3V3", "Power"),
    ("VBUS", "Power"),
    ("SW", "Power"),
    ("GND", "Power"),
]
RULES = """
(version 1)

# Inside the 24 VAC side. The net class says the same, but a zone's own clearance setting goes before
# its net class (KiCad 10.0.1): without this rule the reservoir's copper may come within 0.25 mm.
# First in the file, because the last rule that matches wins.
(rule "inside the 24 VAC side"
	(condition "A.NetClass == 'AC' && B.NetClass == 'AC'")
	(constraint clearance (min 0.6mm)))

# The 24 VAC side keeps 3 mm from everything else (docs/controller-spec.md, "Layout rules").
(rule "24 VAC to logic"
	(condition "A.NetClass == 'AC' && B.NetClass != 'AC' && B.NetClass != 'Drain'")
	(constraint clearance (min 3mm)))

# Two resistors in series lead from each side to a middle net. Each body keeps 1.8 mm between its
# pads, so the sides stay 3.6 mm apart over the surface.
(rule "drain resistors, middle net"
	(condition "A.NetClass == 'Drain' && B.NetClass != 'Drain'")
	(constraint clearance (min 1.5mm)))

# Inside the jack the pins are 1.02 mm apart: the one place where 24 VAC and logic are closer than
# 3 mm. Both items have to lie in the pin field for the exception to apply.
(rule "24 VAC to logic at the jack pins"
	(condition "A.NetClass == 'AC' && B.NetClass != 'AC' && A.intersectsArea('jack') && B.intersectsArea('jack')")
	(constraint clearance (min 0.4mm)))
# Spare 2 leaves the jack's front row between the 24 VAC pin and the plastic peg.
(rule "spare wire 2 past the 24 VAC pin"
	(condition "A.NetName == 'SPARE_2' && B.NetName == 'AC_A' && A.intersectsArea('jack') && B.intersectsArea('jack')")
	(constraint clearance (min 0.3mm)))
# The jumpers' pads are 0.3 mm apart anyway.
(rule "24 VAC tracks at the solder jumpers"
	(condition "A.NetClass == 'AC' && B.NetClass == 'AC' && (A.memberOfFootprint('JP*') || B.memberOfFootprint('JP*'))")
	(constraint clearance (min 0.3mm)))

# Keep-outs. KiCad 10.0.1 does not report a track inside a rule area that forbids tracks, so each
# keep-out is also a rule of its own here (`make selftest` draws a track into each).
(rule "no copper in the isolation gap"
	(condition "A.intersectsArea('isolation') && A.NetClass != 'Drain'")
	(constraint disallow track via zone))
(rule "screw heads and standoffs"
	(condition "A.intersectsArea('keepout-top') || A.intersectsArea('keepout-bottom')")
	(constraint disallow track via))

# An open solder jumper is two pads 0.3 mm apart, whatever nets they are on.
(rule "solder jumper gap"
	(condition "A.Type == 'Pad' && B.Type == 'Pad' && A.memberOfFootprint('JP*') && B.memberOfFootprint('JP*')")
	(constraint clearance (min 0.2mm)))
"""
write_rules(HERE, "controller", CLASSES, PATTERNS, RULES)

L = Layout(HERE, "controller")
L.clear()
L.outline_from_mech()
L.place_mounting_holes()
L.place_connectors()  # J1, J2, J3, LEDs, buttons: positions shared with the enclosure (mech.json)


def put(name, x, y, rot=0):
    L.place(name, x, y, rot=rot, label=False)


# --- Placement: across the boundary -------------------------------------------------------------
X_GAP = 50.0  # middle of the boundary
put("U1", 48.7, 10, 180)  # converter module, input pins on the right
put("C_Y1", X_GAP, 15.5, 180)
put("C_Y2", X_GAP, 19, 180)
put("R_DRAIN_2", X_GAP - 2.35, 24, 180)
put("R_DRAIN_1", X_GAP + 2.35, 24, 180)
put("K1", 42.5, 30.3)  # coil on the left, contacts on the right
put("U5", X_GAP, 44.2, 180)
put("R_DRAIN_4", X_GAP - 2.35, 48.4, 180)
put("R_DRAIN_3", X_GAP + 2.35, 48.4, 180)

# --- Placement: 24 VAC side ---------------------------------------------------------------------
put("F2", 76.5, 42.0, 270)  # 15.2 mm high and bendable: away from the terminal block, whose buttons take force
put("F1", 81.4, 43, 90)
put("D1", 88.9, 42.8, 270)
put("BR1", 93.2, 35.7, 270)
# Bodies of 13 x 13 mm: 0.5 mm between them, 1 mm to the board edge. Chamfered corners: +
put("C1", 66.7, 8.9, 90)
put("C2", 80.3, 8.9, 90)
put("C3", 92.4, 22.5, 90)
put("C4", 78.9, 26.1, 270)
put("C_RES", 56.3, 14.5)
put("D2", 61.5, 59, 90)
put("JP2", 51.3, 53.2, 90)
put("JP1", 54.3, 53.2, 90)
put("R_MON", 58.5, 48, 90)
put("TP_RES_P", 60.5, 19.5)
put("TP_RES_N", 64.5, 19.5)

# --- Placement: logic ---------------------------------------------------------------------------
put("U3", 13, 11)  # the antenna stands out over the notch in the board
put("C_MOD_HF", 4.6, 9.4, 270)
put("C_MOD", 2.6, 10.1, 270)
put("C_EN", 3.3, 13.6, 180)
put("R_EN", 3.3, 15.4)
put("R_IO2", 3.3, 17.2)
put("R_IO8", 15.2, 21.3, 90)
put("R_BOOT", 17, 21.3, 90)
# 12 V and the 3.3 V converter, input from the right, output towards the module
put("C_12V_1", 43.6, 14.5, 180)
put("C_12V_2", 43.6, 17.2, 180)
put("D4", 39.6, 23.5)
put("C_IN", 34.6, 22.5, 90)
put("C_IN_HF", 32.7, 22.5, 90)
put("U2", 30, 23, 180)
put("C_BST", 27.1, 22.48, 90)
put("L1", 21.9, 23, 180)
put("C_OUT_1", 18.9, 29.0, 270)
put("C_OUT_2", 21.8, 29.0, 270)
put("C_SS", 28.2, 26.4, 270)
put("R_FB_BOT", 31.8, 26.2)
put("R_FB_TOP", 31.8, 27.9, 180)
# Relay driver
put("D8", 37.6, 34.2, 270)
put("Q1", 37.5, 40)
put("R_GATE", 33.5, 39.1)
put("R_GATE_PD", 33.5, 40.95)
put("R_LED_REL", 29, 34.5)
# RS485: transceiver, bias, TVS at the jack
put("D6", 44.5, 52.6, 90)
put("U4", 36, 51)
put("C_RS485", 39.2, 48.4, 90)
put("R_BIAS_A", 39.4, 54.6)
put("R_BIAS_B", 39.4, 57.4)
put("R_RXD", 31.5, 49.23, 270)
put("R_DIR", 31.5, 52.3, 270)
# 12 V to the jack: TVS at the jack, fuse, diode; voltage measurement
put("D5", 38.5, 64.4, 90)
put("F3", 33, 64.0, 270)
put("D3", 28, 64.0, 270)
put("R_SENSE_TOP", 33, 58.6)
put("R_SENSE_BOT", 33, 56.8)
put("C_SENSE", 8.6, 19.7, 270)  # at the module's analogue input
# USB
put("U6", 14, 58.6, 90)
put("R_CC1", 8, 59.5, 90)
put("R_CC2", 18.4, 59, 90)
put("C_VBUS", 20.4, 59, 90)
put("R_VBUS", 22.4, 59, 90)
put("D7", 23, 52, 90)
put("R_LED_PWR", 9, 37)
put("R_LED_ST", 16, 37)
# Test pads
for name, x, y in (("3V3", 25, 31), ("12V", 33, 31), ("GND", 29, 31), ("A", 35, 45), ("B", 38.5, 45), ("IO0", 5, 20.8), ("IO2", 1.9, 19.9),
                   ("IO8", 23.5, 16.5), ("LOG_RX", 24, 12), ("LOG_TX", 27.5, 12)):
    put("TP_" + name, x, y)
L.check_all_placed()

# --- Silkscreen ---------------------------------------------------------------------------------
# Function labels instead of reference designators, as on the valve node; the assembly drawing has those.
L.text("CONTROLLER", 12.0, 48.6, 1.4)
L.text("rev A", 12.0, 50.9, 1.0)
for name, label in (("D9", "POWER"), ("D10", "STATUS"), ("D11", "VALVES")):
    x, y = L.mech["connectors"][name]["at"]
    L.text(label, x, y - 1.7, 0.8)
for name, label in (("SW1", "RESET"), ("SW2", "BOOT")):
    x, y = L.mech["connectors"][name]["at"]
    L.text(label, x, y, 0.8)
L.text("USB", 14.0, 54.2, 0.8)
for i, (line, size) in enumerate((("< BUS JACK", 1.0), ("24VAC INSIDE!", 0.8), ("NO ETHERNET", 0.8))):
    L.text(line, 66.2, 62.5 + 1.8 * i, size, align="left")
L.text("24VAC IN, MAX 30V", 88.5, 54.4, 0.8)
L.text("F1 1A", 81.4, 35.5, 0.8)
L.text("F2 0.75A", 75.0, 49.2, 0.8)
L.text("F3 0.2A", 33.0, 68.6, 0.8)
L.text("SPARE", 56.0, 50.6, 0.8)
for label, name, dx, dy in (("3V3", "TP_3V3", 0, -1.6), ("GND", "TP_GND", 0, -1.6), ("12V", "TP_12V", 0, -1.6), ("A", "TP_A", -1.7, 0), ("B", "TP_B", 1.7, 0),
                            ("IO0", "TP_IO0", 0, 1.6), ("IO2", "TP_IO2", 0, 1.6), ("IO8", "TP_IO8", 0, 1.6), ("RX", "TP_LOG_RX", 0, -1.6),
                            ("TX", "TP_LOG_TX", 0, -1.6), ("R+", "TP_RES_P", 0, 1.7), ("R-", "TP_RES_N", 0, 1.7)):
    x, y = L.pad(name, 1)
    L.text(label, x + dx, y + dy, 0.8)
# Pin 1, where the part hides its own mark or has none: U5, U1, the relay's coil, the three connectors.
for x, y in ((56.3, 46.9), (59.4, 13.2), (42.5, 26.8), (77.9, 57.6), (58.5, 62.4), (8.5, 62.3)):
    L.dot(x, y)
# The boundary between 24 VAC and logic, where no part covers it.
for y1, y2 in ((0.8, 2.5), (20.9, 22.4), (25.6, 27.0), (50.0, 51.2)):
    L._line(X_GAP, y1, X_GAP, y2, pcbnew.F_SilkS)
L.text("LOGIC", 47.4, 26.3, 0.8)
L.text("24VAC", 52.9, 26.3, 0.8)
L.ruler(22.0, -8.0)

# --- Areas --------------------------------------------------------------------------------------
W, H = L.mech["board"]["width"], L.mech["board"]["height"]


def rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


# The isolation gap: a 3 mm strip down the boundary, wider under the parts that stand across it.
GAP_L, GAP_R = X_GAP - 1.5, X_GAP + 1.5
L.rule_area("isolation", [F, B], rect(GAP_L, -1, GAP_R, 27.2))
L.rule_area("isolation", [F, B], rect(44.0, 27.2, 56.2, 41.2))  # relay, coil to contacts
L.rule_area("isolation", [F, B], rect(46.4, 41.2, 53.6, 47.2))  # optocoupler
L.rule_area("isolation", [F, B], rect(GAP_L, 47.2, GAP_R, 50.4))
# Named area the rules refer to; it forbids nothing itself. It is the jack's body.
JACK_Y, JACK_L, JACK_R = 55.0, 44.4, 57.2
L.rule_area("jack", [F, B], rect(JACK_L, JACK_Y, JACK_R, H), tracks=False, vias=False, pours=False)
L.keepouts_from_mech()  # screw heads on top, standoffs below


def pad(name, number):
    return L.pad(name, number)


def spread(net, name, number, offsets, width=0.8, via=(0.8, 0.4), layer=F):
    """Vias beside a pad, joined to it: ties the pad to its net's copper on the other layer."""
    x, y = pad(name, number)
    for dx, dy in offsets:
        L.track(net, layer, [(x, y), (x + dx, y + dy)], width)
        L.via(net, x + dx, y + dy, *via)


# --- 24 VAC: terminal block, fuses, rectifier ---------------------------------------------------
PIN_ROWS = 7.62  # each pole of the terminal block has a rear and a front pin
j1a, j1b = (81.96, 57.60), (87.04, 57.60)
for net, (x, y) in (("AC_IN_A", j1a), ("AC_IN_B", j1b)):
    L.track(net, F, [(x, y), (x, y + PIN_ROWS)], 1.5)
f2_in, f2_out, f1_in, f1_out = pad("F2", 1), pad("F2", 2), pad("F1", 1), pad("F1", 2)
L.track("AC_IN_A", F, [j1a, (f1_in[0], j1a[1] - (j1a[0] - f1_in[0])), f1_in], 1.5)
X_F2_FEED = 78.7  # between F2 and F1, clear of F1's other pad
L.track("AC_IN_A", F, [f1_in, (X_F2_FEED, f1_in[1]), (X_F2_FEED, f2_in[1] + X_F2_FEED - f2_in[0]), f2_in], 1.2)
d1_a, d1_b = pad("D1", 1), pad("D1", 2)
br_a, br_b = pad("BR1", 3), pad("BR1", 4)
L.track("AC_F1", F, [f1_out, (d1_a[0] - abs(d1_a[1] - f1_out[1]), f1_out[1]), d1_a], 1.2)
L.track("AC_F1", F, [d1_a, (br_a[0], d1_a[1] - (br_a[0] - d1_a[0])), br_a], 1.0)
L.track("AC_IN_B", F, [j1b, (j1b[0], 50.0), (d1_b[0], 50.0 - (d1_b[0] - j1b[0])), d1_b], 1.2)
L.track("AC_IN_B", F, [d1_b, (92.5, d1_b[1]), (br_b[0], d1_b[1] - (br_b[0] - 92.5)), br_b], 1.0)

# --- Reservoir: + on the top layer, - on the bottom layer ---------------------------------------
TOP_RIGHT = [(GAP_R + 0.1, 0.5), (92.2, 0.5), (99.5, 8.6), (99.5, 34.6), (72.0, 34.6), (72.0, 26.2), (62.0, 26.2), (62.0, 22.0), (GAP_R + 0.1, 22.0)]
for net, layer in (("RES_P", F), ("RES_N", B)):
    z = L.zone(net, layer, outline=TOP_RIGHT)
    z.SetLocalClearance(pcbnew.FromMM(0.6))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)  # solid, except at the converter's pins
for name in ("C1", "C2", "C3", "C4"):
    spread("RES_N", name, 2, [(-2.0, 0.8), (2.0, 0.8)])
spread("RES_N", "BR1", 2, [(-2.2, 0)])
spread("RES_N", "C_Y2", 1, [(2.2, 0)])
spread("RES_N", "TP_RES_N", 1, [(2.0, 0)])
L.track("RES_N", F, [pad("C_RES", 2), pad("U1", 1)], 0.8)

# --- 24 VAC: relay, TVS at the jack, jack, monitor ----------------------------------------------
com_a, com_b, no_a, no_b = pad("K1", 11), pad("K1", 21), pad("K1", 14), pad("K1", 24)
d2_a, d2_b = pad("D2", 1), pad("D2", 2)
pin = {n: pad("J2", n) for n in range(1, 9)}  # 1 AC_A, 2 AC_B, 3 +12 V, 4 spare 1, 5 spare 2, 6 GND, 7 B, 8 A
# Wire a from F2 to the relay: bottom layer, from F2's through-hole pad, between the two pairs of contacts.
x_mid = (com_b[0] + no_b[0]) / 2
L.track("AC_F2", B, [f2_out, (f2_out[0] - (f2_out[1] - 42.5), 42.5), (x_mid + 1.5, 42.5), (x_mid, 41.0), (x_mid, com_a[1] + (x_mid - com_a[0])), com_a], 1.0)
# Wire b from the terminal block: bottom layer.
L.track("AC_IN_B", B, [j1b, (j1b[0], 56.0), (j1b[0] - 1.4, 54.6), (com_b[0] + 1.5, 54.6), (com_b[0], 53.1), com_b], 1.0)
# Behind the relay: both wires pass the TVS on their way to the jack.
L.track("AC_B", F, [no_b, (no_b[0], d2_b[1] - 2.4), (no_b[0] - 2.4, d2_b[1]), d2_b], 1.0)
L.track("AC_A", F, [no_a, (71.2, no_a[1] + 71.2 - no_a[0]), (71.2, d2_a[1] - 2.4), (68.8, d2_a[1]), d2_a], 1.0)
L.track("AC_A", F, [d2_a, (JACK_R + pin[1][1] - d2_a[1], d2_a[1]), (JACK_R, pin[1][1])], 0.8)
L.track("AC_A", F, [(JACK_R, pin[1][1]), pin[1]], 0.8)
y_edge = 59.85
L.track("AC_B", F, [d2_b, (JACK_R + y_edge - d2_b[1], d2_b[1]), (JACK_R, y_edge)], 0.8)
L.track("AC_B", F, [(JACK_R, y_edge), (JACK_R - (pin[2][1] - y_edge), pin[2][1]), pin[2]], 0.8)
# Monitor U5 and its resistor, drain resistors, spare pair's jumpers.
mon_led, mon_b = pad("U5", 1), pad("U5", 2)
r_led, r_a = pad("R_MON", 2), pad("R_MON", 1)
L.track("AC_B", F, [mon_b, (no_b[0], mon_b[1])], 0.8)
L.track("MON_LED", F, [mon_led, (r_led[0] - (r_led[1] - mon_led[1]), mon_led[1]), r_led], 0.8)
jp1_sp, jp1_ac, jp2_sp, jp2_ac = pad("JP1", 1), pad("JP1", 2), pad("JP2", 1), pad("JP2", 2)
y_jp = jp1_ac[1] - 0.1  # 0.4 mm to the jumper's other pad
x_d2 = d2_a[0] + 2.9  # both branches leave behind the TVS, seen from the jack
L.via("AC_A", x_d2, d2_a[1], 0.8, 0.4)
L.track("AC_A", B, [(x_d2, d2_a[1]), (r_a[0], d2_a[1] - (x_d2 - r_a[0])), (r_a[0], y_jp)], 0.8)
L.via("AC_A", r_a[0], y_jp, 0.8, 0.4)
L.track("AC_A", F, [jp1_ac, (jp1_ac[0] + 0.3, y_jp), (r_a[0], y_jp), r_a], 0.8)
v_b = (pin[2][0], 51.3)
L.via("AC_B", 57.0, mon_b[1], 0.8, 0.4)
L.track("AC_B", B, [(57.0, mon_b[1]), (57.0, v_b[1] - (57.0 - v_b[0])), v_b], 0.8)
L.via("AC_B", *v_b, 0.8, 0.4)
dr_b = pad("R_DRAIN_3", 1)
L.track("AC_B", F, [v_b, (dr_b[0], v_b[1] - (dr_b[0] - v_b[0])), dr_b], 0.8)
L.track("AC_B", F, [v_b, (jp2_ac[0] + 0.3, v_b[1] + 0.2), (jp2_ac[0], jp2_ac[1] - 0.1)], 0.8)
# Spare 1 goes straight up. Spare 2 is on the jack's front row: on the bottom layer towards the plug,
# round the 24 VAC pin, between it and the peg.
x4, x5 = pin[4][0], pin[5][0]
L.track("SPARE_1", F, [pin[4], (x4, 58.9), (jp1_sp[0], 58.9 - (jp1_sp[0] - x4)), (jp1_sp[0], JACK_Y)], 0.8)
L.track("SPARE_1", F, [(jp1_sp[0], JACK_Y), (jp1_sp[0], jp1_sp[1] + 0.25)], 0.8)  # 0.6 mm to the jumper's other side
X_PEG, Y_PLUG, Y_SP = 55.1, 64.2, 55.5
L.track("SPARE_2", B, [pin[5], (x5, Y_PLUG - 0.8), (x5 + 0.8, Y_PLUG), (X_PEG - 1.3, Y_PLUG), (X_PEG, Y_PLUG - 1.3), (X_PEG, Y_SP + 1.0), (X_PEG - 1.0, Y_SP), (jp2_sp[0], Y_SP)], 0.8)
L.via("SPARE_2", jp2_sp[0], Y_SP, 0.8, 0.4)
L.track("SPARE_2", F, [(jp2_sp[0], Y_SP), (jp2_sp[0], jp2_sp[1] + 0.25)], 0.8)
# Drain resistor before the relay: wire b comes on the bottom layer between the relay's contacts.
dr_a = pad("R_DRAIN_1", 1)
L.track("AC_IN_B", B, [com_b, (60.15, com_b[1] - (com_b[0] - 60.15)), (60.15, 25.2), (58.95, 24.0), (55.9, 24.0)], 0.5)
L.via("AC_IN_B", 55.9, 24.0, 0.8, 0.4)
L.track("AC_IN_B", F, [(55.9, 24.0), dr_a], 0.5)
for a, b, net in (("R_DRAIN_1", "R_DRAIN_2", "DRAIN_1"), ("R_DRAIN_3", "R_DRAIN_4", "DRAIN_2")):
    L.track(net, F, [pad(a, 2), pad(b, 1)], 0.5)

# --- Bus jack, logic side: TVS first ------------------------------------------------------------
d6_a, d6_b = pad("D6", 1), pad("D6", 2)
L.track("BUS_A", F, [pin[8], (pin[8][0], 58.7), (d6_a[0], 58.7 - (pin[8][0] - d6_a[0])), (d6_a[0], JACK_Y)], 0.3)
L.track("BUS_A", F, [(d6_a[0], JACK_Y), d6_a], 0.3)
L.track("BUS_B", F, [pin[7], (pin[7][0], 59.4)], 0.2)
L.track("BUS_B", F, [(pin[7][0], 59.4), (pin[7][0], 58.5), (d6_b[0], 58.5 - (pin[7][0] - d6_b[0])), (d6_b[0], JACK_Y)], 0.3)
L.track("BUS_B", F, [(d6_b[0], JACK_Y), d6_b], 0.3)
spread("GND", "D6", 3, [(-0.5, -1.5), (0.5, -1.5)], width=0.6, via=(0.6, 0.3))
# +12 V leaves the jack's front row towards the plug side and runs below the peg: TVS, fuse, diode.
d5_k, d5_gnd, f3_bus, f3_in = pad("D5", 1), pad("D5", 2), pad("F3", 2), pad("F3", 1)
d3_k = pad("D3", 1)
Y_12V = 67.6
L.track("BUS_12V", F, [pin[3], (pin[3][0], Y_12V - 1.0), (pin[3][0] - 1.0, Y_12V), (JACK_L, Y_12V)], 0.8)
L.track("BUS_12V", F, [(JACK_L, Y_12V), (d5_k[0] + Y_12V - d5_k[1], Y_12V), d5_k, f3_bus], 0.8)
L.track("V12_D3", F, [f3_in, d3_k], 0.8)
# Ground of the jack: one wide track to the TVS's ground pad, and the ground copper from there.
y_gnd = 58.9
L.track("GND", B, [pin[6], (pin[6][0], y_gnd), (JACK_L, y_gnd)], 0.8)
L.track("GND", B, [(JACK_L, y_gnd), (d5_gnd[0] + 1.2, y_gnd), (d5_gnd[0], y_gnd + 1.2), (d5_gnd[0], 60.3)], 0.8)
L.track("GND", F, [d5_gnd, (d5_gnd[0], 60.3)], 1.5)
L.via("GND", d5_gnd[0], 60.3, 0.8, 0.4)
L.via("GND", d5_gnd[0] + 1.5, d5_gnd[1], 0.8, 0.4)
L.via("GND", d5_gnd[0] - 1.5, d5_gnd[1], 0.8, 0.4)

# --- 12 V and the 3.3 V converter ---------------------------------------------------------------
u1_12, u1_gnd = pad("U1", 6), pad("U1", 7)
c5, c6, cy1, cy2 = pad("C_12V_1", 1), pad("C_12V_2", 1), pad("C_Y1", 2), pad("C_Y2", 2)
d4_12, d4_k = pad("D4", 2), pad("D4", 1)
coil_12, coil_sw = pad("K1", "A1"), pad("K1", "A2")
L.track("+12V", F, [u1_12, c5, c6, (c6[0], 20.0), (d4_12[0], 20.0 + c6[0] - d4_12[0]), d4_12, (d4_12[0], 29.4), coil_12], 1.0)
L.track("+12V", F, [(c5[0], cy1[1]), cy1], 0.8)
d8_k, d8_a = pad("D8", 1), pad("D8", 2)
L.track("+12V", F, [coil_12, (d8_k[0] + 1.9, coil_12[1]), d8_k], 0.8)
q_d = pad("Q1", 3)
L.track("COIL", F, [coil_sw, (q_d[0] + 2.14, coil_sw[1]), q_d], 0.5)
L.track("COIL", F, [d8_a, (d8_a[0] + 1.66, coil_sw[1]), (q_d[0] + 2.14, coil_sw[1])], 0.5)
L.track("GND", F, [u1_gnd, pad("C_12V_1", 2), pad("C_12V_2", 2)], 1.0)
for x, y in ((40.4, 14.5), (40.4, 17.2), (42.1, 19.2)):
    L.via("GND", x, y, 0.8, 0.4)
L.track("GND", F, [pad("C_12V_1", 2), (40.4, 14.5)], 0.8)
L.track("GND", F, [pad("C_12V_2", 2), (40.4, 17.2)], 0.8)
L.track("GND", F, [pad("C_12V_2", 2), (42.1, 19.2)], 0.8)
spread("GND", "C_Y2", 2, [(0.0, 2.0)])
for name in ("R_DRAIN_2", "R_DRAIN_4"):
    spread("GND", name, 2, [(-1.6, 0.0)], width=0.4, via=(0.6, 0.3))
# Input loop: capacitors, VIN and GND pins side by side, all on the top layer (TI SLUSEA4D, 12.1).
vin, gnd, sw, bst, ss, fb = (pad("U2", n) for n in (3, 4, 5, 6, 7, 8))
ci, ci_g, ch, ch_g = pad("C_IN", 1), pad("C_IN", 2), pad("C_IN_HF", 1), pad("C_IN_HF", 2)
L.track("VSYS", F, [d4_k, ci], 1.2)
L.track("VSYS", F, [ci, ch], 0.8)
L.track("VSYS", F, [ch, (ch[0] - 0.9, vin[1] + 0.05), (vin[0] + 0.5, vin[1]), vin], 0.3)
L.track("GND", F, [ci_g, ch_g], 0.8)
L.track("GND", F, [ch_g, (ch_g[0] - 0.9, gnd[1] - 0.05), (gnd[0] + 0.5, gnd[1]), gnd], 0.3)
for x, y in ((32.2, 20.3), (33.4, 20.3), (34.6, 19.6), (30.9, 20.9), (35.9, 20.4)):
    L.via("GND", x, y)
L.track("GND", F, [(32.2, 20.3), ch_g, (33.4, 20.3)], 0.5)
L.track("GND", F, [(34.6, 19.6), ci_g, (35.9, 20.4)], 0.5)
L.track("GND", F, [(30.9, 20.9), ch_g], 0.4)
cb, cb_sw, l_sw, l_out = pad("C_BST", 1), pad("C_BST", 2), pad("L1", 1), pad("L1", 2)
L.track("SW", F, [sw, (28.6, sw[1]), (28.6 - abs(sw[1] - cb_sw[1]), cb_sw[1])], 0.3)
L.track("SW", F, [(28.0, cb_sw[1]), (l_sw[0], cb_sw[1])], 0.8)
L.track("BST", F, [bst, (28.5, bst[1]), (28.0, cb[1]), cb], 0.3)
c_ss = pad("C_SS", 1)
L.track("SS", F, [ss, (28.75, ss[1]), (c_ss[0], ss[1] + 0.55), c_ss], 0.3)
r_fb1, r_fb2 = pad("R_FB_BOT", 1), pad("R_FB_TOP", 2)
L.track("FB", F, [fb, (fb[0], 24.5), (r_fb1[0], 24.5 + r_fb1[0] - fb[0]), r_fb1, r_fb2], 0.3)
# The feedback's own wire to the output capacitors. It carries the net's name only once the router is done:
# otherwise the supply of the transceiver would join it on the way.
r_top = pad("R_FB_TOP", 1)
c_out2 = pad("C_OUT_2", 1)
n_before = len(L.manual)
L.track("FB", F, [(c_out2[0] + 0.75, c_out2[1]), (24.0, c_out2[1])], 0.2)  # from the edge of the pad: its middle stays free for the router
L.via("FB", 24.0, c_out2[1])
L.track("FB", B, [(24.0, c_out2[1]), (33.9, c_out2[1])], 0.2)
L.via("FB", 33.9, c_out2[1])
L.track("FB", F, [(33.9, c_out2[1]), (33.9 - abs(r_top[1] - c_out2[1]), r_top[1]), r_top], 0.2)
SENSE = L.manual[n_before:]
L.zone("+3V3", F, outline=[(17.5, 21.2), (20.3, 21.2), (20.3, 26.4), (23.0, 26.4), (23.0, 28.5), (17.5, 28.5)], solid=True, priority=2)
for x in (18.2, 19.6, 21.1, 22.5):  # ground of the output capacitors
    L.via("GND", x, 32.0)
    L.track("GND", F, [(x, 32.0), (x, 30.6)], 0.5)

# --- Module, buttons, USB -----------------------------------------------------------------------
L.solid("U3", 49)
L.solid("U4", 9)
for dy in (-2.1, 2.1):  # beside its pad, not in it: an open hole there drinks the solder
    L.track("GND", F, [pad("U4", 9), (36.0, 51.0 + dy)], 0.6)
    L.via("GND", 36.0, 51.0 + dy)
c_tx, c_tx_g, u4_v = pad("C_RS485", 1), pad("C_RS485", 2), pad("U4", 8)
L.track("+3V3", F, [c_tx, (c_tx[0] - (u4_v[1] - c_tx[1]), u4_v[1]), u4_v], 0.3)
spread("GND", "C_RS485", 2, [(-0.8, -0.7), (0.8, -0.7)], width=0.4, via=(0.6, 0.3))
ux, uy = 13.0, 11.0
for dx in (-0.99, 0.99):
    for dy in (-0.99, 0.99):
        L.via("GND", ux + dx, uy + dy)
for x in (8.2, 9.8, 11.4, 13.0, 14.6, 16.2, 17.8):  # ground along the antenna's foot
    L.via("GND", x, 7.35)
    L.track("GND", F, [(x, 7.35), (x, 6.1)], 0.3)
x, y = pad("U3", 2)
L.track("GND", F, [(x, y), (8.2 - (y - 7.35), y), (8.2, 7.35)], 0.3)
for n in ("A1", "B12", "A12", "B1"):  # ground pads at the socket's ends: a neighbour on one side, the shell on the other
    L.solid("J3", n)
x, y = pad("U3", 51)  # its corner pad beside the USB pair
L.track("GND", F, [(x, y), (19.65, y)], 0.4)
L.via("GND", 19.65, y)
for name, net in (("SW1", "EN"), ("SW2", "BOOT")):  # each contact has two pads
    x, y = pad(name, 1)
    L.track(net, F, [(x, y), (x + 6.0, y)], 0.3)
# USB: both rows of the socket joined at the pads, through U6, then side by side to the module.
n1, p1, n2, p2 = pad("J3", "B7"), pad("J3", "A6"), pad("J3", "A7"), pad("J3", "B6")
u6_n, u6_p, u6_n2, u6_p2 = pad("U6", 1), pad("U6", 3), pad("U6", 6), pad("U6", 4)
L.track("USB_N", F, [n2, (n2[0], 63.9), (n1[0], 63.9), n1], 0.2)
L.track("USB_P", F, [p1, (p1[0], 61.6), (p2[0], 61.6), p2], 0.2)
L.track("USB_N", F, [n1, (n1[0], 61.1), (u6_n[0], 60.9), u6_n], 0.2)
L.track("USB_P", F, [(p2[0], 61.6), (p2[0], 61.1), (u6_p[0], 60.9), u6_p], 0.2)
L.track("USB_N", F, [u6_n, u6_n2], 0.2)  # the two pins of each line are one node inside U6
L.track("USB_P", F, [u6_p, u6_p2], 0.2)
u6_v = pad("U6", 5)
L.track("+3V3", F, [u6_v, (u6_v[0], 58.5)], 0.3)
L.via("+3V3", u6_v[0], 58.5)
u6_g = pad("U6", 2)
L.track("GND", F, [u6_g, (u6_g[0], 60.9)], 0.4)
L.via("GND", u6_g[0], 60.9)
# Left of the four lanes on the bottom layer, so that the pair has ground under it; it crosses them once,
# at a right angle. Further down it passes between the button and the LED's resistor.
x_n, x_p, x_n2, x_p2 = 11.2, 11.65, 13.3, 13.75
m_n, m_p = pad("U3", 26), pad("U3", 27)
L.track("USB_N", F, [u6_n2, (u6_n2[0], 56.5), (x_n2, 56.25), (x_n2, 38.4), (x_n, 38.4 - (x_n2 - x_n)), (x_n, 18.6), (x_n + 0.4, 18.2), (19.9, 18.2), (20.3, 17.8), (20.3, m_n[1] + 0.4), (19.9, m_n[1]), m_n], 0.25)
L.track("USB_P", F, [u6_p2, (u6_p2[0], 57.0), (x_p2, 55.8), (x_p2, 38.2), (x_p, 38.2 - (x_p2 - x_p)), (x_p, 18.8), (x_p + 0.15, 18.65), (20.1, 18.65), (20.75, 18.0), (20.75, m_p[1] + 0.4), (20.35, m_p[1]), m_p], 0.25)
for y in (22.0, 28.0, 31.5):  # ties the ground above and below the pair together
    L.via("GND", 10.5, y)
for y in (21.0, 27.0):
    L.via("GND", 12.35, y)

# --- Ground: the logic side only ----------------------------------------------------------------
GROUND = [(0.5, 5.65), (35.1, 5.65), (35.1, 2.5), (37.1, 0.5), (GAP_L - 0.1, 0.5), (GAP_L - 0.1, 50.4), (46.4, 52.4), (46.4, 54.6), (44.2, 54.6), (44.2, 69.5), (0.5, 69.5)]
for layer in (F, B):
    L.zone("GND", layer, outline=GROUND)

# --- The rest of the logic side: grid router -----------------------------------------------------
Y_VIA = 17.1  # a row of vias below the module's lower pins
PINS = {12: "IO0", 13: "BUS_SENSE", 16: "LED", 18: "RXD", 19: "DIR", 20: "TXD", 21: "RELAY", 22: "IO8", 23: "BOOT"}
for n, net in PINS.items():
    x, y = pad("U3", n)
    L.track(net, F, [(x, y), (x, Y_VIA)], 0.2)
# 3.3 V to the module: under the USB pair, then between the module's pins and its ground pad.
x_33, l_out_x = 18.1, l_out[0]
L.track("+3V3", F, [l_out, (l_out_x, 20.6), (x_33, 20.6 - (l_out_x - x_33)), (x_33, 19.4)], 0.6)
L.via("+3V3", x_33, 19.4, 0.8, 0.4)
L.track("+3V3", B, [(x_33, 19.4), (x_33, 16.8), (16.3, 15.0)], 0.6)
L.via("+3V3", 16.3, 15.0)
vdd, c_mod = pad("U3", 3), pad("C_MOD", 1)
# On the router's 0.1 mm grid up to C_MOD's grid node, and only then to its centre (y 8.625): the router
# counts a track as the net's copper only where it passes grid nodes. When the track ran straight from
# the module's pin to that centre, C_MOD looked unconnected, and the router drew a second 3.3 V track
# from the via at (16.3, 15.0) beside this one.
L.track("+3V3", F, [(16.3, 15.0), (10.4, 15.0), (9.8, 14.4), (9.8, 10.4), (9.8 - (10.4 - vdd[1]), vdd[1]), vdd,
                    (c_mod[0], vdd[1]), c_mod], 0.5)
# The two boot pins and their pull-ups, below the module's last two pins.
boot_r, boot_33, io8_r, io8_33 = pad("R_BOOT", 2), pad("R_BOOT", 1), pad("R_IO8", 2), pad("R_IO8", 1)
L.track("+3V3", F, [io8_33, boot_33, (l_out_x, boot_33[1])], 0.3)
for net, vias in (("BOOT", ((17.0, Y_VIA), (17.0, 19.4), (16.3, 24.0))), ("IO8", ((16.2, Y_VIA), (16.1, 19.3), (19.2, 17.4), (22.0, 17.4)))):
    for x, y in vias:
        L.via(net, x, y)
L.track("BOOT", B, [(17.0, Y_VIA), (17.0, 19.4), (16.3, 20.1), (16.3, 24.0)], 0.2)
L.track("BOOT", F, [(17.0, 19.4), boot_r], 0.2)
L.track("IO8", B, [(16.2, Y_VIA), (16.2, 19.2), (16.1, 19.3)], 0.2)
L.track("IO8", F, [(16.1, 19.3), (io8_r[0], 19.3 + 16.1 - io8_r[0]), io8_r], 0.2)
L.track("IO8", F, [(16.2, Y_VIA), (16.2, 17.4), (16.5, 17.7), (18.9, 17.7), (19.2, 17.4)], 0.2)
L.track("IO8", B, [(19.2, 17.4), (22.0, 17.4)], 0.2)
L.track("IO8", F, [(22.0, 17.4), (22.9, 16.5), pad("TP_IO8", 1)], 0.2)
# Transceiver and relay: four lanes side by side on the bottom layer, down from the module, past the
# converter's output capacitors, then right. The USB pair and the supplies cross them on the top layer.
X_TX, X_DIR, X_RX, X_REL = 33.9, 32.9, 30.1, 31.6
rx1, dir2, dir3, tx4 = (pad("U4", n) for n in (1, 2, 3, 4))
for net, n, y_lane, x_end, y_end in (("RELAY", 21, 33.6, X_REL, 33.6), ("TXD", 20, 34.2, X_TX, 52.0), ("DIR", 19, 34.8, X_DIR, 51.0), ("RXD", 18, 35.4, X_RX, rx1[1])):
    x = pad("U3", n)[0]
    L.via(net, x, Y_VIA)
    path = [(x, Y_VIA), (x, y_lane - 0.5), (x + 0.5, y_lane)]
    path += [(x_end, y_end)] if y_end == y_lane else [(x_end - 0.5, y_lane), (x_end, y_lane + 0.5), (x_end, y_end)]
    if net == "TXD":
        path.append((x_end - 0.6, y_end + 0.6))
    L.track(net, B, path, 0.2)
    L.via(net, *path[-1])
gate_in = pad("R_GATE", 1)
L.track("RELAY", F, [(X_REL, 33.6), (X_REL, gate_in[1] - (gate_in[0] - X_REL)), gate_in], 0.2)
L.track("RXD", F, [(X_RX, rx1[1]), pad("R_RXD", 2), rx1], 0.2)
for y in (dir2[1], dir3[1]):
    L.track("DIR", F, [(X_DIR, 51.0), (X_DIR + abs(y - 51.0), y), (dir2[0], y)], 0.2)
L.track("DIR", F, [(X_DIR, 51.0), (X_DIR - 0.2, pad("R_DIR", 1)[1]), pad("R_DIR", 1)], 0.2)
L.track("TXD", F, [(X_TX - 0.6, 52.6), (X_TX - 0.6 + 52.6 - tx4[1], tx4[1]), tx4], 0.2)
# The two slow inputs, bus voltage and 24 VAC monitor: on the bottom layer down the left side.
L.track("BUS_SENSE", F, [(9.0, Y_VIA), (9.0, 18.3), pad("C_SENSE", 1)], 0.2)
r_sense, ok_mod, ok_opto = pad("R_SENSE_BOT", 1), pad("U3", 6), pad("U5", 4)
L.via("BUS_SENSE", 9.0, Y_VIA)
L.track("BUS_SENSE", B, [(9.0, Y_VIA), (9.0, 52.0), (12.5, 55.5), (30.8, 55.5)], 0.2)
L.via("BUS_SENSE", 30.8, 55.5)
L.track("BUS_SENSE", F, [(30.8, 55.5), (30.8 + r_sense[1] - 55.5, r_sense[1]), r_sense], 0.2)
L.track("AC_OK", F, [ok_mod, (8.5, ok_mod[1])], 0.2)
L.via("AC_OK", 8.5, ok_mod[1])
L.track("AC_OK", B, [(8.5, ok_mod[1]), (9.8, ok_mod[1] + 1.3), (9.8, 41.9), (10.8, 42.9), (29.2, 42.9)], 0.2)
L.via("AC_OK", 29.2, 42.9)
L.track("AC_OK", F, [(29.2, 42.9), (40.0, 42.9), (40.0 + ok_opto[1] - 42.9, ok_opto[1]), ok_opto], 0.2)

R = L.router((0.6, 6.0, 45.9, 69.3), guided=1.5, bottom=1.5)
R.reserve("LED", pad("U3", 16)[0], Y_VIA)
# Ground pads whose way to the bottom zone matters go first, while there is room beside them.
R.stitch("GND", ["U4.5", "J3.A1", "J3.A12", "C_MOD_HF.2", "U3.11", "U3.14", "C_EN.2", "C_VBUS.2", "U5.3", "Q1.2"])
POWER = {  # the long supply tracks go first, while there is room for their width: net -> width, pads
    "+12V": (0.6, None),
    "VSYS": (0.5, ["D7.1", "C_IN.1"]),
    "VBUS": (0.4, None),
}
for net in ("EN", "IO2", "BOOT", "IO0", "+12V", "VBUS", "VSYS", "SS", "CC1", "CC2", "LED",
            "RELAY_G", "BUS_B", "BUS_A", "BUS_SENSE", "LED_PWR", "LED_ST", "LED_REL", "COIL", "LOG_RX", "LOG_TX", "BUS_12V"):
    width, only = POWER.get(net, (0.2, None))
    R.route(net, width=width, only=only)
# 3.3 V to everything but the module, a few pads at a time: each finds the nearest copper of the net.
for pads in (["TP_3V3.1", "C_OUT_2.1"], ["R_EN.1", "R_IO2.1", "C_MOD.1"], ["R_BIAS_A.1", "U4.8"],
             ["R_RXD.1", "U4.8"], ["TP_3V3.1", "U4.8"], ["R_LED_PWR.1", "R_BOOT.1"], ["U6.5", "R_LED_PWR.1"]):
    R.route("+3V3", width=0.3, only=pads)
# Every other ground pad gets its own via: the tracks cut the top zone into islands.
R.stitch("GND", ["C_MOD.2", "C_SS.2", "R_FB_BOT.2", "R_SENSE_BOT.2", "C_SENSE.2", "R_BIAS_B.2", "R_DIR.2", "R_CC1.2", "R_CC2.2", "R_VBUS.2", "R_GATE_PD.2",
                 "D9.1", "D10.1", "TP_GND.1"])
for t in SENSE:
    t.SetNet(L.net("+3V3"))
L.save()
print("layout: %d track segments, %d vias" % (sum(1 for t in L.manual if t.GetClass() != "PCB_VIA"), sum(1 for t in L.manual if t.GetClass() == "PCB_VIA")))
