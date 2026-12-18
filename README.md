<h1 align="center">Irrigation controller</h1>

<p align="center">
  <b>Open hardware for a garden irrigation system run from Home Assistant:</b><br>
  sealed valve nodes in the ground, one buried cable, a controller in the shed.
</p>

<p align="center">
  <img src="docs/images/valve-node-enclosure-open.png" width="760"
       alt="The valve node in its printed enclosure, lid off: the board with two network-style bus jacks and a terminal block, two bus cables and the valve wires entering through sealed cable entries">
</p>
<p align="center"><sub>The valve node, lid off. A render of the design files.</sub></p>

## What it is

Sprinkler valves sit in plastic boxes in the ground. A buried network cable (CAT-6) runs from the
shed through every box, one after the other. This project replaces the electronics on both ends of
that cable:

- **Valve node**, one per box: a small board in a sealed, 3D-printed enclosure that switches the
  24 V AC solenoid valves.
- **Controller**, in the shed: powers the cable and connects it to Home Assistant through ESPHome.

```mermaid
flowchart LR
    HA["Home Assistant"] -- Wi-Fi --- C["Controller<br/><i>in the shed</i>"]
    C -- "buried CAT-6<br/>RS485 · 12 V DC · 24 V AC" --- B1
    B1 --- B2 --- B3["…<br/><i>up to six boxes</i>"]
    subgraph B1 ["valve box"]
        direction TB
        N1["Valve node"] --- V1(("valve")) & V2(("valve"))
    end
    subgraph B2 ["valve box"]
        direction TB
        N2["Valve node"] --- V3(("valve"))
    end
```

The four pairs of the cable carry the data bus (RS485, Modbus RTU), 12 V DC for the logic,
24 V AC for the valves and one spare pair. Up to six boxes share less than 100 m of cable.

**Why new hardware.** The old nodes were mostly hobby modules on perfboard. Such a node kept
a valve open for as long as it had power, even when the controller was gone. It could not tell whether
a valve opened, and its address was compiled into its firmware. The new node fixes each of these and
is built to survive surges on the buried cable and damp in the valve box.

## The valve node

<p align="center">
  <img src="docs/images/valve-node-layout-angle.png" width="49%" alt="3D render of the valve node board at an angle">
  <img src="docs/images/valve-node-layout-top.png" width="49%" alt="3D render of the valve node board from above">
</p>

A two-layer board of 96 × 44 mm. The bus enters on one jack and leaves on the other; the valve
wires go into the spring terminal block on the right.

- **Switches the valves with triacs.** Two outputs are populated, there is room for four. One
  valve runs at a time, because the transformer and the cable are sized for one.
- **Keeps 24 V AC away from the logic.** Optocouplers are the only parts that cross from one side
  to the other. 24 V AC copper keeps at least 3 mm from everything else, and the design rule check
  enforces it on every build.
- **Knows whether a valve works.** Each output has a monitor that sees a broken valve wire before
  the valve is opened, and sees whether the output really conducts once it is.
- **Closes on its own.** All valves close after 60 seconds without a request from the controller, and
  any valve after two hours open. A watchdog resets a hung microcontroller, and a reset closes the
  valves.
- **Survives the cable.** TVS diodes clamp surges on each pair where it enters the board and do
  not wear out with each surge. A short in one node's supply or valve wiring blows a fuse in that
  node instead of taking down the others.
- **One firmware for all nodes.** The address is set with a DIP switch on the board.
- **Nothing to solder.** JLCPCB assembles every part, including the connectors. About $22 per board
  in a batch of five, before shipping and import tax.

<p align="center">
  <img src="docs/images/valve-node-layout-classes.png" width="620"
       alt="Copper of both board layers coloured by net class: 24 V AC in orange on the right, logic in blue and green on the left, a hatched strip without copper between them">
</p>
<p align="center"><sub>Copper by net class. Orange carries 24 V AC, blue and green are logic; the hatched strip in between holds no copper on either layer.</sub></p>

## The valve node's enclosure

<p align="center">
  <img src="docs/images/valve-node-enclosure-closed.png" width="49%" alt="The closed enclosure with three cable entries on one wall">
  <img src="docs/images/valve-node-enclosure-entry-parts.png" width="49%" alt="One cable entry taken apart: threaded boss, soft insert, cone plate and nut">
</p>

Everything mechanical is printed: base, lid, nuts and cone plates in PETG, gasket and cable seals in TPU. Only
the screws and the brass inserts they go into are bought.

- **All three cables enter through one wall,** which keeps the box at 114 × 94 × 34 mm.
- **A crimped network plug fits through the entry.** The soft seal of a bus entry is slit, so it
  goes onto the cable after the plug has passed. Pushed into a shallow taper like a cork,
  the seal closes all round at the inner end, its slit too. Tightening the nut squeezes a
  thin-walled nose of the seal around each cable inside a close sleeve, so it can only give way
  onto the cable. Taper and noses sit in series, so both get the nut's full force.
- **The lid stops on the rim.** A ridge under the lid presses into a printed gasket by a set
  amount, however hard the screws are turned.
- **Every plug can be pulled with the board installed.** An automated collision check proves that
  board, plugs and enclosure do not overlap.

<p align="center">
  <img src="docs/images/valve-node-enclosure-section.png" width="760"
       alt="Section through the enclosure: the bus cable runs straight through the sealed entry into its jack on the board">
</p>
<p align="center"><sub>Section through a bus entry: the stiff cable runs in a straight line through the seal into its jack.</sub></p>

## The controller

<p align="center">
  <img src="docs/images/controller-layout-angle.png" width="49%" alt="3D render of the controller board at an angle">
  <img src="docs/images/controller-layout-top.png" width="49%" alt="3D render of the controller board from above">
</p>

A two-layer board of 100 × 70 mm, every part on the top side. Logic and the Wi-Fi module on the
left, 24 V AC on the right; the USB-C socket, the bus jack and the terminal block for the
transformer sit on the lower edge, so all cables leave downwards.

- **Runs on the valve transformer alone.** The old controller needed a USB supply and a step-up
  converter. The new one rectifies the 24 V AC and feeds the 12 V pair of the cable and its own
  logic through an isolated converter module. A 24 V AC wire that touches a bus wire in the cable
  therefore harms nothing.
- **Takes 24 V AC off the cable outside watering.** A relay switches both wires to the valves and
  closes only for watering. A valve whose triac has failed short then closes too, and the buried
  cable carries no 24 V AC at night or in winter.
- **Checks every valve before it opens one.** Before the relay closes, every node has to answer and
  report its outputs off; once it is closed, every valve's monitor has to read right. While a valve
  is open, the monitors are read about once a second. Anything wrong opens the relay within about
  3 s and reports the fault and the valve's name to Home Assistant.
- **One valve at a time, enforced in the controller.** Opening a valve closes the open one,
  whoever asked, and the run-time limit lives in the controller, not in Home Assistant.
- **Survives the cable, like the node.** TVS diodes clamp every pair at the jack. A fuse on each
  supply that leaves the board trips on a short close by, and a one-time fuse takes the
  electronics off the transformer if a part on the board fails short.
- **ESP32-C3 module, programmed over USB-C.** No adapter is needed. The antenna stands over a notch
  in the board's corner, away from relay, converter and cables.
- **Nothing to solder.** JLCPCB assembles every part. Five boards, two of them assembled, came to
  €140 before shipping and import tax.

<p align="center">
  <img src="docs/images/controller-layout-classes.png" width="520"
       alt="Copper of both board layers coloured by net class: logic in blue and green on the left, 24 V AC in orange on the right, a hatched strip without copper between them">
</p>
<p align="center"><sub>Copper by net class, top layer above, bottom layer below. Orange carries 24 V AC, blue and green are logic; at least 3 mm of bare board separate them, and only the converter module, the relay, an optocoupler and a few resistors and small capacitors cross the gap.</sub></p>

## The controller's box

<p align="center">
  <img src="docs/images/controller-enclosure-closed.png" width="49%" alt="The closed controller box with the labels POWER, STATUS, VALVES, USB, BUS and 24 V on its lid, the bus cable and two 24 V AC wires leaving downwards">
  <img src="docs/images/controller-enclosure-open.png" width="49%" alt="The controller box with the lid off: the board on the back wall, the bus cable and the 24 V AC wires held by printed clamp bars in the lower wall">
</p>

The controller hangs on the shed wall in a printed box of 110 × 110 × 31 mm: base, lid and two
clamp bars in PETG. The shed is dry, so the box has no seals.

- **Cables are laid in, not threaded.** Each opening in the lower wall is a slot open towards the
  lid, so the bus cable goes in with its plug already crimped on. A tongue on the lid closes the
  slot down to the cable.
- **Clamps take the pull of the hanging cables,** not the jack's latch or the terminal's springs.
- **The LEDs shine through the lid.** Each one lights a spot where the light-coloured lid is only
  0.4 mm thick.
- **Every plug can be pulled with the board installed.** With the lid off, a USB-C plug fits into
  its socket and the bus plug comes 12 mm out of its jack. The same collision check as for the
  valve node proves that plugs, cables, board and box do not overlap.

<p align="center">
  <img src="docs/images/controller-enclosure-service.png" width="760"
       alt="The lower part of the opened box: a USB-C plug in its socket, the bus plug pulled out of its jack, the 24 V AC wires in their clamp">
</p>
<p align="center"><sub>Lid off for service: a USB-C plug in its socket, the bus plug pulled out of its jack.</sub></p>

## Everything is source text

No one draws this design in KiCad or a CAD program. Each board is a set of text files, and one
command turns them into everything a manufacturer needs:

| Step | Tool | Source |
|---|---|---|
| Schematic | [Zener](https://github.com/diodeinc/pcb), generated into KiCad 10 | `boards/<board>/<board>.zen` |
| Placement and routing | Python against KiCad's `pcbnew`, with a small grid router | `boards/<board>/layout.py` |
| Checks | KiCad's electrical and design rule checks, with the board's own rules | generated |
| Fabrication data | Gerbers, bill of materials and placement file for JLCPCB, board STEP | generated |
| Enclosure | [build123d](https://github.com/gumyr/build123d) | `boards/<board>/enclosure.py` |
| Fit | Collision check of the populated board against every enclosure part | generated |

Board and enclosure share one file of outline, mounting holes and connector positions
(`mech.json`), so they cannot drift apart. `make selftest` breaks the design on purpose (a lid
pushed into a jack, a ground track next to 24 V AC copper) and expects the checks to fail, so a
clean report means something. An AI coding agent does the design work in these files. The owner
reviews each board at three hold points (specification, schematic, layout and enclosure) and
places every order.

## Status

- **Valve node:** specification, schematic, layout and fabrication data are signed off, and JLCPCB
  made the first five boards. The firmware is written and tested. Since 2026-12-05 the first node
  is installed and switches its valve from Home Assistant; it is the only node on the cable. The
  old nodes are disconnected, the other new ones not built yet. Still open: a test of the
  watchdog reset, and a test print of the reworked cable seals.
- **Controller:** specification signed off ([`docs/controller-spec.md`](docs/controller-spec.md)),
  schematic and bill of materials too ([`docs/controller-schematic.md`](docs/controller-schematic.md)).
  Layout and fabrication data signed off ([`docs/controller-layout.md`](docs/controller-layout.md)):
  two assembled boards ordered from JLCPCB on 2026-12-18. The printed box
  ([`docs/controller-enclosure.md`](docs/controller-enclosure.md)) is not printed yet. The ESPHome
  configuration that keeps at most one valve open is written and tested against simulated nodes
  ([`docs/controller-firmware.md`](docs/controller-firmware.md)); it has not run on a chip yet. Until
  the new controller runs, the new nodes run behind the existing controller.

## Quick start

Requires macOS on Apple Silicon, KiCad 10 in `/Applications`, [`uv`](https://docs.astral.sh/uv/) and `make`.

```bash
make setup                  # pinned tools into .tools/, nothing installed system-wide
make all                    # throwaway board: schematic -> checks -> layout -> fabrication data -> enclosure -> collision check
make all BOARD=valve-node   # the same for the valve node, about two minutes
make all BOARD=controller   # the same for the controller
make help                   # one command per output
```

Outputs land in `build/<board>/`. The generated KiCad project in `boards/<board>/eda/` opens in
KiCad 10 without any of the tools above.

## Documentation

| Question | Page |
|---|---|
| How does the chain work, what does each command produce, where is it weak? | [`docs/toolchain.md`](docs/toolchain.md) |
| What runs on the cable: wiring, addresses, registers, timing? | [`docs/bus-protocol.md`](docs/bus-protocol.md) |
| What is installed today, and what is wrong with it? | [`docs/existing-system.md`](docs/existing-system.md) |
| What does the valve node have to do, and why these parts? | [`docs/valve-node-spec.md`](docs/valve-node-spec.md) |
| What did the schematic add, and what was checked? | [`docs/valve-node-schematic.md`](docs/valve-node-schematic.md) |
| How does the enclosure seal, and how is it printed? | [`docs/valve-node-enclosure.md`](docs/valve-node-enclosure.md) |
| Where do the parts sit, how is 24 V AC kept from the logic, what does an order cost? | [`docs/valve-node-layout.md`](docs/valve-node-layout.md) |
| What does the valve node do on the bus, and how is its firmware built and tested? | [`docs/valve-node-firmware.md`](docs/valve-node-firmware.md) |
| How does the controller keep one valve open at a time, and how is its ESPHome configuration built and tried? | [`docs/controller-firmware.md`](docs/controller-firmware.md) |
| What does the controller have to do, how is it powered and protected, which transformer does it need? | [`docs/controller-spec.md`](docs/controller-spec.md) |
| What does the controller's schematic add, and what was checked? | [`docs/controller-schematic.md`](docs/controller-schematic.md) |
| What does the controller's box look like, how do cables and lid go in? | [`docs/controller-enclosure.md`](docs/controller-enclosure.md) |
| Where do the controller's parts sit, what does an order cost? | [`docs/controller-layout.md`](docs/controller-layout.md) |
| How do I add a part and map it to a JLCPCB part number? | [`lib/README.md`](lib/README.md) |
| Which license covers what? | [`docs/license.md`](docs/license.md) |
| Rules and conventions for agents and contributors | [`CLAUDE.md`](CLAUDE.md) |

## License

Hardware: [CERN-OHL-P-2.0](LICENSES/CERN-OHL-P-2.0.txt). Software: [MIT](LICENSES/MIT.txt).
Documentation: [CC-BY-4.0](LICENSES/CC-BY-4.0.txt). Footprints and 3D models fetched from EasyEDA/LCSC
(`lib/lcsc/` and their copies in `boards/*/eda/`) are not covered by these licenses. Details and
exceptions in [`docs/license.md`](docs/license.md).
