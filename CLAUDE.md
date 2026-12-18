# CLAUDE.md

Guidance for Claude Code (and any other agent or contributor) working in this repository.

## Project overview

Garden irrigation hardware: two custom boards and their 3D-printed enclosures.

- **Valve node:** sits in a valve box in the ground, switches 24 VAC solenoid valves, talks
  Modbus RTU over RS485 on a buried cable.
- **Controller:** sits in a dry shed, powers the bus, bridges it to Home Assistant via ESPHome.

The valve node's firmware (ATtiny1616, C++ on avr-libc without a framework) is in
`firmware/valve-node/`.

Boards are written as code (Zener), generated into KiCad 10 files, placed and routed by script, and
fabricated and assembled by JLCPCB. Enclosures are modelled in build123d. An agent does all of it
in files; the owner reviews each board at three hold points (specification, schematic, layout and
enclosure) and places every order himself.

**Status:** toolchain proven on a throwaway board. The valve node has a signed-off specification
([`docs/valve-node-spec.md`](docs/valve-node-spec.md)), a signed-off schematic with bill of
materials ([`docs/valve-node-schematic.md`](docs/valve-node-schematic.md)), an enclosure model
([`docs/valve-node-enclosure.md`](docs/valve-node-enclosure.md)) and a layout with fabrication
data ([`docs/valve-node-layout.md`](docs/valve-node-layout.md)). The owner signed off layout and
fabrication data, the third hold point, on 2026-11-15. The same day the owner moved termination
and bias of the bus to the controller, dropped the A/B swap jumpers and had the UPDI header
populated, so that nothing on the node is soldered by hand. That changed schematic and layout;
the owner signed both off again on 2026-11-16. The owner made a first test print of the enclosure on 2026-11-16; supports under the
board and two changes for printing followed from it. The same day a check before the order
(stock, a Codex review) replaced the status LED, the address switch and the valve fuse by
equivalents and fixed the placement file ([`docs/valve-node-layout.md`](docs/valve-node-layout.md),
"Check before the order"). The owner did the test fit with a paper print of the board the same
day: it fits. The owner ordered five assembled boards from JLCPCB on 2026-11-16. The whole chain runs for
every board (`make all BOARD=valve-node`, about two minutes). The valve node's firmware is written
and tested against a simulated bus ([`docs/valve-node-firmware.md`](docs/valve-node-firmware.md));
the boards arrived. On the first one (2026-11-27) fuses, LED patterns, the serial port in RS-485
mode and the address switch are verified, and the bus test passes except for the monitor, which
needs 24 VAC. Since 2026-12-05 the first node is installed behind the existing controller: Home
Assistant switches its valve and the monitor reports it at 24 VAC; the watchdog reset is next. The printed
cable entry inserts did not grip the cable (2026-12-01), nor did a stuffing box after them (2026-12-02); the entries now press narrow rings of the
insert into a cork-like taper and thin noses into sleeves, one after the other so that both carry the same force
([`docs/valve-node-enclosure.md`](docs/valve-node-enclosure.md), "Cable entries"), to be tried on a printed test piece with one entry before the base is printed again.
The controller has a specification ([`docs/controller-spec.md`](docs/controller-spec.md)), signed
off on 2026-12-16, and a schematic with bill of materials
([`docs/controller-schematic.md`](docs/controller-schematic.md)), signed off on 2026-12-17. On 2026-12-18 the fuses F1 and F2 were replaced by types rated for AC, as the owner
decided on 2026-12-17; the owner signed specification and schematic off again the same day
([`docs/controller-schematic.md`](docs/controller-schematic.md), "Replacement"). The owner signed off layout
and fabrication data ([`docs/controller-layout.md`](docs/controller-layout.md)) by ordering five boards, two
of them assembled, from JLCPCB on 2026-12-18, without a test fit. The printed box
([`docs/controller-enclosure.md`](docs/controller-enclosure.md)) has not been printed yet.
The controller's ESPHome configuration, with a supervisor that keeps at most one valve open and
checks the outputs before and while watering, is written and tested against simulated nodes
([`docs/controller-firmware.md`](docs/controller-firmware.md)); it has not run on a chip yet.

## Rules that are not negotiable

- **English only.** Everything that stays in the repository is English: docs, code, comments,
  commit messages, file names, schematic and board annotations. The repository is public.
- **No private data.** No IP addresses, Wi-Fi names, credentials, document IDs, personal names,
  home directory paths or garden layout beyond what the design needs. Firmware secrets go through
  ESPHome `!secret` and stay out of git. Before committing, run
  `git grep -n -I -e '/Users/' -e '192\.168' -e '@gmail'` and expect no hit except this line.
- **Only the owner orders.** Never upload to or order from JLCPCB or any shop.
- **Print, don't buy.** Mechanical parts (enclosures, seals, inserts, holders) are 3D-printed by the
  owner in TPU or PETG wherever practical. Buy one only when printing cannot do the job.
- **JLCPCB assembles every part.** Boards arrive fully assembled. Choose every electronic part from
  the JLCPCB/LCSC catalogue, by function and rating, from any manufacturer rather than a specific
  brand. Never plan a part the owner buys or solders himself.
- **Every polarised part shows its orientation.** ICs, optocouplers, diodes and connectors carry a
  pin 1 or polarity mark on the silkscreen, so the owner can check each part's rotation in
  JLCPCB's assembly preview (the parts to check: `docs/valve-node-layout.md`, "What the files
  cannot guarantee").
- **Every connector is shown in use.** For each connector, the enclosure and the layout show where
  its cable enters, that the cable has room to bend from the entry to the plug, and that the plug
  can be pulled out with the board installed.
- **Hold points.** A board's next stage does not start before the owner signed off the previous
  one. Each hold point shows the reasoning, not just the result; the hard part of this project is
  switching 24 VAC and surviving surges on a long buried cable, not routing. Before a hold point
  goes to the owner, a model other than the one that did the work reviews the design (Codex or
  Gemini when Claude did it); the hold point lists the findings and what was changed because of
  them.
- **Do not edit generated files by hand.** `boards/*/eda/` is written by `make apply`,
  `make arrange`, `make layout` and `make drc`. Change the `.zen` source, `schematic.py`,
  `layout.py` or `mech.json` instead.

## Commands

```bash
make setup                 # once per checkout: pinned tools into .tools/, Python env into .venv/
make all BOARD=<board>     # whole chain: source -> KiCad files -> ERC -> layout -> DRC -> fab -> enclosure -> collision
make verify BOARD=<board>  # all checks for one board, no committed file is modified
make reproduce BOARD=<board>  # rebuild in a copy, compare with the committed board (valve node, controller)
make verify-changes        # checks scoped to files changed on the current branch/working tree
make help                  # every target with its output
make firmware-test         # valve node firmware: unit tests and bus test; controller supervisor tests
make controller-firmware   # compile the controller's ESPHome configurations (board and dev board)
```

One target per output; the table is in [`docs/toolchain.md`](docs/toolchain.md). `BOARD` defaults
to `throwaway`, the smoke-test board: after changing a tool version or anything in `tools/`, run
`make all && make selftest` on it before touching a real board. `make selftest` also runs checks
on the committed files of the valve node and the controller; after changing a layout, run
`make all BOARD=<board>` first.

## Layout

| Path | Content |
|---|---|
| `boards/<board>/<board>.zen` | Schematic source (Zener) |
| `boards/<board>/schematic.py` | Schematic arrangement script (plain Python, `tools/schlayout.py`); optional |
| `boards/<board>/mech.json` | Board outline and mounting holes: the one interface between board and enclosure |
| `boards/<board>/layout.py` | Placement, design rules and routing (runs in KiCad's Python via `tools/kipython`) |
| `boards/<board>/classmap.json` | Colours for the copper-by-net-class picture of `make plots`; optional |
| `boards/<board>/enclosure.py` | Enclosure model (build123d, runs in the project venv via `uv run`) |
| `firmware/valve-node/` | Valve node firmware: logic in `core/`, chip-specific code in `src/`, simulator in `sim/`, tests |
| `firmware/controller/` | Controller's ESPHome configuration and its `valve_supervisor` component, host tests in `test/`, browser test bench in `bench/` |
| `boards/<board>/eda/` | Generated KiCad project, committed so the design opens without the toolchain |
| `lib/` | Shared parts: copied KiCad symbols and footprints, LCSC footprints, JLCPCB design rules, part-number mapping ([`lib/README.md`](lib/README.md)) |
| `tools/` | Shared scripts: layout helpers, grid router, fabrication outputs, collision check, self-tests, printable thread, renderer for enclosure pictures |
| `scripts/` | Setup and part fetching |
| `docs/` | Durable documentation (Markdown) |
| `build/` | Generated outputs, ignored by git |

## Where to read more

| Question | File |
|---|---|
| How does the chain work, what does each command produce, where is it weak? | [`docs/toolchain.md`](docs/toolchain.md) |
| What is on the bus: wiring, addresses, registers, timing? | [`docs/bus-protocol.md`](docs/bus-protocol.md) |
| What does the installed system look like, what are its weaknesses, what is still unknown? | [`docs/existing-system.md`](docs/existing-system.md) |
| What does the valve node have to do, which parts does it use and why? | [`docs/valve-node-spec.md`](docs/valve-node-spec.md) |
| What does the valve node's schematic add to the specification, what was checked, what goes to the layout? | [`docs/valve-node-schematic.md`](docs/valve-node-schematic.md) |
| What does the valve node's enclosure look like, how does it seal, where do outline and connector positions come from? | [`docs/valve-node-enclosure.md`](docs/valve-node-enclosure.md) |
| Where do the valve node's parts sit, how is 24 VAC kept from the logic, what does an order cost, how is the fit tried? | [`docs/valve-node-layout.md`](docs/valve-node-layout.md) |
| What does the valve node do on the bus, which registers are new, how is the firmware built, tested and programmed? | [`docs/valve-node-firmware.md`](docs/valve-node-firmware.md) |
| What does the controller have to do, how is it powered from 24 VAC, what protects it, which transformer does it need? | [`docs/controller-spec.md`](docs/controller-spec.md) |
| What does the controller's schematic add to the specification, what was checked, what goes to the layout? | [`docs/controller-schematic.md`](docs/controller-schematic.md) |
| What does the controller's box look like, how do cables, plugs and lid go in and out, what is printed? | [`docs/controller-enclosure.md`](docs/controller-enclosure.md) |
| Where do the controller's parts sit and why, how is it ordered, what does it cost? | [`docs/controller-layout.md`](docs/controller-layout.md) |
| How does the controller keep one valve open at a time, and how is its ESPHome configuration built and tried? | [`docs/controller-firmware.md`](docs/controller-firmware.md) |
| Why Zener and not KiCad files? | [`docs/toolchain.md`](docs/toolchain.md) "Schematic format" |
| How do I add a part and map it to an LCSC number? | [`lib/README.md`](lib/README.md) |
| Which license covers what, and what is left out of the open licenses? | [`docs/license.md`](docs/license.md) |

## Cross-cutting facts

- Two Python interpreters, on purpose. `pcbnew` exists only in KiCad's bundled Python 3.9
  (`tools/kipython`); build123d needs the project venv (Python 3.12, `uv run`). A script uses one or
  the other, never both. They exchange data through files (`mech.json`, STEP).
- Coordinates: `mech.json` and `layout.py` use millimetres from the board's top-left corner, x
  right, y down (KiCad). STEP files and `enclosure.py` use the same origin with y up, so a KiCad
  point (x, y) is (x, −y) there. The board's bottom face is z = 0.
- `kicad-cli` writes its results to stdout and Fontconfig noise to stderr. The Makefile drops
  stderr; when a kicad-cli step fails without a message, rerun it by hand without `2>/dev/null`.
- The Zener toolchain version is pinned in the `Makefile` (`ZENER`). Always call Zener through
  `make` or as `.tools/bin/pcb +<version>`; a bare `pcb` follows the newest 0.4.x release.
- Part numbers: every populated part carries `mpn=` (or `Part(mpn=…)`) in the `.zen` source and a
  row in `lib/jlcpcb-parts.csv`. `make fab` fails otherwise.
- Net classes and custom design rules of a board are written by its `layout.py`
  (`kilayout.write_rules`) into `eda/<board>.kicad_pro` and `eda/<board>.kicad_dru`. `pcb apply`
  keeps them but resets the `Default` class from `lib/jlcpcb.zen`.
- Two routers. The throwaway board is routed by Freerouting (`Layout.autoroute`), the two real
  boards by coordinates plus `tools/gridroute.py` (`Layout.router`). Why: `docs/toolchain.md`,
  "Routing".
- Do not keep a worse placement because a better one would reroute much of the board. Routing runs
  by script, so a full reroute costs nothing. On an ordered board a changed board goes to the owner
  first (lesson "A change to the router can change the boards").
- Firmware logic lives in `firmware/valve-node/core/` and has no hardware access, so it
  runs in the simulator and the tests unchanged. Anything that touches a pin or a peripheral goes
  into `src/main.cpp`. After a firmware change run `make firmware firmware-test`.
- The controller's supervisor logic lives in
  `firmware/controller/components/valve_supervisor/supervisor.cpp` (namespace `irrigation`), with
  no ESPHome or hardware access; the host tests run it against the valve node's `core/` on a
  simulated cable. ESPHome glue is in `valve_supervisor.cpp`. After a change run
  `make controller-test controller-firmware`.
- KiCad ERC runs with two rules disabled (`lib_symbol_issues`, `power_pin_not_driven`), set in each
  board's `.kicad_pro`; the reason is in `docs/toolchain.md`. Do not disable further rules to get a
  clean report; fix the cause or record an explicit, explained exclusion.

## Claude Code notes

- Do not use Claude Code's memory system for project facts. Write them here or in `docs/`, where
  they are versioned and visible to everyone.
- Record lessons in "Lessons learned" below when a tool or convention behaved in a non-obvious way
  or the owner corrected an approach. Criterion: would the next agent, starting cold, repeat it?
- One canonical place per fact. Link instead of copying.
- Every rating used in a design decision (voltage, current, temperature, surge) is read from the
  part's datasheet and cited with document and page or table. A number from memory is unverified.
- Describe changes with past tense for the old behaviour and present tense for the new.
- After an enclosure change, export the STL files first (`make enclosure BOARD=<board>`) and tell
  the owner they are ready to print; run the slower checks (`make collide`, `make all`)
  afterwards and report their result separately. Name every STL file and whether it changed since
  the last version handed over, so the owner knows which parts to reprint and which prints still
  hold.

### Lessons learned

- **pcbnew (KiCad 10.0.1): never let Python free an item removed from a board.** After
  `board.Remove(item)` and the item's garbage collection, pcbnew returns untyped `SwigPyObject`
  pointers for the rest of the process (`AttributeError: 'SwigPyObject' object has no attribute …`).
  Keep removed items referenced until exit, as `tools/kilayout.py` `clear()` does. For the same
  reason look footprints up in a dict built from `GetFootprints()`, not with
  `FindFootprintByReference()`.
- **Freerouting: use the jar, not the native `freerouting-cli`.** The 2.5.0 native macOS build
  throws a serialization error on the first routing pass and then hangs forever.
- **`konnect` without arguments on a terminal is an installer.** It writes skills and hooks into
  `~/.claude`. It is an MCP server only when started over a pipe by an MCP client.
- **easyeda2kicad output is not usable as fetched.** Always go through `scripts/fetch-lcsc.sh`
  (format upgrade, embedded 3D model, offset fix, no absolute paths), then check pin types and
  footprint against the datasheet.
- **Zener joins pins that share a name into one net.** KiCad's optotriac symbol calls both unused
  pins `NC`; the board netlist tied pin 3 to pin 5 (the substrate). Give such pins distinct names
  when copying the symbol (`scripts/copy-kicad.py`), and read `eda/default.net` for nets named
  `NC_…` with more than one node.
- **A KiCad symbol for the same part family can number its pins differently.** KiCad's MB6S has the AC
  pins on 1 and 2; MDD's MB10S has + and − there. ERC passes either way. Compare symbol, footprint
  and the maker's drawing by pin number for every part, also for one as plain as a bridge rectifier
  (2026-12-16).
- **`scripts/fetch-lcsc.sh` rewrites every file in `lib/lcsc/`**, not only the part it fetches, and
  undoes the corrections made by hand. After fetching, run `git checkout -- lib/lcsc`; the new
  files are untracked and stay.
- **A new board's `.kicad_pro` has no ERC settings.** The first `make erc` then reports
  `lib_symbol_issues` for every part. Copy the `erc` section from another board's project file; `make
  apply` keeps it.
- **Zener's generated schematic is a netlist, not a drawing.** A board that a person has to review
  needs a `schematic.py`. Zener's in-place update of an arranged schematic reformats it and broke
  it once (library symbol renamed, instances dangling), so `make apply` deletes the schematic,
  recreates it and reruns the arrangement; never commit a schematic that `make apply` did not
  finish.
- **A zero-violation report is only worth something if the check can fail.** `make selftest` proves
  it for the collision check. When adding a check, add the case that makes it fail.
- **OpenCascade (build123d 0.13) and threads.** A ridge swept along a helix and fused to a
  cylinder gave an invalid solid with a wrong volume. `tools/printthread.py` lofts through
  cross-sections instead, which is valid. Intersecting two such thread solids with each other
  still returns nonsense (zero, or the whole volume); against plain bodies it is correct. Check a
  boolean's volume against a hand estimate whenever a thread is involved. A loft is only the
  profile at its sections: with 8 per turn, nut and boss came within 0.14 mm where the play was
  0.3 mm, and the printed nuts bound. `distance_to` between two thread solids is correct; measure
  the gap instead of trusting the construction.
- **A fetched 3D model can sit turned on a correct footprint.** The valve terminal block's pads
  matched the manufacturer's drawing; its model stood turned by 180° and 2.8 mm off (offset and
  rotation as `scripts/fetch-lcsc.sh` left them). The collision check passed with it, and
  later with an electrolytic capacitor of the controller that lay on its side. After
  fetching a part, compare the model's outline in the board STEP with the drawing and look at a
  render: which way does the opening face?
- **A connector is not finished without its mating half.** The valve node's pluggable screw
  terminals fitted; their plugs did not, and could not be pulled with the board in place. Model
  the mated plug and the travel it needs to come free, and put it into the collision check
  (`plugs.step` of `boards/valve-node/enclosure.py`). A wire is a mating half too: a triac of
  2.3 mm stood 1.4 mm in front of a terminal block's wire opening that begins 1.4 mm above the
  board. DRC and the collision check passed; the render showed it. Keep the approach to a wire
  opening free of parts higher than its lower edge.
- **JLCPCB's parts catalogue is the source for stock and price.** The community mirror
  (jlcsearch) missed parts that were in stock and returns at most 100 rows per query. The public
  part pages (`jlcpcb.com/partdetail/C…`) and the catalogue search show stock, price, assembly
  type and the datasheet.
- **Zener does not refresh a footprint that is already on the board.** After changing a file in
  `lib/` (pads of the bus jack), `make apply` reported "layout updated" and the board kept the
  old pads. Delete `eda/<board>.kicad_pcb` and `eda/snapshot.layout.json`, then
  `make apply layout`: the layout script rebuilds everything else.
- **KiCad 10.0.1 did not report a track inside a rule area that forbids tracks.** Zones stay out
  of such an area, a track drawn through it passed DRC. A keep-out that has to hold is also a
  `disallow` rule in the board's `.kicad_dru`, and `make selftest` draws a track into it
  (`tools/selftest-drc.py`). Found only because the self-test was written.
- **Freerouting 2.5.0 does not finish a board with a 0.4 mm pitch package.** On the valve node it
  left 8 to 13 connections open in every run and wrote tracks of 0.12 mm. More passes, narrower
  tracks and pre-drawn stubs did not help. `tools/gridroute.py` replaced it there.
- **Two identical connectors side by side cannot be passed through without crossings.** Each wire
  crosses every other one once. Decide per wire on which side of the pins and on which layer it
  runs before placing anything (`docs/valve-node-layout.md`, "The pass-through").
- **A printed part is designed for the way it lies on the bed.** The first test print of the valve
  node's base needed support under the threads of the cable entries and inside their bores; it
  could only be broken out, and took the thread with it. Look at every face that overhangs more
  than 45° in the print orientation: give a thread on its side a flat underside for the support,
  and a hole on its side a flat roof between 45° flanks (`teardrop` in
  `boards/valve-node/enclosure.py`). A part pressed on from above (a connector, a button) needs
  something under the board, not only the screws in its corners.
- **A SerialUPDI adapter needs a diode when its RX has an LED.** With a CH340 adapter whose RX LED
  loads the RX line, a resistor between TX and RX failed: 2.2 kΩ gave no echo at all, 470 Ω gave
  the echo, but the ATtiny1616's reply never arrived. A Schottky diode 1N5819 (cathode on TX, RX
  directly on UPDI) worked: the first board was programmed on 2026-11-27, fuses read back,
  slow and fast blinking seen. The wiring is in `docs/valve-node-firmware.md`, "Build, test,
  program".
- **No PlatformIO or Arduino core for AVR firmware.** PlatformIO's AVR compiler (GCC 7.3 from
  2022) and its avrdude are Intel binaries and do not run on Apple silicon without Rosetta;
  megaTinyCore ships the same compiler. The firmware is built with Homebrew's native avr-gcc 14
  and avrdude from a plain Makefile (owner's decision, 2026-11-14).
- **JLCPCB places a part by its own footprint, not by ours.** Turn and shift in the placement
  file are corrections between the two. Fetch JLCPCB's footprint with
  `uvx easyeda2kicad@1.0.1 --footprint --lcsc_id=C… --output <scratch dir>` and fit it onto ours
  pad by pad: on the valve node that gave the turn of all nine parts the preview showed, and the
  shift of one within 0.03 mm. It also covers parts the preview shows without a model. Pad
  numbers of two-pin parts (LED) can differ in meaning; check those by the polarity mark. A
  part that looks the same turned by 180° (a pin header) shows a wrong turn in the preview only
  by JLCPCB's pin 1 mark: J3's first correction set the row's direction and left pin 1 on GND.
- **Never retype pad positions; read them from the footprint.** The pockets under the RJ45 jacks
  came from a hand-typed list with the two rows of the contacts' zigzag swapped. Neighbouring
  pockets overlap into one slot, so the collision check passed; the owner saw it on the print.
  `footprint_pads` in `boards/valve-node/enclosure.py` reads them from `lib/lcsc/`.
- **A flat cone does not squeeze a solid TPU insert; it wedges it.** The cable entries' seat was a
  cone of 9° per side with a 14 mm insert printed solid. Printed, the nut stopped short of its
  stop and the cable slid as before, with and without a washer: 9° is far below the angle of
  friction of TPU on PETG (about 25 to 35°), so the hand's force went into friction at the wall.
  A softer TPU wedges the same way. A stuffing box (the insert shut in between washers) did not
  grip either: a nut turned by hand gives 1 to 3 MPa over the whole face, and a shut-in hole in
  95A shrinks by p·r/(2G), a few hundredths. Press narrow, thin-walled rings into cones of 45°
  instead, as a compression fitting does: small area, squeeze set by geometry
  ([`docs/valve-node-enclosure.md`](docs/valve-node-enclosure.md), "Why not a stuffing box").
  Try such a seal on a printed test piece before printing the whole part.
- **Two seals pressed by one nut go in series, not side by side.** The valve node's insert rested
  on its noses at one end and its collar at the other at once; whichever touched first would have
  taken the force, and 0.2 mm of print tolerance decides that (owner, 2026-12-03). Arrange the
  parts so that the force passes one ring and then the other. A slit seal only seals where one
  ring presses boss, slit and cable together at the same place: water that enters the slit
  between two rings comes out at the cable. A seal whose squeeze comes from a fit (a band
  0.2 mm smaller than the insert) depends on print tolerances; a shallow taper the part is
  pushed into, like a cork, sets the squeeze by force instead (owner, 2026-12-03).
- **A free TPU lip pushed lengthwise widens, hole and all.** Short noses pressed into 45° cones
  only at their tip held two valve wires somewhat (owner, 2026-12-03). To turn the lengthwise push
  into pressure on the cable, the lip needs a close sleeve around it: then it is a stuffing box on
  the small face of the lip, several times the pressure of one on the whole insert.
- **A valid solid can still export an open mesh.** The boss's neck and its lofted thread met face
  to face; build123d called the union valid, the STL had a seam of open edges, and the slicer
  dropped layers of the test piece (owner, 2026-12-04). Let solids that are fused overlap instead
  of touching; `boards/valve-node/enclosure.py` checks every printed STL for open edges.
- **A missing Modbus node can starve the ones that answer.** ESPHome 2026.7 waits 2000 ms for
  each response, pauses 600 ms before each request and retries 4 times, and probes an offline node
  on every update. With nodes 2 to 4 configured but not connected, node 1 was polled less than
  once a minute, its 60 s bus-loss timeout closed the valve, and the owner saw "online" and a
  valve that did not switch (2026-12-05). The controller's settings are in
  [`docs/bus-protocol.md`](docs/bus-protocol.md#controller). The controller is an ESP8266, whose
  ESPHome toolchain needs Rosetta on Apple silicon; without it, compile in the
  `ghcr.io/esphome/esphome` Docker image of the same version and upload with
  `esphome upload --file`.
- **No renderer is installed for build123d.** Pictures of an enclosure come from
  `tools/render3d.py` (numpy and Pillow, both already there). build123d's own `tessellate()`
  stops at a face the mesher left empty; the renderer meshes through OCP and skips it.
- **Reading the JLCPCB catalogue and LCSC datasheets from a script.** The catalogue search of
  jlcpcb.com answers a JSON request (POST to
  `/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList` with `keyword`,
  `currentPage`, `pageSize`) with stock, price tiers, class and the datasheet link of each part.
  An LCSC datasheet link on `wmsc.lcsc.com` returns a small HTML page whose script redirects to the
  PDF; fetch that address with an LCSC referer. Links on `www.lcsc.com` give a viewer page
  instead; the same file name under `wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/` works. Some datasheets carry a scrambled text layer (Hongfa relay, MDD
  rectifier): `pdftotext` returns nonsense, so render the page (`pdftoppm -png`) and read the
  picture. A part without a readable datasheet is not a part to base a rating on; pick another.
- **Check a module's lifecycle status, not only its stock.** The ESP32-C3-MINI-1-N4 had 18,000
  pieces at JLCPCB and is marked "not recommended for new designs" in Espressif's datasheet
  (v2.2, p. 3); the H4X variant is the recommended one that was in stock (2026-12-06).
- **Check a fault between two pairs as a circuit, not as a voltage.** The controller's first
  specification fed the logic from the 24 VAC pair through a rectifier and called a contact between
  a 24 VAC wire and a bus wire harmless, because every part withstood the voltage. The rectifier
  closed the circuit, and the current would have burnt the TVS diodes, which stand a surge of a
  millisecond and no more. Codex found it (2026-12-16). Draw the loop of each fault and name what limits
  its current.
- **A net gets the rules of every net class pattern it matches.** The controller's logic net `AC_OK`
  matched `AC_*` as well as its own class, and KiCad held it to the 3 mm of the 24 VAC side: 80
  violations with the right copper. Name the nets of a class narrowly (`AC_?`, `AC_IN_?`)
  (2026-12-17).
- **Change a footprint in `lib/`, not on the board.** A helper in the layout script that trimmed silkscreen on
  the board made DRC report `lib_footprint_mismatch`. Edit the file in `lib/`, then rebuild the board as
  described above ("Zener does not refresh a footprint").
- **Draw the long signals by hand before the router runs.** On the controller the grid router needed
  minutes and found no way for the last nets. With the supplies, the USB pair and four lanes
  drawn by coordinates it takes 18 seconds in all.
- **A zone's own clearance beats its net class, and DRC stays silent.** The controller's reservoir zones kept
  KiCad's default of 0.15 mm although their class asks for 0.6 mm, and copper of opposite poles came
  within 0.25 mm with a clean report (Codex, 2026-12-17). Give every zone of a class with a larger
  clearance `SetLocalClearance`, and write the distance as a custom rule; a custom rule beats the zone.
- **Never put an open via into a pad that gets solder paste.** It draws the solder away. Put the vias beside the
  thermal pad and join them with short wide copper.
- **JLCPCB does not always offer Economic assembly.** For the controller its form offered only Standard
  (set-up €23.95 instead of about $8, X-ray inspection), and the quote came out about $35 above the estimate
  (2026-12-18). Look at the assembly types the form offers before estimating a board's cost.
- **A part without a 3D model is missing in the collision check without a word.** `tools/collide.py` names such
  parts; give them blocks (`STAND_INS` in `boards/controller/enclosure.py`). KiCad 10.0.1 refers to models it does
  not ship (USB-C socket, a button, 1812 fuse, VSON-8): the owner saw the gaps in the renders (2026-12-18). Copies of
  those footprints in `lib/lcsc/` carry JLCPCB's models ([`lib/README.md`](lib/README.md)).
- **The grid router sees hand-drawn copper only where it passes the nodes of its 0.1 mm grid.** A track from a pin
  to a pad centre off the grid (y = 8.625) looked unconnected, and `tools/gridroute.py` drew a second 3.3 V track
  beside it (2026-12-18). End hand-drawn tracks on the grid and add a short stub to an off-grid centre.
- **A clamp behind a fuse does not protect the fuse.** Once F1 of the controller has tripped, its TVS diode is cut
  off from the source, and nothing limits the surge across the fuse; between two clamped ends the levels
  add up (2026-12-17). Work out the voltage across the open or tripped fuse for a surge from either side, and take
  its AC rating from the datasheet. "60 V" on a resettable fuse usually means DC.
- **Weigh how likely a fault is before adding a part against it.** The analysis of F1 and F2 ended in a third
  diode against a surge that arrives while a fuse is tripped, and a further card on the valve node. The
  owner called it overengineered (2026-12-17). Name what has to coincide for the fault, and prefer swapping a part over
  adding one.
- **A through-hole part's 3D model shows its leads as delivered, not as soldered.** The controller's RXEF075
  fuse came with leads 6.2 mm below the board, and the collision check found them in the floor of the box. JLCPCB
  cuts leads but states no length: ask for one in the order's remark field, and cut the model's leads to that length
  (`docs/controller-layout.md`, "F1 and F2 rated for AC") (2026-12-18).
- **A test must not race a simulated clock against wall time.** The bus test ran the simulator's
  clock 180 times faster and slept; 55 ms of delay under load made 50 s of silence more than 60 s,
  and the check failed once with no firmware change (2026-12-18). Step a simulated clock from the
  test and wait for confirmations, also for "no answer" (`sim/sim.cpp --step`, `sync`). To try a
  timing test under load, run it with `taskpolicy -b` beside a dozen busy processes: the old test
  failed there in 20 of 20 runs; normal priority beside 56 busy processes did not show it.
- **A change to the router can change the boards.** Commit ac05d56 sped up `tools/gridroute.py` without changing a cost or a
  rule. It took another path among equals, so `make all` no longer gave the committed controller board, and
  DRC, `make verify` and `make selftest` all passed (found 2026-12-17). `make reproduce BOARD=<board>` now
  rebuilds a board in a copy and compares the copper (`docs/toolchain.md`, "Rebuild check"); `make verify-changes`
  runs it for both real boards after such a change. Both real boards are ordered: if one comes out
  differently, for whatever reason, tell the owner instead of committing it.
- **A C++ namespace must not share the name of an ESPHome component.** The supervisor's core in a
  namespace `valve_supervisor` made every use inside `esphome::valve_supervisor` ambiguous, and the
  build failed. The core's namespace is `irrigation`. ESPHome for the ESP32 (esp-idf) builds
  natively on Apple silicon; only the ESP8266 toolchain needs Rosetta or Docker (2026-12-18).
- **A state machine on a bus has to drop the requests queued for the state it leaves.** The
  controller's supervisor first sent a retry or a queued write after it had changed state, and an
  answer for the old state could be taken for the new one. Codex found it (2026-12-18). On every
  change of state, unsent requests are dropped and an answer still on the wire is waited for and
  ignored; the host tests cover a valve withdrawn or replaced while it opens.
