// Tests of the controller's valve supervisor against simulated valve nodes that run the nodes'
// own firmware core (bus_sim.h). Each test is a scene from docs/controller-spec.md, "Behaviour".

#include <stdio.h>
#include <string.h>

#include <functional>

#include "bus_sim.h"

static int failures;
#define CHECK(condition) \
  do { \
    if (!(condition)) { \
      printf("    %s:%d: %s\n", __FILE__, __LINE__, #condition); \
      failures++; \
    } \
  } while (0)

using sim::Bus;
using irrigation::NO_VALVE;
using irrigation::Settings;
using irrigation::State;

namespace {

enum { V1, V21, V22, V3, V41, V42 };

bool contains(const char* text, const char* part) { return strstr(text, part) != nullptr; }

// A controller that started and has made everything safe.
void start(Bus& bus) {
  bus.add_garden();
  bus.begin();
  bus.run_ms(3000);
}

// Opens a valve and waits until its node confirmed it and its monitor shows it open.
long open(Bus& bus, uint8_t valve) {
  bus.supervisor.request(valve, true);
  return bus.run_until([&] { return bus.supervisor.state() == State::OPEN && bus.supervisor.open_valve() == valve; }, 5000);
}

// Whether the controller told a node to open an output, counted from frame index `from`.
bool open_command_sent(const Bus& bus, uint8_t address, size_t from) {
  for (size_t i = from; i < bus.frames.size(); i++) {
    const sim::Frame& f = bus.frames[i];
    if (f.from_controller && f.bytes[0] == address && f.bytes[1] == 6 && f.bytes[4] == 0xFF && f.bytes[5] == 0xFF) {
      return true;
    }
  }
  return false;
}

void test_start_closes_what_is_open() {
  Bus bus;
  bus.add_garden();
  bus.force_open(2, 1);
  bus.run_ms(10);
  CHECK(bus.node(2)->core.driven(0));
  bus.begin();
  CHECK(!bus.supervisor.relay());
  long ms = bus.run_until([&] { return !bus.node(2)->core.driven(0); }, 2000);
  CHECK(ms >= 0 && ms < 500);
  bus.run_ms(1000);
  CHECK(bus.supervisor.state() == State::IDLE);
  for (uint8_t i = 0; i < 4; i++) CHECK(bus.supervisor.node_online(i));
  CHECK(bus.collisions == 0);
}

void test_open_and_close() {
  Bus bus;
  start(bus);
  CHECK(!bus.supervisor.relay());
  long ms = open(bus, V3);
  CHECK(ms >= 0 && ms < 2000);
  CHECK(bus.supervisor.relay());
  CHECK(bus.watering(3, 1));
  CHECK(bus.supervisor.valve_on(V3));
  CHECK(!strcmp(bus.supervisor.fault(), "OK"));
  bus.run_ms(10000);
  CHECK(bus.watering(3, 1));
  CHECK(bus.max_watering == 1);

  bus.supervisor.request(V3, false);
  CHECK(!bus.supervisor.valve_on(V3));
  ms = bus.run_until([&] { return !bus.watering(3, 1); }, 1000);
  CHECK(ms >= 0 && ms < 300);
  CHECK(bus.supervisor.relay());  // the relay opens a second after the node confirmed
  ms = bus.run_until([&] { return !bus.supervisor.relay(); }, 3000);
  CHECK(ms >= 700 && ms <= 1200);
  CHECK(bus.supervisor.state() == State::IDLE);
  CHECK(bus.collisions == 0);
}

void test_opening_one_closes_the_other() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.supervisor.request(V41, true);
  CHECK(!bus.supervisor.valve_on(V1));
  CHECK(bus.supervisor.valve_on(V41));
  long ms = bus.run_until([&] { return bus.watering(4, 1); }, 5000);
  CHECK(ms >= 0 && ms < 2500);
  CHECK(!bus.watering(1, 1));
  CHECK(bus.max_watering == 1);
  CHECK(bus.max_driven == 1);
  CHECK(bus.supervisor.relay());
  // The same on the same node: valve 4.2 after 4.1.
  bus.supervisor.request(V42, true);
  CHECK(bus.run_until([&] { return bus.watering(4, 2); }, 5000) >= 0);
  CHECK(!bus.watering(4, 1));
  CHECK(bus.max_watering == 1);
  CHECK(bus.max_driven == 1);
  CHECK(bus.collisions == 0);
}

void test_shorted_triac_blocks_opening() {
  Bus bus;
  start(bus);
  bus.node(3)->shorted_triac[0] = true;
  bus.supervisor.request(V1, true);
  bus.run_ms(5000);
  CHECK(!bus.supervisor.relay());
  CHECK(!bus.watering(1, 1));
  CHECK(!bus.supervisor.valve_on(V1));
  CHECK(contains(bus.supervisor.fault(), "Valve 3"));
  CHECK(contains(bus.supervisor.fault(), "no voltage across the closed valve"));
  // Valve 3 got 24 VAC only during the check: about a second.
  CHECK(bus.node(3)->watering_us[0] < 1500000);
  printf("      shorted valve 3 watered for %.2f s during the check\n", bus.node(3)->watering_us[0] / 1e6);
}

void test_triac_that_fails_while_watering() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V21) >= 0);
  bus.run_ms(3000);
  bus.node(4)->shorted_triac[1] = true;
  long ms = bus.run_until([&] { return !bus.supervisor.relay(); }, 10000);
  CHECK(ms >= 0 && ms <= 3200);
  printf("      relay opened %ld ms after the triac failed\n", ms);
  CHECK(!bus.supervisor.valve_on(V21));
  CHECK(contains(bus.supervisor.fault(), "Valve 4.2"));
  bus.run_ms(1000);
  CHECK(!bus.node(2)->core.driven(0));  // told to close as well
  CHECK(bus.watering_count() == 0);
}

void test_open_wire_blocks_opening() {
  Bus bus;
  start(bus);
  bus.node(2)->open_wire[1] = true;
  bus.supervisor.request(V1, true);
  bus.run_ms(5000);
  CHECK(!bus.watering(1, 1));
  CHECK(!bus.supervisor.relay());
  CHECK(contains(bus.supervisor.fault(), "Valve 2.2"));
}

void test_out_of_service_is_not_checked() {
  Bus bus;
  start(bus);
  bus.node(2)->open_wire[1] = true;
  bus.supervisor.set_in_service(V22, false);
  CHECK(open(bus, V1) >= 0);
  bus.run_ms(10000);
  CHECK(bus.watering(1, 1));
  CHECK(!strcmp(bus.supervisor.fault(), "OK"));
  // A valve out of service cannot be opened.
  bus.supervisor.request(V22, true);
  CHECK(!bus.supervisor.valve_on(V22));
  CHECK(contains(bus.supervisor.fault(), "out of service"));
  CHECK(bus.supervisor.valve_on(V1));
}

void test_silent_node_blocks_opening_and_is_left_alone() {
  Bus bus;
  start(bus);
  bus.node(3)->mute = true;
  // Idle polls find it silent within one poll interval.
  CHECK(bus.run_until([&] { return !bus.supervisor.node_online(2); }, 7000) >= 0);
  size_t from = bus.frames.size();
  bus.supervisor.request(V1, true);
  bus.run_ms(3000);
  CHECK(!bus.watering(1, 1));
  CHECK(!bus.supervisor.relay());
  CHECK(contains(bus.supervisor.fault(), "node 3"));
  // Not asked for 70 s, then once a minute.
  bus.run_ms(60000);
  CHECK(bus.requests_to(3, from) == 0);
  bus.run_ms(15000);
  int probes = bus.requests_to(3, from);
  CHECK(probes == 3);  // one probe with its two retries
  bus.run_ms(60000);
  CHECK(bus.requests_to(3, from) == 2 * probes);
  // Back on the bus: found at the next probe, and watering works again.
  bus.node(3)->mute = false;
  CHECK(bus.run_until([&] { return bus.supervisor.node_online(2); }, 61000) >= 0);
  CHECK(open(bus, V1) >= 0);
}

void test_silent_node_while_watering() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.run_ms(2500);
  bus.node(2)->mute = true;
  long ms = bus.run_until([&] { return !bus.supervisor.relay(); }, 10000);
  CHECK(ms >= 0 && ms <= 3200);
  printf("      relay opened %ld ms after node 2 fell silent\n", ms);
  CHECK(contains(bus.supervisor.fault(), "node 2 does not answer"));
  CHECK(!bus.supervisor.valve_on(V1));
  bus.run_ms(1000);
  CHECK(!bus.node(1)->core.driven(0));
}

void test_node_restart_while_watering() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V41) >= 0);
  bus.run_ms(2000);
  bus.restart(4);
  long ms = bus.run_until([&] { return !bus.supervisor.relay(); }, 10000);
  CHECK(ms >= 0 && ms <= 3200);
  CHECK(contains(bus.supervisor.fault(), "Valve 4.1"));
  CHECK(!bus.supervisor.valve_on(V41));
  // Nothing opens again by itself.
  bus.run_ms(20000);
  CHECK(bus.watering_count() == 0);
  CHECK(!bus.supervisor.relay());
}

void test_dead_triac() {
  Bus bus;
  start(bus);
  bus.node(1)->dead_triac[0] = true;
  bus.supervisor.request(V1, true);
  bus.run_ms(4000);
  CHECK(!bus.supervisor.relay());
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(contains(bus.supervisor.fault(), "triac did not fire"));
}

void test_no_24_vac() {
  Bus bus;
  start(bus);
  bus.transformer = false;
  bus.supervisor.request(V1, true);
  bus.run_ms(4000);
  CHECK(!bus.supervisor.relay());
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(!bus.supervisor.valve_on(V1));
  // The monitors of the closed valves read "no voltage" once the relay closed.
  CHECK(contains(bus.supervisor.fault(), "not opened"));
}

void test_24_vac_lost_while_watering() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V3) >= 0);
  bus.run_ms(2000);
  bus.transformer = false;
  long ms = bus.run_until([&] { return !bus.supervisor.relay(); }, 10000);
  CHECK(ms >= 0 && ms <= 3200);
  bus.run_ms(1000);
  CHECK(!bus.node(3)->core.driven(0));
}

void test_welded_relay() {
  Bus bus;
  start(bus);
  bus.welded = true;
  bus.run_ms(2000);
  CHECK(contains(bus.supervisor.fault(), "welded"));
  bus.supervisor.request(V1, true);
  bus.run_ms(5000);
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(!bus.supervisor.valve_on(V1));
  // A node that opens anyway is told to close at its next poll.
  bus.force_open(2, 1);
  CHECK(bus.run_until([&] { return !bus.node(2)->core.driven(0); }, 7000) >= 0);
}

void test_close_not_confirmed() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.node(1)->mute = true;
  bus.supervisor.request(V1, false);
  long ms = bus.run_until([&] { return !bus.supervisor.relay(); }, 5000);
  // Three attempts of 200 ms each before it gives up, and never more than 2 s.
  CHECK(ms >= 600 && ms <= 2100);
  CHECK(contains(bus.supervisor.fault(), "did not confirm"));
}

void test_run_time_limit() {
  Settings settings;
  settings.run_time_limit_ms = 30000;
  Bus bus(settings);
  start(bus);
  CHECK(open(bus, V22) >= 0);
  long ms = bus.run_until([&] { return !bus.watering(2, 2); }, 40000);
  CHECK(ms >= 29000 && ms <= 31000);
  CHECK(contains(bus.supervisor.fault(), "run-time limit"));
  CHECK(!bus.supervisor.valve_on(V22));
}

void test_lost_home_assistant() {
  {
    // Default: the valve runs on.
    Bus bus;
    start(bus);
    CHECK(open(bus, V1) >= 0);
    bus.api_connected = false;
    bus.run_ms(120000);
    CHECK(bus.watering(1, 1));
  }
  {
    Settings settings;
    settings.api_loss_close_ms = 60000;
    Bus bus(settings);
    start(bus);
    CHECK(open(bus, V1) >= 0);
    bus.api_connected = false;
    long ms = bus.run_until([&] { return !bus.watering(1, 1); }, 70000);
    CHECK(ms >= 59000 && ms <= 61000);
    CHECK(contains(bus.supervisor.fault(), "Home Assistant"));
  }
}

void test_bus_voltage_lost() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.bus_voltage_ok = false;
  bus.run_ms(100);
  CHECK(!bus.supervisor.relay());
  CHECK(contains(bus.supervisor.fault(), "12 V"));
  bus.supervisor.request(V1, true);
  bus.run_ms(3000);
  CHECK(!bus.supervisor.valve_on(V1));
}

void test_request_withdrawn_before_opening() {
  Bus bus;
  start(bus);
  bus.supervisor.request(V1, true);
  CHECK(bus.run_until([&] { return bus.supervisor.relay(); }, 2000) >= 0);
  bus.supervisor.request(V1, false);
  bus.run_ms(2000);
  CHECK(!bus.supervisor.relay());
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(bus.max_watering == 0);
}

void test_bus_timing() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.run_ms(5000);
  bus.node(3)->mute = true;
  bus.run_ms(5000);
  // Gaps between the end of one frame and the start of the controller's next one.
  uint64_t min_gap = ~0ull;
  uint64_t max_wait = 0;
  for (size_t i = 1; i < bus.frames.size(); i++) {
    const sim::Frame& f = bus.frames[i];
    if (!f.from_controller) continue;
    uint64_t gap = f.start_us - bus.frames[i - 1].end_us;
    if (gap < min_gap) min_gap = gap;
    if (bus.frames[i - 1].from_controller && gap > max_wait) max_wait = gap;  // a request without answer
  }
  CHECK(min_gap >= 20000);
  CHECK(max_wait >= 220000 && max_wait < 230000);  // 200 ms for the answer, 20 ms pause
  printf("      shortest pause before a request %.1f ms, from a request without answer to the next %.1f ms\n", min_gap / 1e3,
         max_wait / 1e3);
  // While watering, every supervised node is read about once a second.
  Bus fresh;
  start(fresh);
  CHECK(open(fresh, V1) >= 0);
  size_t from = fresh.frames.size();
  fresh.run_ms(10000);
  for (uint8_t address = 1; address <= 4; address++) {
    int n = fresh.requests_to(address, from);
    CHECK(n >= 9 && n <= 11);
  }
  CHECK(fresh.collisions == 0);
}

void test_dev_board_without_relay() {
  Settings settings;
  settings.relay = false;
  settings.ac_sense = false;
  Bus bus(settings);
  start(bus);
  CHECK(open(bus, V1) >= 0);
  CHECK(bus.watering(1, 1));
  bus.supervisor.request(V3, true);
  CHECK(bus.run_until([&] { return bus.watering(3, 1); }, 5000) >= 0);
  CHECK(bus.max_watering == 1);
  bus.supervisor.request(V3, false);
  CHECK(bus.run_until([&] { return !bus.watering(3, 1); }, 2000) >= 0);
  // A shorted triac is seen before a valve opens, and the request is refused.
  bus.node(2)->shorted_triac[0] = true;
  bus.run_ms(1000);
  bus.supervisor.request(V1, true);
  bus.run_ms(3000);
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(contains(bus.supervisor.fault(), "Valve 2.1"));
}

void test_only_one_node_present() {
  // The trial on the dev board: node 1 alone, the other valves taken out of service.
  Settings settings;
  settings.relay = false;
  settings.ac_sense = false;
  Bus bus(settings);
  bus.add_garden();
  bus.nodes.erase(bus.nodes.begin() + 1, bus.nodes.end());
  bus.begin();
  bus.run_ms(3000);
  bus.supervisor.request(V1, true);
  bus.run_ms(3000);
  CHECK(!bus.watering(1, 1));
  CHECK(contains(bus.supervisor.fault(), "fell silent"));
  for (uint8_t v = V21; v <= V42; v++) bus.supervisor.set_in_service(v, false);
  // Nodes that did not answer at the start may hold a command from before: 70 s wait.
  bus.supervisor.request(V1, true);
  bus.run_ms(3000);
  CHECK(!bus.watering(1, 1));
  bus.run_ms(65000);
  CHECK(open(bus, V1) >= 0);
  bus.run_ms(90000);
  CHECK(bus.watering(1, 1));
}

void test_withdrawn_while_opening() {
  // Withdrawn at every moment of the opening sequence: never a second valve, and nothing stays
  // open.
  for (uint32_t delay = 0; delay <= 1600; delay += 20) {
    Bus bus;
    start(bus);
    bus.supervisor.request(V1, true);
    bus.run_ms(delay);
    uint64_t before = bus.node(1)->driven_us[0];
    bus.supervisor.request(V1, false);
    bus.run_ms(4000);
    // A command to open that reached the node is followed by one to close at once, not after the
    // check of the open valve.
    double open_ms = (bus.node(1)->driven_us[0] - before) / 1e3;
    if (bus.node(1)->core.driven(0) || bus.supervisor.relay() || bus.max_driven > 1 || open_ms > 100) {
      printf("      withdrawn after %u ms: driven %d, relay %d, still open for %.0f ms\n", (unsigned)delay,
             bus.node(1)->core.driven(0), bus.supervisor.relay(), open_ms);
      CHECK(false);
      break;
    }
  }
}

void test_replaced_while_opening() {
  for (uint32_t delay = 0; delay <= 1600; delay += 20) {
    Bus bus;
    start(bus);
    bus.supervisor.request(V1, true);
    bus.run_ms(delay);
    bus.supervisor.request(V41, true);
    bus.run_ms(5000);
    bool ok = !bus.node(1)->core.driven(0) && bus.node(4)->core.driven(0) && bus.max_driven <= 1;
    if (!ok) {
      printf("      replaced after %u ms: node 1 %d, node 4 %d, most open at once %d\n", (unsigned)delay,
             bus.node(1)->core.driven(0), bus.node(4)->core.driven(0), bus.max_driven);
      CHECK(false);
      break;
    }
  }
}

void test_node_that_hears_but_is_not_heard() {
  // Valve 1 open. Node 1 keeps hearing, but its answers are lost: the relay opens, and node 1 still
  // holds its command until its own 60 s run out. Taking valve 1 out of service and opening
  // valve 3 in that time must not close the relay.
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.node(1)->answers_lost = true;
  CHECK(bus.run_until([&] { return !bus.supervisor.relay(); }, 5000) >= 0);
  CHECK(bus.node(1)->core.driven(0));
  bus.supervisor.set_in_service(V1, false);
  bus.supervisor.request(V3, true);
  bus.run_ms(3000);
  CHECK(!bus.supervisor.relay());
  CHECK(!bus.node(3)->core.driven(0));
  CHECK(contains(bus.supervisor.fault(), "node 1 fell silent"));
  // After its bus-loss timeout node 1 has closed, and valve 3 opens.
  bus.run_ms(70000);
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(open(bus, V3) >= 0);
  CHECK(bus.max_driven == 1);
}

void test_back_in_service_during_the_check() {
  Bus bus;
  start(bus);
  bus.supervisor.set_in_service(V3, false);
  bus.node(3)->shorted_triac[0] = true;
  bus.supervisor.request(V1, true);
  CHECK(bus.run_until([&] { return bus.supervisor.state() == State::POSTCHECK; }, 3000) >= 0);
  bus.supervisor.set_in_service(V3, true);
  bus.run_ms(4000);
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(contains(bus.supervisor.fault(), "Valve 3"));
}

void test_24_vac_check_with_one_supervised_output() {
  // Only valve 1 is supervised, so only the controller's own 24 VAC sense can see the transformer.
  Bus bus;
  start(bus);
  for (uint8_t v = V21; v <= V42; v++) bus.supervisor.set_in_service(v, false);
  bus.transformer = false;
  bus.supervisor.request(V1, true);
  bus.run_ms(4000);
  CHECK(!bus.supervisor.relay());
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(contains(bus.supervisor.fault(), "no 24 VAC"));
  // Lost while watering.
  bus.transformer = true;
  CHECK(open(bus, V1) >= 0);
  bus.run_ms(2000);
  bus.transformer = false;
  long ms = bus.run_until([&] { return !bus.supervisor.relay(); }, 5000);
  CHECK(ms >= 0 && ms <= 3200);
}

void test_fault_on_another_node_while_opening() {
  // A triac shorts while the open valve is being confirmed: the relay opens within 3 s of the last
  // complete check, not 3 s after the valve opened.
  Bus bus;
  start(bus);
  bus.supervisor.request(V1, true);
  CHECK(bus.run_until([&] { return bus.supervisor.state() == State::OPENING; }, 3000) >= 0);
  long check_done = (long)bus.ms();
  bus.node(4)->shorted_triac[0] = true;
  bus.node(1)->answers_lost = true;  // the confirmation takes all its retries
  bus.run_ms(300);
  bus.node(1)->answers_lost = false;
  CHECK(bus.run_until([&] { return !bus.supervisor.relay(); }, 6000) >= 0);
  long after = (long)bus.ms() - check_done;
  CHECK(after <= 3100);
  printf("      relay opened %ld ms after the last complete check\n", after);
}

void test_corrupted_answers() {
  // Every second answer of node 2 arrives damaged: retries carry it, nothing is reported.
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  for (int i = 0; i < 20; i++) {
    bus.node(2)->corrupt = !bus.node(2)->corrupt;
    bus.run_ms(500);
  }
  bus.node(2)->corrupt = false;
  CHECK(bus.watering(1, 1));
  CHECK(!strcmp(bus.supervisor.fault(), "OK"));
  // Always damaged: node 2 counts as silent and the relay opens.
  bus.node(2)->corrupt = true;
  CHECK(bus.run_until([&] { return !bus.supervisor.relay(); }, 5000) >= 0);
}

void test_bus_voltage_low_before_the_relay() {
  Bus bus;
  start(bus);
  bus.bus_voltage_ok = false;
  bus.supervisor.request(V1, true);
  bool relay_closed = false;
  for (int i = 0; i < 3000; i++) {
    bus.run_ms(1);
    relay_closed |= bus.supervisor.relay();
  }
  CHECK(!relay_closed);
  CHECK(contains(bus.supervisor.fault(), "12 V"));
}

void test_stop_for_an_update() {
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.supervisor.stop("update");
  CHECK(!bus.supervisor.relay());
  CHECK(!bus.supervisor.valve_on(V1));
  bus.run_ms(1000);
  CHECK(!bus.node(1)->core.driven(0));
}

void test_clock_wraps() {
  // The millisecond clock wraps after 49.7 days: start 20 s before, water across it.
  Bus bus;
  bus.now_us = (uint64_t)(UINT32_MAX - 20000u) * 1000u;
  start(bus);
  CHECK(open(bus, V22) >= 0);
  bus.run_ms(40000);
  CHECK(bus.ms() < 100000);  // wrapped
  CHECK(bus.watering(2, 2));
  CHECK(!strcmp(bus.supervisor.fault(), "OK"));
  bus.supervisor.request(V22, false);
  CHECK(bus.run_until([&] { return !bus.supervisor.relay(); }, 3000) >= 0);
  // A silent node's waiting time across the wrap.
  bus.node(3)->mute = true;
  CHECK(bus.run_until([&] { return !bus.supervisor.node_online(2); }, 7000) >= 0);
  size_t from = bus.frames.size();
  bus.run_ms(69000);
  CHECK(bus.requests_to(3, from) == 0);
  bus.run_ms(3000);
  CHECK(bus.requests_to(3, from) == 3);
}

void test_fault_while_switching() {
  // A triac shorts while valve 1 waters, and the valve is closed or replaced at every moment before
  // the deadline: the relay still opens within 3 s of the last correct check, and valve 3 never
  // opens.
  for (int close = 0; close < 2; close++) {
    for (uint32_t delay = 0; delay <= 3000; delay += 100) {
      Bus bus;
      start(bus);
      CHECK(open(bus, V1) >= 0);
      bus.run_ms(2500);
      bus.node(4)->shorted_triac[0] = true;
      long injected = (long)bus.ms();
      bus.run_ms(delay);
      bus.supervisor.request(close ? V1 : V3, !close);
      bus.run_until([&] { return !bus.supervisor.relay(); }, 6000);
      long after = (long)bus.ms() - injected;
      if (after > 3300 || bus.node(3)->driven_us[0] != 0) {
        printf("      %s after %u ms: relay opened %ld ms after the short, valve 3 driven for %.0f ms\n",
               close ? "closed" : "replaced", (unsigned)delay, after, bus.node(3)->driven_us[0] / 1e3);
        CHECK(false);
        return;
      }
    }
  }
}

void test_back_in_service_while_opening() {
  // Back in service after the check and before the command to open went out: the check is done
  // again, and the command never goes out.
  Bus bus;
  start(bus);
  bus.supervisor.set_in_service(V3, false);
  bus.node(3)->shorted_triac[0] = true;
  bus.supervisor.request(V1, true);
  CHECK(bus.run_until([&] { return bus.supervisor.state() == State::OPENING; }, 3000) >= 0);
  size_t from = bus.frames.size();
  bus.supervisor.set_in_service(V3, true);
  bus.run_ms(4000);
  CHECK(!open_command_sent(bus, 1, from));
  CHECK(bus.node(1)->driven_us[0] == 0);
  CHECK(contains(bus.supervisor.fault(), "Valve 3"));
  // Back in service while watering: the round that runs covers it.
  Bus open_bus;
  start(open_bus);
  open_bus.supervisor.set_in_service(V3, false);
  open_bus.node(3)->shorted_triac[0] = true;
  CHECK(open(open_bus, V1) >= 0);
  open_bus.run_ms(1500);
  open_bus.supervisor.set_in_service(V3, true);
  long ms = open_bus.run_until([&] { return !open_bus.supervisor.relay(); }, 5000);
  CHECK(ms >= 0 && ms <= 3100);
  CHECK(contains(open_bus.supervisor.fault(), "Valve 3"));
}

void test_dev_board_switch_from_a_shorted_valve() {
  // Without a relay, a node reports a shorted triac only a monitor window after its output closed.
  // The next valve must not open on the reading from before.
  Settings settings;
  settings.relay = false;
  settings.ac_sense = false;
  for (int replace = 0; replace < 2; replace++) {
    Bus bus(settings);
    start(bus);
    CHECK(open(bus, V1) >= 0);
    bus.run_ms(2000);
    bus.node(1)->shorted_triac[0] = true;  // unseen while the output is driven
    if (replace) {
      bus.supervisor.request(V3, true);
    } else {
      bus.supervisor.request(V1, false);
      CHECK(bus.run_until([&] { return bus.supervisor.state() == State::IDLE; }, 3000) >= 0);
      bus.supervisor.request(V3, true);
    }
    bus.run_ms(5000);
    CHECK(bus.node(3)->driven_us[0] == 0);
    CHECK(contains(bus.supervisor.fault(), "Valve 1"));
  }
}

void test_silent_node_blocks_switching() {
  // Node 3 holds only a valve out of service and falls silent while valve 1 waters. Watering goes
  // on, but no other valve opens within the 70 s, also not by switching.
  Bus bus;
  start(bus);
  bus.supervisor.set_in_service(V3, false);
  CHECK(open(bus, V1) >= 0);
  bus.node(3)->mute = true;
  CHECK(bus.run_until([&] { return !bus.supervisor.node_online(2); }, 5000) >= 0);
  bus.run_ms(2000);
  CHECK(bus.watering(1, 1));
  bus.supervisor.request(V41, true);
  bus.run_ms(3000);
  CHECK(bus.node(4)->driven_us[0] == 0);
  CHECK(!bus.node(1)->core.driven(0));
  CHECK(!bus.supervisor.relay());
  CHECK(contains(bus.supervisor.fault(), "node 3 fell silent"));
}

void test_main_loop_stalls() {
  // The main loop stops for longer than a deadline while the node's confirmation to close comes
  // in. When it runs again, the deadline counts first: the relay opens at once, and the late
  // answer does not keep it closed for the second of a normal release.
  Bus bus;
  start(bus);
  CHECK(open(bus, V1) >= 0);
  bus.run_ms(1500);
  bus.supervisor.request(V1, false);
  CHECK(bus.run_until([&] {
          const sim::Frame& f = bus.frames.back();
          return f.from_controller && f.bytes[0] == 1 && f.bytes[1] == 6 && f.bytes[4] == 0;
        }, 2000) >= 0);
  bus.run_ms(10);  // the frame is out (8 bytes, 8.3 ms); the answer is on its way
  bus.stalled_until_us = bus.now_us + 2500000;
  bus.run_ms(2500);
  bus.run_ms(1);
  CHECK(!bus.supervisor.relay());
  CHECK(bus.supervisor.state() == State::MAKE_SAFE);
}

}  // namespace

int main() {
  struct {
    const char* name;
    void (*run)();
  } tests[] = {
      {"start_closes_what_is_open", test_start_closes_what_is_open},
      {"open_and_close", test_open_and_close},
      {"opening_one_closes_the_other", test_opening_one_closes_the_other},
      {"shorted_triac_blocks_opening", test_shorted_triac_blocks_opening},
      {"triac_that_fails_while_watering", test_triac_that_fails_while_watering},
      {"open_wire_blocks_opening", test_open_wire_blocks_opening},
      {"out_of_service_is_not_checked", test_out_of_service_is_not_checked},
      {"silent_node_blocks_opening_and_is_left_alone", test_silent_node_blocks_opening_and_is_left_alone},
      {"silent_node_while_watering", test_silent_node_while_watering},
      {"node_restart_while_watering", test_node_restart_while_watering},
      {"dead_triac", test_dead_triac},
      {"no_24_vac", test_no_24_vac},
      {"24_vac_lost_while_watering", test_24_vac_lost_while_watering},
      {"welded_relay", test_welded_relay},
      {"close_not_confirmed", test_close_not_confirmed},
      {"run_time_limit", test_run_time_limit},
      {"lost_home_assistant", test_lost_home_assistant},
      {"bus_voltage_lost", test_bus_voltage_lost},
      {"request_withdrawn_before_opening", test_request_withdrawn_before_opening},
      {"bus_timing", test_bus_timing},
      {"dev_board_without_relay", test_dev_board_without_relay},
      {"only_one_node_present", test_only_one_node_present},
      {"withdrawn_while_opening", test_withdrawn_while_opening},
      {"replaced_while_opening", test_replaced_while_opening},
      {"node_that_hears_but_is_not_heard", test_node_that_hears_but_is_not_heard},
      {"back_in_service_during_the_check", test_back_in_service_during_the_check},
      {"24_vac_check_with_one_supervised_output", test_24_vac_check_with_one_supervised_output},
      {"fault_on_another_node_while_opening", test_fault_on_another_node_while_opening},
      {"fault_while_switching", test_fault_while_switching},
      {"back_in_service_while_opening", test_back_in_service_while_opening},
      {"dev_board_switch_from_a_shorted_valve", test_dev_board_switch_from_a_shorted_valve},
      {"silent_node_blocks_switching", test_silent_node_blocks_switching},
      {"main_loop_stalls", test_main_loop_stalls},
      {"corrupted_answers", test_corrupted_answers},
      {"bus_voltage_low_before_the_relay", test_bus_voltage_low_before_the_relay},
      {"stop_for_an_update", test_stop_for_an_update},
      {"clock_wraps", test_clock_wraps},
  };
  int failed = 0;
  for (const auto& test : tests) {
    int before = failures;
    test.run();
    bool ok = failures == before;
    printf("%s  %s\n", ok ? "ok  " : "FAIL", test.name);
    if (!ok) failed++;
  }
  int count = (int)(sizeof(tests) / sizeof(tests[0]));
  printf("%d of %d supervisor tests passed\n", count - failed, count);
  return failed ? 1 : 0;
}
