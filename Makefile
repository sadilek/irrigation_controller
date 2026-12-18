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
FILTER := 2>&1 | grep -v -e 'memory leak' -e 'create wxApp' -e 'Adding duplicate image handler' ; exit $${PIPESTATUS[0]}

# Firmware: rules are in firmware/valve-node/Makefile; avr-gcc and avrdude come from Homebrew.
FW := firmware/valve-node
FWOUT := build/valve-node/firmware
PORT ?=
NODES ?= 1
SPEED ?= 1
# Controller firmware: ESPHome configurations, rules in firmware/controller/Makefile.
CFW := firmware/controller
CONFIG ?= controller
DEVICE ?=

SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
.PHONY: help setup check apply arrange bom erc schematic layout drc render plots fab enclosure collide all verify reproduce verify-changes selftest clean firmware firmware-test firmware-sim firmware-bench firmware-upload controller-test controller-bench controller-firmware controller-upload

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
	@$(KICAD) pcb render --side top --quality high -w 1600 -h 1000 -o $(OUT)/render-top.png $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET) & p1=$$!; \
	$(KICAD) pcb render --side bottom --quality high -w 1600 -h 1000 -o $(OUT)/render-bottom.png $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET) & p2=$$!; \
	$(KICAD) pcb render --side top --rotate "-40,0,-20" --perspective --quality high -w 1600 -h 1000 -o $(OUT)/render-angle.png $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET) & p3=$$!; \
	wait $$p1 && wait $$p2 && wait $$p3

PLOT := $(KICAD) pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet
plots: ## Flat drawings: copper per side, copper by net class, assembly drawing, 1:1 print -> build/<board>/plots/
	@mkdir -p $(OUT)/plots
	@$(PLOT) --layers F.Cu,F.SilkS,Edge.Cuts -o $(OUT)/plots/copper-top.svg $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET) & p1=$$!; \
	$(PLOT) --layers B.Cu,B.SilkS,Edge.Cuts --mirror -o $(OUT)/plots/copper-bottom.svg $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET) & p2=$$!; \
	$(PLOT) --layers F.Fab,Edge.Cuts --black-and-white --sp -o $(OUT)/plots/assembly-top.svg $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET) & p3=$$!; \
	$(KICAD) pcb export pdf --mode-single --scale 1 --black-and-white --layers Edge.Cuts,F.Fab,F.SilkS,Cmts.User -o $(OUT)/plots/$(BOARD)-1to1.pdf $(EDA)/$(BOARD).kicad_pcb >/dev/null $(QUIET) & p4=$$!; \
	($(KIPY) tools/classmap.py $(BOARD) $(FILTER)) & p5=$$!; \
	wait $$p1 && wait $$p2 && wait $$p3 && wait $$p4 && wait $$p5

fab: ## Gerbers + drill (zip), JLCPCB BOM and placement file, board STEP -> build/<board>/fab/
	@$(KIPY) tools/fab.py $(BOARD) $(FILTER)

ENCLOSURE_FLAGS ?=
enclosure: ## Enclosure parts as STEP and STL, for the real boards also pictures -> build/<board>/enclosure/, print/, views/
	uv run python $(SRC)/enclosure.py $(ENCLOSURE_FLAGS)

collide: ## Collision check: board STEP against the enclosure parts
	uv run python tools/collide.py $(BOARD)

firmware: ## Valve node firmware for the ATtiny1616 -> build/valve-node/firmware/valve-node.hex
	@$(MAKE) --no-print-directory -C $(FW) hex

firmware-test: ## Firmware checks on the computer: node unit tests, bus test against the simulator, controller tests
	@$(MAKE) --no-print-directory -C $(FW) test sim
	uv run python $(FW)/bustest.py
	@$(MAKE) --no-print-directory -C $(CFW) test

firmware-sim: ## Simulated valve nodes on /tmp/valve-node-bus for mbpoll and others (NODES=1,2,3,4 SPEED=60)
	@$(MAKE) --no-print-directory -C $(FW) sim
	$(FWOUT)/sim --nodes $(NODES) --speed $(SPEED)

firmware-bench: ## Test bench in the browser: four simulated nodes, polled like the controller does -> http://127.0.0.1:8485/
	@$(MAKE) --no-print-directory -C $(FW) sim
	uv run python $(FW)/bench.py

firmware-upload: ## Program fuses and firmware over UPDI (PORT=<serial device of the UPDI adapter>)
	@$(MAKE) --no-print-directory -C $(FW) upload PORT=$(PORT)

controller-test: ## Controller's valve supervisor against simulated valve nodes running the node firmware
	@$(MAKE) --no-print-directory -C $(CFW) test

controller-bench: ## Test bench in the browser: the controller's supervisor and four simulated nodes, faults to inject -> http://127.0.0.1:8486/
	@$(MAKE) --no-print-directory -C $(CFW) bench
	python3 $(CFW)/bench/bench.py

controller-firmware: ## Compile the controller's ESPHome configurations (board and dev board) -> build/controller/firmware/esphome/
	@$(MAKE) --no-print-directory -C $(CFW) compile

controller-upload: ## Build and flash the controller (CONFIG=controller|devboard, DEVICE=<serial port or address>)
	@$(MAKE) --no-print-directory -C $(CFW) upload CONFIG=$(CONFIG) DEVICE=$(DEVICE)

all: apply erc schematic layout drc render plots fab enclosure collide ## The whole chain, source to checked outputs

verify: ## All checks without modifying committed files (zones as last filled by `make drc`, no enclosure PNG views)
	@mkdir -p $(OUT)
	@(cd $(SRC) && $(PCB) build $(BOARD).zen) & p1=$$!; \
	$(KICAD) sch erc --severity-all --exit-code-violations -o $(OUT)/erc.rpt $(EDA)/$(BOARD).kicad_sch $(QUIET) & p2=$$!; \
	$(KICAD) pcb drc --severity-all --exit-code-violations -o $(OUT)/drc.rpt $(EDA)/$(BOARD).kicad_pcb $(QUIET) & p3=$$!; \
	($(KIPY) tools/fab.py $(BOARD) $(FILTER)) & p4=$$!; \
	wait $$p1 && wait $$p2 && wait $$p3 && wait $$p4
	@$(MAKE) --no-print-directory enclosure collide BOARD=$(BOARD) ENCLOSURE_FLAGS=--no-views

reproduce: ## Rebuild the board from its sources in a copy, compare it with the committed one through pcbnew (not throwaway: Freerouting differs every run)
	@$(KIPY) tools/reproduce.py $(BOARD) $(FILTER)

verify-changes: ## Run only the checks affected by changes on the current branch and working tree (plus private-data check)
	@python3 tools/verify-changes.py

selftest: ## Prove the checks can fail (runs all negative checks in parallel in isolated directories)
	@python3 tools/selftest.py --pcb "$(PCB)"

clean: ## Remove generated outputs
	rm -rf build
