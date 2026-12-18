"""Arrangement of the controller schematic. Run via `make arrange BOARD=controller`.

Positions only: which pin is on which net is decided in controller.zen.
Each block is drawn relative to its top-left corner, in millimetres on the 1.27 mm grid.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from schlayout import Schematic  # noqa: E402

S = Schematic(os.path.dirname(os.path.abspath(__file__)), "controller", paper="A3")
S.power = {"GND": ("GND", "down"), "+12V": ("VCC", "up"), "+3V3": ("VCC", "up")}
S.title(
    "Controller",
    "A",
    [
        "Feeds the buried cable from 24 VAC, bridges its RS485 bus to Home Assistant",
        "Every part is populated; JLCPCB solders all of them",
        "Part numbers: bill of materials. Reasoning: docs/controller-spec.md",
    ],
)

G = 2.54
RIGHT_OF = (1.9, 1.2)  # value of a small capacitor, below its reference


def supply(x, y):
    S.box(x, y, x + 256.54, y + 66.04, "24 VAC input, rectifier, isolated 12 V")
    a, b, pos, neg = y + 22.86, y + 43.18, y + 22.86, y + 48.26
    # 24 VAC side
    S.place("J1", x + 10.16, a, mirror="y", ref=(-3.8, -5.6), value=(-3.8, 7.4))
    S.place("F1", x + 35.56, a, rot=90)
    S.place("D1", x + 50.8, (a + b) / 2, rot=270)
    S.place("BR1", x + 72.39, (a + b) / 2, ref=(3.5, -6.4), value=(3.5, 6.4))
    S.wire("J1.1", "F1.1")
    S.label((x + 17.78, a), (0, -1), net="AC_IN_A")
    S.wire("F1.2", (x + 72.39, a), "BR1.3")
    S.label((x + 45.72, a), (0, -1), net="AC_F1")
    S.wire("J1.2", (x + 17.78, a + G), (x + 17.78, b), (x + 72.39, b), "BR1.4")
    S.label((x + 25.4, b), (0, -1), net="AC_IN_B")
    S.wire("D1.1", (x + 50.8, a))
    S.wire("D1.2", (x + 50.8, b))
    # Reservoir
    S.wire("BR1.1", (x + 83.82, (a + b) / 2), (x + 83.82, pos))
    S.wire("BR1.2", (x + 62.23, (a + b) / 2), (x + 62.23, neg), (x + 83.82, neg))
    for i in range(4):
        cx = x + 91.44 + i * 17.78
        S.place("C%d" % (i + 1), cx, y + 35.56, value=RIGHT_OF)
        S.wire("C%d.1" % (i + 1), (cx, pos))
        S.wire("C%d.2" % (i + 1), (cx, neg))
    S.place("C_RES", x + 162.56, y + 35.56, value=RIGHT_OF)
    S.wire("C_RES.1", (x + 162.56, pos))
    S.wire("C_RES.2", (x + 162.56, neg))
    S.place("TP_RES_P", x + 153.67, pos - G, ref=(1.5, -1.0), value=False)
    S.wire("TP_RES_P.1", (x + 153.67, pos))
    S.place("TP_RES_N", x + 153.67, neg + G, ref=(1.5, 1.2), value=False)
    S.wire("TP_RES_N.1", (x + 153.67, neg))
    # Isolated converter: the barrier runs through U1 and the two capacitors
    S.place("U1", x + 195.58, pos + G, ref=(-7.6, -7.4), value=(-7.6, 11.5))
    S.wire((x + 83.82, pos), "U1.2")
    S.label((x + 87.63, pos), (0, -1), net="RES_P")
    S.wire("U1.1", (x + 180.34, pos + 2 * G), (x + 180.34, neg))
    S.place("C_Y1", x + 195.58, y + 12.7, rot=90, ref=(-6.2, -2.6), value=(2.4, -2.6))
    S.wire("C_Y1.1", (x + 177.8, y + 12.7), (x + 177.8, pos))
    S.wire("C_Y1.2", (x + 210.82, y + 12.7), (x + 210.82, pos))
    S.place("C_Y2", x + 195.58, neg, rot=90, ref=(-6.2, -2.6), value=(2.4, -2.6))
    S.wire((x + 83.82, neg), "C_Y2.1")
    S.label((x + 87.63, neg), (0, -1), net="RES_N")
    # 12 V
    S.wire("U1.6", (x + 250.19, pos), (x + 250.19, pos - G))
    S.power_symbol((x + 250.19, pos - G), net="+12V")
    S.wire("C_Y2.2", (x + 250.19, neg), (x + 250.19, neg + G))
    S.power_symbol((x + 250.19, neg + G), net="GND")
    S.wire("U1.7", (x + 208.28, pos + 2 * G), (x + 208.28, neg))
    for i, cx in ((1, x + 214.63), (2, x + 233.68)):
        S.place("C_12V_%d" % i, cx, y + 35.56, value=RIGHT_OF)
        S.wire("C_12V_%d.1" % i, (cx, pos))
        S.wire("C_12V_%d.2" % i, (cx, neg))
    S.place("TP_12V", x + 224.79, pos - G, ref=(1.5, -1.0), value=False)
    S.wire("TP_12V.1", (x + 224.79, pos))
    S.place("TP_GND", x + 224.79, neg + G, ref=(1.5, 1.2), value=False)
    S.wire("TP_GND.1", (x + 224.79, neg))
    S.text(x + 17.78, y + 58.0, "24 VAC side: 18 to 47 V on the reservoir, never joined with GND", size=1.27)
    S.text(x + 180.0, y + 54.5, "isolation barrier", size=1.27, bold=True)
    S.text(x + 180.0, y + 57.3, "U1: 1600 V DC for 1 min", size=1.27)
    S.text(x + 217.17, y + 58.0, "logic side", size=1.27)


def logic_supply(x, y):
    S.box(x, y, x + 134.62, y + 66.04, "3.3 V converter", "From 12 V, or from USB on the desk (then without bus and relay).")
    rail, out = y + 20.32, y + 27.94
    S.place("D4", x + 10.16, rail, mirror="y", ref=(-1.5, 3.2), value=(-1.5, 5.0))
    S.power_symbol("D4.2", rot=0, stub=G)
    S.place("D7", x + 10.16, rail + 5 * G, mirror="y", ref=(-1.5, 3.2), value=(-1.5, 5.0))
    S.wire("D7.2", (x + 5.08, rail + 5 * G))
    S.label((x + 5.08, rail + 5 * G), (0, -1), net="VBUS")
    S.wire("D7.1", (x + 15.24, rail + 5 * G), (x + 15.24, rail))
    S.place("C_IN", x + 17.78, y + 30.48, value=RIGHT_OF)
    S.wire("C_IN.1", (x + 17.78, rail))
    S.place("C_IN_HF", x + 35.56, y + 30.48, value=RIGHT_OF)
    S.wire("C_IN_HF.1", (x + 35.56, rail))
    S.place("U2", x + 64.77, rail + 3 * G, ref=(-5.1, -13.4), value=(-5.1, -11.5))
    S.wire("D4.1", "U2.3")
    S.label((x + 46.99, rail), (0, -1), net="VSYS")
    S.place("C_SS", x + 52.07, y + 41.91, ref=(-1.9, -1.1, "right"), value=(-1.9, 1.2, "right"))
    S.wire("U2.7", (x + 52.07, rail + 4 * G), "C_SS.1")
    S.place("C_BST", x + 77.47, y + 24.13, ref=(1.9, -1.1), value=RIGHT_OF)
    S.wire("U2.6", (x + 77.47, rail), "C_BST.1")
    S.wire("U2.5", (x + 77.47, out), "C_BST.2")
    S.place("L1", x + 86.36, out, rot=90, ref=(-3.0, 2.6), value=(-5.0, 4.6))
    S.wire((x + 77.47, out), "L1.1")
    fx = x + 95.25
    S.place("R_FB_TOP", fx, y + 31.75, ref=(1.4, -1.1), value=(1.4, 1.1))
    S.place("R_FB_BOT", fx, y + 39.37, ref=(1.4, -1.1), value=(1.4, 1.1))
    S.wire("R_FB_TOP.1", (fx, out))
    S.wire("R_FB_TOP.2", (fx, y + 35.56), "R_FB_BOT.1")
    S.wire("U2.8", (fx, y + 35.56))
    for i, cx in ((1, x + 101.6), (2, x + 118.11)):
        S.place("C_OUT_%d" % i, cx, y + 34.29, value=RIGHT_OF)
        S.wire("C_OUT_%d.1" % i, (cx, out))
    S.place("TP_3V3", x + 110.49, out - G, ref=(1.5, -1.0), value=False)
    S.wire("TP_3V3.1", (x + 110.49, out))
    S.wire("L1.2", (x + 125.73, out), (x + 125.73, out - G))
    S.power_symbol((x + 125.73, out - G), net="+3V3")
    S.text(x + 80.01, y + 54.0, "0.8 V x (1 + 47k / 15k) = 3.31 V", size=1.27)
    S.text(x + 80.01, y + 57.0, "RT open: 500 kHz. EN open: always on.", size=1.27)


def ac_output(x, y):
    S.box(x, y, x + 165.1, y + 76.2, "24 VAC to the cable: fuse, relay, clamp, monitor")
    ka, kb = y + 35.56, y + 45.72  # the relay's two common contacts
    a, b = ka + G, kb + G  # wires a and b behind the relay
    S.place("F2", x + 33.02, ka, rot=90)
    S.place("K1", x + 63.5, ka, rot=270, ref=(-5.0, -19.6), value=(-5.0, -17.7))
    S.wire("F2.1", (x + 22.86, ka))
    S.label((x + 22.86, ka), (-1, 0), net="AC_IN_A")
    S.wire("F2.2", "K1.11")
    S.label((x + 44.45, ka), (0, -1), net="AC_F2")
    S.wire("K1.21", (x + 22.86, kb))
    S.label((x + 22.86, kb), (-1, 0), net="AC_IN_B")
    S.label("K1.A2")
    S.power_symbol("K1.A1", rot=0)
    # Behind the relay
    S.wire("K1.14", (x + 154.94, a))
    S.wire("K1.24", (x + 154.94, b))
    S.label((x + 154.94, a), (1, 0), net="AC_A")
    S.label((x + 154.94, b), (1, 0), net="AC_B")
    S.place("D2", x + 83.82, (a + b) / 2, rot=270)
    S.wire("D2.1", (x + 83.82, a))
    S.wire("D2.2", (x + 83.82, b))
    S.place("R_MON", x + 106.68, y + 22.86, rot=90)
    S.place("U5", x + 127.0, y + 25.4, ref=(-5.0, -6.9), value=(-5.0, -5.1))
    S.wire("R_MON.1", (x + 99.06, y + 22.86), (x + 99.06, a))
    S.wire("R_MON.2", "U5.1")
    S.wire("U5.2", (x + 115.57, y + 27.94), (x + 115.57, b))
    # Drain resistors, one chain on each side of the relay
    for n, px, line in ((1, x + 38.1, kb), (3, x + 106.68, b)):
        S.place("R_DRAIN_%d" % n, px, y + 54.61)
        S.place("R_DRAIN_%d" % (n + 1), px, y + 62.23)
        S.wire("R_DRAIN_%d.1" % n, (px, line))
        S.wire("R_DRAIN_%d.2" % n, "R_DRAIN_%d.1" % (n + 1))
    S.text(x + 48.0, y + 60.5, "2 M on each side of the relay drain static charge\nfrom the 24 VAC side into GND", size=1.27)
    S.text(x + 121.0, y + 33.5, "AC_OK: low in pulses, 100 per\nsecond, while 24 VAC is present", size=1.27)
    S.text(x + G, y + 12.7, "Coil: logic side. Contacts: 24 VAC side.\nOnly the normally open contacts are used.", size=1.27)


def relay_driver(x, y):
    S.box(x, y, x + 88.9, y + 76.2, "Relay driver", "Off during reset, programming and boot.")
    top, coil, gate = y + 21.59, y + 35.56, y + 48.26
    S.place("Q1", x + 43.18, gate, ref=(4.5, -1.0), value=(4.5, 0.9))
    S.place("R_GATE", x + 20.32, gate, rot=90)
    S.wire("R_GATE.2", "Q1.1")
    S.place("R_GATE_PD", x + 30.48, gate + 2 * G)
    S.wire("R_GATE_PD.1", (x + 30.48, gate))
    qx = S.at("Q1.3")[0]
    S.wire("Q1.3", (qx, coil))
    S.place("D8", qx, (top + coil) / 2 - 0.635, rot=270)
    S.wire("D8.1", (qx, top))
    S.wire("D8.2", (qx, coil))
    lx = x + 63.5
    S.place("R_LED_REL", lx, top + G)
    S.place("D11", lx, coil - G, rot=90, value=False)
    S.wire("R_LED_REL.1", (lx, top))
    S.wire("R_LED_REL.2", "D11.2")
    S.wire((x + 30.48, coil), (lx, coil), "D11.1")
    S.label((x + 30.48, coil), (-1, 0), net="COIL")
    S.wire((qx, top), (lx, top))
    S.wire((x + 54.61, top), (x + 54.61, top - G))
    S.power_symbol((x + 54.61, top - G), net="+12V")
    S.text(lx + 3.0, y + 37.5, "relay on", size=1.27)


def bus_jack(x, y):
    S.box(x, y, x + 134.62, y + 76.2, "Bus jack: 12 V supply, all eight wires")
    top = y + 17.78
    S.place("D3", x + 17.78, top, mirror="y")
    S.power_symbol("D3.2", rot=0)
    S.place("F3", x + 33.02, top, rot=90)
    S.wire("D3.1", "F3.1")
    S.wire("F3.2", (x + 88.9, top))
    S.label((x + 88.9, top), (1, 0), net="BUS_12V")
    S.place("D5", x + 44.45, top + 3 * G, rot=270)
    S.wire("D5.1", (x + 44.45, top))
    sx = x + 63.5
    S.place("R_SENSE_TOP", sx, top + 2 * G)
    S.place("R_SENSE_BOT", sx, top + 5 * G)
    S.wire("R_SENSE_TOP.1", (sx, top))
    S.wire("R_SENSE_TOP.2", (sx, top + 3.5 * G), "R_SENSE_BOT.1")
    S.place("C_SENSE", x + 76.2, top + 5 * G, value=RIGHT_OF)
    S.wire((sx, top + 3.5 * G), (x + 76.2, top + 3.5 * G), "C_SENSE.1")
    S.wire((x + 76.2, top + 3.5 * G), (x + 80.01, top + 3.5 * G))
    S.label((x + 80.01, top + 3.5 * G), (1, 0), net="BUS_SENSE")
    S.place("J2", x + 121.92, y + 50.8, mirror="y", ref=(-5.0, -16.6), value=(-5.0, -14.7))
    colours = ["orange/white", "orange", "green/white", "blue", "blue/white", "green", "brown/white", "brown"]
    for pin in range(1, 9):
        p = S.at("J2.%d" % pin)
        S.text(p[0] - 17.0, p[1] - 2.0, "%d %s" % (pin, colours[pin - 1]), size=1.1)
        if pin == 6:
            S.wire("J2.6", (p[0] - 30.48, p[1]), (p[0] - 30.48, p[1] + G))
            S.power_symbol((p[0] - 30.48, p[1] + G), net="GND")
        else:
            S.wire("J2.%d" % pin, (p[0] - 19.05, p[1]))
            S.label((p[0] - 19.05, p[1]), (-1, 0), net=S.net_of[("J2", str(pin))])
    S.place("JP1", x + 30.48, y + 53.34, value=False)
    S.place("JP2", x + 30.48, y + 62.23, value=False)
    S.text(x + G, y + 68.0, "Spare pair doubles the 24 VAC pair when both jumpers\nare closed (default: open)", size=1.27)
    S.text(x + 66.0, y + 68.0, "Never plug network equipment into this jack", size=1.27)


def rs485(x, y):
    S.box(x, y, x + 124.46, y + 83.82, "RS485", "Bias of the whole bus, no terminator.")
    ux, uy = x + 45.72, y + 40.64
    S.place("U4", ux, uy, ref=(2.5, -17.2), value=(2.5, -15.4))
    lx, rx = ux - 10.16, ux + 10.16
    a, b = uy - 3 * G, uy - G
    S.wire("U4.1", (x + 15.24, uy - 2 * G))
    S.label((x + 15.24, uy - 2 * G), (-1, 0), net="RXD")
    S.place("R_RXD", x + 25.4, uy - 4 * G)
    S.wire("R_RXD.2", (x + 25.4, uy - 2 * G))
    S.wire("U4.2", (x + 15.24, uy - G))
    S.wire("U4.3", (lx - G, uy), (lx - G, uy - G))
    S.label((x + 15.24, uy - G), (-1, 0), net="DIR")
    S.place("R_DIR", x + 25.4, uy + 4 * G)
    S.wire("R_DIR.1", (x + 25.4, uy - G))
    S.place("C_RS485", x + 10.16, y + 71.12, value=RIGHT_OF)
    S.wire("U4.6", (x + 109.22, a))
    S.wire("U4.7", (x + 109.22, b))
    S.label((x + 109.22, a), (1, 0), net="BUS_A")
    S.label((x + 109.22, b), (1, 0), net="BUS_B")
    S.place("R_BIAS_A", x + 69.85, a - 2 * G)
    S.wire("R_BIAS_A.2", (x + 69.85, a))
    S.place("R_BIAS_B", x + 69.85, b + 2 * G)
    S.wire("R_BIAS_B.1", (x + 69.85, b))
    S.place("D6", x + 90.17, y + 53.34, ref=(-3.0, -4.6), value=(-3.0, -2.8))
    S.wire("D6.1", (S.at("D6.1")[0], a))
    S.wire("D6.2", (S.at("D6.2")[0], b))
    S.place("TP_A", x + 90.17, a - G, ref=(1.5, -1.0), value=False)
    S.wire("TP_A.1", (x + 90.17, a))
    S.place("TP_B", x + 90.17, b + G, ref=(1.5, 0.6), value=False)
    S.wire("TP_B.1", (x + 90.17, b))
    S.text(x + 62.23, y + 68.58, "D6 sits at the jack, before\nanything else on the pair", size=1.27)


def module(x, y):
    S.box(x, y, x + 129.54, y + 83.82, "Wi-Fi module")
    mx, my = x + 64.77, y + 36.83
    S.place("U3", mx, my, ref=(3.0, -20.6), value=(8.0, -20.6))
    S.place("C_MOD", x + 7.62, y + 20.32, value=RIGHT_OF)
    S.place("C_MOD_HF", x + 25.4, y + 20.32, value=RIGHT_OF)
    S.power_symbol("U3.3", rot=0)
    for n, name, py in ((1, "SW1", y + 60.96), (2, "SW2", y + 74.93)):
        S.place(name, x + 24.13, py)
        S.wire(name + ".1", (x + 12.7, py))
        S.label((x + 12.7, py), (0, -1), net="EN" if n == 1 else "BOOT")
        S.wire(name + ".2", (x + 33.02, py), (x + 33.02, py + G))
        S.power_symbol((x + 33.02, py + G), net="GND")
    S.place("C_EN", x + 43.18, y + 66.04, value=RIGHT_OF)
    for i, name in enumerate(("R_EN", "R_BOOT", "R_IO2", "R_IO8")):
        S.place(name, x + 86.36 + i * 11.43, y + 66.04)
    S.text(mx - 17.0, y + 78.5, "Crosses at the bottom edge: the module's 14 unconnected pins", size=1.27)


def usb(x, y):
    S.box(x, y, x + 135.89, y + 83.82, "USB: programming and log")
    S.place("J3", x + 22.86, y + 38.1, ref=(-10.0, -21.0), value=(-5.0, -21.0))
    jx = S.at("J3.A4")[0]
    S.wire("J3.A4", (x + 81.28, y + 22.86))
    S.label((jx + G, y + 22.86), (1, 0), net="VBUS")
    S.wire("J3.B7", (jx + G, y + 38.1), (jx + G, y + 35.56), "J3.A7")
    S.wire("J3.A6", (jx + G, y + 40.64), (jx + G, y + 43.18), "J3.B6")
    S.place("U6", x + 81.28, y + 38.1, ref=(4.0, -3.6), value=(4.0, 6.2))
    S.wire((jx + G, y + 38.1), "U6.1")
    S.wire((jx + G, y + 40.64), "U6.3")
    S.label((jx + 5 * G, y + 38.1), (0, -1), net="USB_N")
    S.label((jx + 5 * G, y + 40.64), (0, 1), net="USB_P")
    S.place("C_VBUS", x + 96.52, y + 22.86, value=RIGHT_OF)
    S.wire((x + 81.28, y + 22.86), (x + 81.28, y + 16.51), (x + 96.52, y + 16.51), "C_VBUS.1")
    S.place("R_VBUS", x + 119.38, y + 22.86)
    S.wire((x + 96.52, y + 16.51), (x + 119.38, y + 16.51), "R_VBUS.1")
    S.power_symbol("U6.5", rot=0)
    S.text(x + 88.9, y + 49.0, "U6 clamps into 3.3 V, R25 drains VBUS:\nVBUS stays near 0 V on 24 VAC", size=1.27)
    S.place("R_CC1", x + 63.5, y + 60.96)
    S.place("R_CC2", x + 76.2, y + 60.96)


def leds(x, y):
    S.box(x, y, x + 78.74, y + 35.56, "LEDs")
    for name, led, net, py, what in (
        ("R_LED_PWR", "D9", "+3V3", y + 15.24, "3.3 V present"),
        ("R_LED_ST", "D10", "LED", y + 26.67, "status, from the module"),
    ):
        S.place(name, x + 20.32, py, rot=90)
        S.place(led, x + 33.02, py, mirror="y", value=False)
        S.wire(name + ".2", led + ".2")
        S.wire(led + ".1", (x + 40.64, py), (x + 40.64, py + G))
        S.power_symbol((x + 40.64, py + G), net="GND")
        S.text(x + 45.72, py - 1.0, what, size=1.27)
    S.power_symbol("R_LED_PWR.1", rot=0)


def test_pads(x, y):
    S.box(x, y, x + 78.74, y + 35.56, "Test pads: free pins, second serial port")
    for i, name in enumerate(("TP_IO0", "TP_IO2", "TP_IO8")):
        S.place(name, x + 22.86, y + 13.97 + i * 3 * G, rot=270, ref=(1.6, -0.6), value=False)
    for i, name in enumerate(("TP_LOG_RX", "TP_LOG_TX")):
        S.place(name, x + 60.96, y + 13.97 + i * 3 * G, rot=270, ref=(1.6, -0.6), value=False)


def notes(x, y):
    S.box(x, y, x + 121.92, y + 35.56, "Mounting and notes")
    for i in range(4):
        S.place("H%d" % (i + 1), x + 10.16 + i * 12.7, y + 15.24, ref=(-1.4, 4.2), value=False)
    S.text(x + 60.0, y + 13.5, "4 x M3", size=1.27)
    S.text(x + G, y + 22.0, "Every part is populated. Option: spare pair jumpers (open by default).", size=1.27)


R1, R2, R3, R4 = 12.7, 80.01, 157.48, 242.57
supply(12.7, R1)
logic_supply(270.51, R1)
ac_output(12.7, R2)
relay_driver(179.07, R2)
bus_jack(270.51, R2)
rs485(12.7, R3)
module(138.43, R3)
usb(269.24, R3)
leds(12.7, R4)
test_pads(92.71, R4)
notes(172.72, R4)
S.finish()
