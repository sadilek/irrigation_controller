# Part libraries

| Path | Content |
|---|---|
| `kicad/` | Symbols (`symbols/`, one file each) and footprints (`footprints.pretty/`) copied from the KiCad installation with `scripts/copy-kicad.py`. First choice for anything KiCad's library has: the pin types are right, so ERC means something. 3D models stay references into the KiCad installation; where KiCad 10.0.1 ships none, a copy in `lcsc/` carries JLCPCB's ([below](#lcsc-kicad-footprints-with-a-model-from-jlcpcb)). |
| `lcsc/` | Symbols and footprints fetched from LCSC/EasyEDA with `scripts/fetch-lcsc.sh C<number>`. STEP models are embedded in the footprint files, so there are no model paths to configure. Zener package (`pcb.toml`). Not covered by the repository's open licenses ([`docs/license.md`](../docs/license.md), "Publication", point 1); prefer KiCad's library. |
| `jlcpcb.zen` | Design rules and net classes for the JLCPCB two-layer process; boards pass it as `Board(config=JLCPCB_2L)`. |
| `jlcpcb-parts.csv` | The mapping from manufacturer part number to LCSC number that `make fab` uses for the JLCPCB BOM and placement file. |

Standard KiCad symbols and footprints come from two places. Zener bundles a subset (passives, LEDs,
pin headers, mounting holes, test points, …) behind its generics, e.g. `@stdlib/generics/Resistor.zen`.
Anything else is copied from the KiCad installation into a library directory here and referenced with
`Symbol(library=…)` and `footprint=File(…)`; Zener does not read KiCad's global library tables.

Eight fetched footprints are changed by hand, each against the manufacturer's drawing
([`docs/valve-node-layout.md`](../docs/valve-node-layout.md) and
[`docs/controller-layout.md`](../docs/controller-layout.md), "Deviations"). Fetching any part with
`scripts/fetch-lcsc.sh` overwrites that; `git checkout -- lib/lcsc` brings it back.

| Footprint | Changed |
|---|---|
| `RJ45-TH_RJHSE-5080` | Pads 1.4 mm with 0.9 mm holes (fetched: 1.6 and 1.0); the two pegs are unplated holes of 3.25 mm (fetched: plated, 3.3 mm, no pad); silkscreen ends inside the board edge |
| `CONN-TH_4P-P5.08_KF142R-5.08-4P` | 3D model turned by 180° and moved so that it matches the pads and Kefa's drawing (fetched: wire openings on the wrong side); silkscreen reduced to two side lines inside the board edge |
| `CONN-TH_2P-P5.08_KF142R-5.08-2P` | The same two changes as on the four-pole block |
| `CONN-TH_2P-P5.08_KF2EDGR-5.08-2P` | Silkscreen reduced to the outline behind the board edge, clear of the pads. Not used by a board since the valve node's terminals changed |
| `CAP-SMD_BD12.5-L13.0-W13.0-FD` | 3D model set upright (fetched: lying on its side); silkscreen outline drawn in by 0.1 mm, clear of the pads; a stray circle removed |
| `WIFIM-SMD_ESP32-C3-MINI-1` | Silkscreen around the antenna removed: that part of the module stands out over the board edge |
| `FUSE-SMD_L10.1-W3.1` | Pads 0.025 mm further in, for Littelfuse's land pattern (gap 6.10 mm, 12.6 mm over all; fetched: 6.15 and 12.65); courtyard around the pads (fetched: the body only, smaller than the pads); a stray dot on the silkscreen removed; body outline on the fabrication layer for the assembly drawing |
| `FUSE-TH_L10.2-W3.0-P5.10-D0.8-S1.20` | Courtyard 0.25 mm around the body (fetched: the largest body itself); body outline on the fabrication layer; 3D model with the leads cut 2.5 mm below the board, as JLCPCB is asked to deliver them (fetched: 6.2 mm) |

A board keeps the footprint it was created with: after changing a footprint file, delete the
board file as described in `CLAUDE.md`, "Lessons learned".

## `lcsc/`: KiCad footprints with a model from JLCPCB

KiCad 10.0.1 refers to 3D models it does not ship for four footprints the controller uses. Without a model a part is
missing from renders and the board STEP. Copies of these four in `lcsc/lcsc.pretty/` carry the STEP model of the part
JLCPCB places, fetched with `uvx easyeda2kicad@1.0.1 --3d --lcsc_id=C…` and embedded with
`.tools/bin/pcb embed-step <footprint> <step>`; pads and everything else are KiCad's. They sit in `lcsc/` because the
models are EasyEDA's, which the open licenses do not cover ([`docs/license.md`](../docs/license.md)). `pcb rectify check`
finds each model aligned with its pads. The originals in `kicad/` are unchanged; the valve node uses the fuse's.

| Footprint | Model of | Changed beyond embedding |
|---|---|---|
| `Fuse_1812_4532Metric` | C70108 | none |
| `SW_Push_1P1T_XKB_TS-1187A` | C318884 | none |
| `USB_C_Receptacle_HRO_TYPE-C-31-M-12` | C165948 | turned by 180° and moved (`pcb rectify fix`): the front of the socket stands 0.45 mm over the board edge (maker's drawing: 0.49 mm). Height offset −0.08 mm instead of the −0.2 mm `rectify` chose: the contacts sit on the board (z = 1.53 mm in the board STEP) instead of 0.12 mm inside it. JLCPCB's footprint has its origin 1.4 mm away from KiCad's: the `position_offset` in `jlcpcb-parts.csv` |
| `VSON-8-1EP_3x3mm_P0.65mm_EP1.65x2.4mm` | C5215923 | none |

## `kicad/`: copied and renamed symbols

`scripts/copy-kicad.py sym <Library>:<Symbol> [<new name>] [<pin>=<name> ...]` and
`scripts/copy-kicad.py fp <Library>:<Footprint>`. Some symbols are copies under another name or have renamed pins,
because KiCad has no symbol for the part but one with the same package and pin assignment. Each
was checked against the part's datasheet ([`docs/valve-node-schematic.md`](../docs/valve-node-schematic.md),
[`docs/controller-schematic.md`](../docs/controller-schematic.md)).

| Symbol | Copied from | Changed |
|---|---|---|
| `THVD2410DR` | `Interface_UART:THVD1450DR` | name |
| `THVD2410DRB` | `THVD2410DR` above | name; the thermal pad as pin 9 on `GND` |
| `T410-600B` | `Triac_Thyristor:BT136-600` | name |
| `EL3053` | `Relay_SolidState:MOC3052M` | name; pins 3 and 5 named `NC3` and `NC5`, because Zener joins pins that share a name into one net |
| `LTV-814S` | `Isolator:LTV-814` | name |
| `BAV99` | `Diode:BAV99` | pins named `A`, `K`, `COM`; KiCad's names repeat |
| `MB10S` | `Device:D_Bridge_+-AA` | name; pins named `POS`, `NEG`, `AC1`, `AC2`. Not from KiCad's `MB6S`, which numbers the pins differently from MDD |
| `URB4812S-6WR3` | `Converter_DCDC:TEC2-4812WI` | name; the pins that stay open named `NC5` and `NC8` |
| `HF115F-2Z-x4` | `Relay:HF115F-2Z-x4` | pins named after their function (`COM1`, `NO1`, …), names not drawn |

`ESP32-C3-MINI-1` is drawn for this repository after Espressif's datasheet (v2.3, table 3-1), because
KiCad 10.0.1 has none for this module. Its 14 open pins are hidden pins along the lower edge.

Two footprints are changed: `USB_C_Receptacle_HRO_TYPE-C-31-M-12` has silkscreen that ends inside the
board edge with the socket 0.45 mm over it, and `C_1808_4520Metric_Gap3.0mm` is KiCad's `C_1808_4520Metric` with pads moved
outwards for a gap of 3.0 mm, the distance between the two sides of the controller.

## `jlcpcb-parts.csv`

Every populated part on a board must have a row, otherwise `make fab` stops.

| Column | Meaning |
|---|---|
| `mpn`, `manufacturer` | As written in the `.zen` source (`mpn=`, `Part(mpn=…)`). The join key is `mpn`. |
| `lcsc` | LCSC part number that JLCPCB places. |
| `class` | `basic`, `extended` (per-part setup fee) or `unverified`. Confirm on jlcpcb.com/parts before an order; community search mirrors are incomplete. |
| `assembly` | `smt` (in BOM and placement file), `tht` (in BOM, through-hole assembly) or `none` (left out, soldered by hand). |
| `rotation_offset` | Degrees added to the KiCad rotation in the placement file, for parts whose JLCPCB reel orientation differs from the KiCad footprint. Found in JLCPCB's placement preview, then recorded here so the fix is not repeated by hand per order. |
| `position_offset` | `dx dy` in millimetres, in the footprint's own coordinates (before its rotation), added to the point the placement file gives. For a part whose model JLCPCB's preview shows off its pads; measured there. Empty for most parts. |
