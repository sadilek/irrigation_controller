# Controller firmware: ESPHome configurations and the valve supervisor component. Use the targets of
# the Makefile in the repository root (`make help` there); this file holds the rules.
# Documentation: docs/controller-firmware.md

OUT ?= ../../build/controller/firmware
CXX ?= c++
# ESPHome, pinned. uvx fetches it once into uv's cache; the ESP32 toolchains go to ~/.platformio.
ESPHOME ?= uvx --from esphome==2026.11.2 esphome
CONFIG ?= controller
DEVICE ?=

CORE := components/valve_supervisor/supervisor.cpp components/valve_supervisor/supervisor.h
NODE := ../valve-node/core/valve_node.cpp ../valve-node/core/valve_node.h
HOST_FLAGS := -std=c++17 -O1 -Wall -Wextra -Werror -Icomponents/valve_supervisor -I../valve-node/core
SOURCES := test/test_supervisor.cpp components/valve_supervisor/supervisor.cpp ../valve-node/core/valve_node.cpp

.PHONY: test bench compile upload
test: $(OUT)/test-supervisor
	$(OUT)/test-supervisor

bench: $(OUT)/bench

$(OUT)/bench: bench/bench.cpp components/valve_supervisor/supervisor.cpp ../valve-node/core/valve_node.cpp test/bus_sim.h $(CORE) $(NODE)
	@mkdir -p $(OUT)
	$(CXX) $(HOST_FLAGS) -Itest -o $@ bench/bench.cpp components/valve_supervisor/supervisor.cpp ../valve-node/core/valve_node.cpp

$(OUT)/test-supervisor: $(SOURCES) test/bus_sim.h $(CORE) $(NODE)
	@mkdir -p $(OUT)
	$(CXX) $(HOST_FLAGS) -o $@ $(SOURCES)

# The supervisor without its check of the other valves. `make selftest` expects the tests to fail.
$(OUT)/test-supervisor-selftest: $(SOURCES) test/bus_sim.h $(CORE) $(NODE)
	@mkdir -p $(OUT)
	$(CXX) $(HOST_FLAGS) -DVALVE_SUPERVISOR_IGNORE_OTHER_VALVES -o $@ $(SOURCES)

# Both configurations, built in a copy of this directory with secrets.yaml, or the example if there
# is none, so that a check needs no secrets.
compile:
	@mkdir -p $(OUT)/esphome
	rsync -a --delete --exclude .esphome --exclude secrets.yaml --exclude test --exclude bench ./ $(OUT)/esphome/
	@if [ -f secrets.yaml ]; then cp secrets.yaml $(OUT)/esphome/; else cp secrets.example.yaml $(OUT)/esphome/secrets.yaml; fi
	cd $(OUT)/esphome && $(ESPHOME) compile controller.yaml && $(ESPHOME) compile devboard.yaml
	@echo "Firmware: $(OUT)/esphome/.esphome/build/garten-bewaesserung/.pioenvs/garten-bewaesserung/firmware.factory.bin (last built)"

# Build and flash one configuration. The first time over USB, then over Wi-Fi. Needs secrets.yaml.
upload:
	@test -f secrets.yaml || { echo "secrets.yaml missing: copy secrets.example.yaml and fill it in"; exit 2; }
	$(ESPHOME) run $(CONFIG).yaml $(if $(DEVICE),--device $(DEVICE),)
