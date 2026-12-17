# One command per output. `make help` lists them; docs/toolchain.md explains the chain.
# Usage: make <target> [BOARD=<directory under boards/>]

BOARD ?= throwaway
# Exact Zener toolchain. The `pcb-version` lane in pcb.toml floats to the newest 0.4.x release;
# this pin keeps builds reproducible. Raise it deliberately and rerun `make all`.
ZENER ?= 0.4.101

SRC := boards/$(BOARD)
EDA := $(SRC)/eda
OUT := build/$(BOARD)
PCB := $(abspath .tools/bin/pcb) +$(ZENER)
KICAD ?= /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
# kicad-cli prints dozens of Fontconfig warnings on stderr; its real messages go to stdout.
QUIET := 2>/dev/null
KIPY := tools/kipython
# KiCad's Python prints harmless SWIG and wxWidgets chatter; drop it, keep the exit status.
FILTER := 2>&1 | grep -v -e 'memory leak' -e 'create wxApp' ; exit $${PIPESTATUS[0]}

# Firmware: rules are in firmware/valve-node/Makefile; avr-gcc and avrdude come from Homebrew.
FW := firmware/valve-node
FWOUT := build/valve-node/firmware
PORT ?=
NODES ?= 1
SPEED ?= 1

SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
.PHONY: help setup check apply arrange bom erc schematic layout drc render plots fab enclosure collide all verify selftest clean firmware firmware-test firmware-sim firmware-bench firmware-upload

help: ## List the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 12

setup: ## Install the pinned toolchain into .tools/ and .venv/
	scripts/setup.sh

check: ## Compile the Zener source: connectivity, typed nets, voltage checks
	cd $(SRC) && $(PCB) build $(BOARD).zen

apply: check ## Generate/update the KiCad schematic and board from the Zener source, then arrange the schematic
	@# A schematic.py redraws the whole sheet, so Zener starts from an empty one: its incremental
	@# update of an arranged schematic left a library symbol renamed and its instances dangling.
	@if [ -f $(SRC)/schematic.py ]; then rm -f $(EDA)/$(BOARD).kicad_sch; fi
	cd $(SRC) && $(PCB) apply --no-open $(BOARD).zen
	@$(MAKE) --no-print-directory arrange BOARD=$(BOARD)

arrange: ## Arrange the schematic from boards/<board>/schematic.py (if the board has one), then compare it with the source
	@if [ -f $(SRC)/schematic.py ]; then uv run python $(SRC)/schematic.py && cd $(SRC) && $(PCB) build -D warnings $(BOARD).zen; fi

erc: ## KiCad electrical rules check on the generated schematic -> build/<board>/erc.rpt
	@mkdir -p $(OUT)
	$(KICAD) sch erc --severity-all --exit-code-violations -o $(OUT)/erc.rpt $(EDA)/$(BOARD).kicad_sch $(QUIET)

schematic: ## Schematic as PDF -> build/<board>/<board>-schematic.pdf
	@mkdir -p $(OUT)
	$(KICAD) sch export pdf -o $(OUT)/$(BOARD)-schematic.pdf $(EDA)/$(BOARD).kicad_sch $(QUIET)

bom: ## Review BOM with LCSC numbers, assembly side and unpopulated footprints -> build/<board>/<board>-bom.csv, .md
	@$(KIPY) tools/bom.py $(BOARD) $(FILTER)

layout: ## Outline, placement, zones and routing from boards/<board>/layout.py
	@$(KIPY) $(SRC)/layout.py $(FILTER)

drc: ## Fill zones, then KiCad design rules check -> build/<board>/drc.rpt
	@mkdir -p $(OUT)
	$(KICAD) pcb drc --refill-zones --save-board --severity-all --exit-code-violations -o $(OUT)/drc.rpt $(EDA)/$(BOARD).kicad_pcb $(QUIET)

render: ## 3D renders of the board: top, bottom, at an angle -> build/<board>/render-*.png
	@mkdir -p $(OUT)
	$(KICAD) pcb render --side top --quality high -w 1600 -h 1000 -o $(OUT)/render-top.png $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET)
	$(KICAD) pcb render --side bottom --quality high -w 1600 -h 1000 -o $(OUT)/render-bottom.png $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET)
	$(KICAD) pcb render --side top --rotate "-40,0,-20" --perspective --quality high -w 1600 -h 1000 -o $(OUT)/render-angle.png $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET)

PLOT := $(KICAD) pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet
plots: ## Flat drawings: copper per side, copper by net class, assembly drawing, 1:1 print -> build/<board>/plots/
	@mkdir -p $(OUT)/plots
	$(PLOT) --layers F.Cu,F.SilkS,Edge.Cuts -o $(OUT)/plots/copper-top.svg $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET)
	$(PLOT) --layers B.Cu,B.SilkS,Edge.Cuts --mirror -o $(OUT)/plots/copper-bottom.svg $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET)
	$(PLOT) --layers F.Fab,Edge.Cuts --black-and-white --sp -o $(OUT)/plots/assembly-top.svg $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET)
	$(KICAD) pcb export pdf --mode-single --scale 1 --black-and-white --layers Edge.Cuts,F.Fab,F.SilkS,Cmts.User -o $(OUT)/plots/$(BOARD)-1to1.pdf $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET)
	@$(KIPY) tools/classmap.py $(BOARD) $(FILTER)

fab: ## Gerbers + drill (zip), JLCPCB BOM and placement file, board STEP -> build/<board>/fab/
	@$(KIPY) tools/fab.py $(BOARD) $(FILTER)

enclosure: ## Enclosure parts as STEP and STL, for the real boards also pictures -> build/<board>/enclosure/, print/, views/
	uv run python $(SRC)/enclosure.py

collide: ## Collision check: board STEP against the enclosure parts
	uv run python tools/collide.py $(BOARD)

firmware: ## Valve node firmware for the ATtiny1616 -> build/valve-node/firmware/valve-node.hex
	@$(MAKE) --no-print-directory -C $(FW) hex

firmware-test: ## Firmware checks on the computer: unit tests, then the bus test against the simulator
	@$(MAKE) --no-print-directory -C $(FW) test sim
	uv run python $(FW)/bustest.py

firmware-sim: ## Simulated valve nodes on /tmp/valve-node-bus for mbpoll and others (NODES=1,2,3,4 SPEED=60)
	@$(MAKE) --no-print-directory -C $(FW) sim
	$(FWOUT)/sim --nodes $(NODES) --speed $(SPEED)

firmware-bench: ## Test bench in the browser: four simulated nodes, polled like the controller does -> http://127.0.0.1:8485/
	@$(MAKE) --no-print-directory -C $(FW) sim
	uv run python $(FW)/bench.py

firmware-upload: ## Program fuses and firmware over UPDI (PORT=<serial device of the UPDI adapter>)
	@$(MAKE) --no-print-directory -C $(FW) upload PORT=$(PORT)

all: apply erc schematic layout drc render plots fab enclosure collide ## The whole chain, source to checked outputs

verify: check erc ## All checks without modifying committed files (zones as last filled by `make drc`)
	$(KICAD) pcb drc --severity-all --exit-code-violations -o $(OUT)/drc.rpt $(EDA)/$(BOARD).kicad_pcb $(QUIET)
	@$(MAKE) --no-print-directory fab enclosure collide BOARD=$(BOARD)

selftest: ## Prove the checks can fail: a lowered lid (every enclosure), a lid that cannot be taken off, a misplaced programming plug, board supports without pin pockets, a thread with too little play, a changed schematic, a logic track near 24 VAC, a wrong firmware timeout
	uv run python boards/throwaway/enclosure.py --lid-drop 6 >/dev/null
	@if uv run python tools/collide.py throwaway >/dev/null; then echo "selftest: collision NOT detected"; exit 1; else echo "selftest: collision detected as expected"; fi
	uv run python boards/throwaway/enclosure.py >/dev/null
	uv run python boards/valve-node/enclosure.py --no-views --lid-drop 8 >/dev/null
	@if uv run python tools/collide.py valve-node >/dev/null; then echo "selftest: valve node collision NOT detected"; exit 1; else echo "selftest: valve node collision detected as expected"; fi
	uv run python boards/valve-node/enclosure.py --no-views --updi-shift 1.27 >/dev/null
	@if uv run python tools/collide.py valve-node >/dev/null; then echo "selftest: UPDI plug between its pins NOT detected"; exit 1; else echo "selftest: UPDI plug between its pins detected as expected"; fi
	uv run python boards/valve-node/enclosure.py --no-views --no-pockets >/dev/null
	@if uv run python tools/collide.py valve-node >/dev/null; then echo "selftest: board support on the pins NOT detected"; exit 1; else echo "selftest: board support on the pins detected as expected"; fi
	@if uv run python boards/valve-node/enclosure.py --no-views --thread-steps 8 >/dev/null 2>&1; then echo "selftest: thread with too little play NOT detected"; exit 1; else echo "selftest: thread with too little play detected as expected"; fi
	uv run python boards/valve-node/enclosure.py --no-views >/dev/null
	@tools/selftest-schematic.sh valve-node $(PCB)
	@# A ground track 2.5 mm from the 24 VAC jumper pads, one under an optocoupler, one under a screw head.
	@$(KIPY) tools/selftest-drc.py valve-node GND F.Cu 60.0 31.0 60.0 33.0 "24 VAC to logic" $(FILTER)
	@$(KIPY) tools/selftest-drc.py valve-node GND B.Cu 62.0 10.0 66.0 10.0 "no copper under the optocouplers" $(FILTER)
	@$(KIPY) tools/selftest-drc.py valve-node GND F.Cu 6.5 2.0 6.5 6.0 "screw heads and standoffs" $(FILTER)
	uv run python boards/controller/enclosure.py --no-views --lid-drop 4 >/dev/null
	@if uv run python tools/collide.py controller >/dev/null; then echo "selftest: controller collision NOT detected"; exit 1; else echo "selftest: controller collision detected as expected"; fi
	uv run python boards/controller/enclosure.py --no-views --no-pockets >/dev/null
	@if uv run python tools/collide.py controller >/dev/null; then echo "selftest: controller board support on the pins NOT detected"; exit 1; else echo "selftest: controller board support on the pins detected as expected"; fi
	@echo '["J3"]' > build/controller/stand-ins.json
	@if uv run python tools/collide.py controller >/dev/null; then echo "selftest: populated part missing in the collision check NOT detected"; exit 1; else echo "selftest: populated part missing in the collision check detected as expected"; fi
	@if uv run python boards/controller/enclosure.py --no-views --hook 2.5 >/dev/null 2>&1; then echo "selftest: lid that cannot be taken off NOT detected"; exit 1; else echo "selftest: lid that cannot be taken off detected as expected"; fi
	uv run python boards/controller/enclosure.py --no-views >/dev/null
	@# A ground track 2.3 mm from a 24 VAC jumper pad, one across the isolation gap, one under a screw head.
	@$(KIPY) tools/selftest-drc.py controller GND F.Cu 48.3 52.0 48.3 54.0 "24 VAC to logic" $(FILTER)
	@# The reservoir's minus wire on the copper of its plus: a zone's own clearance hides it from the net class.
	@$(KIPY) tools/selftest-drc.py controller RES_N F.Cu 63.8 24.0 65.0 24.0 "inside the 24 VAC side" $(FILTER)
	@$(KIPY) tools/selftest-drc.py controller GND B.Cu 48.0 26.0 50.0 26.0 "no copper in the isolation gap" $(FILTER)
	@$(KIPY) tools/selftest-drc.py controller GND F.Cu 1.5 24.0 1.5 28.0 "screw heads and standoffs" $(FILTER)
	@$(MAKE) --no-print-directory -C $(FW) selftest-sim >/dev/null
	@if uv run python $(FW)/bustest.py --simulator $(FWOUT)/sim-selftest >/dev/null; then echo "selftest: wrong bus-loss timeout NOT detected"; exit 1; else echo "selftest: wrong bus-loss timeout detected as expected"; fi

clean: ## Remove generated outputs
	rm -rf build
