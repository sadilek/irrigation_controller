// Test bench for the controller: the valve supervisor and four simulated valve nodes on one cable
// (test/bus_sim.h), run in real time. Commands come one per line on standard input; ten times a
// second a line of JSON with the whole state goes to standard output. bench.py serves the page.
//
// Commands:
//   open V | close V | service V in|out    valve V: 0 to 5, in the order of irrigation.yaml
//   short A O on|off | wire A O on|off | dead A O on|off
//                                          node A, output O: shorted triac, open wire, dead triac
//   mute A on|off | restart A              node A cut off from the cable, or restarted
//   transformer on|off | weld on|off       24 VAC at the controller; relay contacts welded
//   speed N                                simulated time runs N times faster

#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include <string>

#include "bus_sim.h"

namespace {

uint64_t wall_us() {
  timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return (uint64_t)ts.tv_sec * 1000000u + (uint64_t)ts.tv_nsec / 1000u;
}

const char* state_name(irrigation::State state) {
  using irrigation::State;
  switch (state) {
    case State::MAKE_SAFE: return "making safe";
    case State::IDLE: return "idle";
    case State::PRECHECK: return "check before the relay closes";
    case State::SETTLE: return "relay closed, waiting";
    case State::POSTCHECK: return "check with the relay closed";
    case State::OPENING: return "opening";
    case State::VERIFY: return "checking the open valve";
    case State::OPEN: return "open, checked every second";
    case State::CLOSING: return "closing";
    case State::RELEASE: return "closed, relay opens";
  }
  return "?";
}

std::string escape(const char* text) {
  std::string out;
  for (const char* p = text; *p; p++) {
    if (*p == '"' || *p == '\\') out += '\\';
    out += *p;
  }
  return out;
}

bool flag(const char* word) { return !strcmp(word, "on") || !strcmp(word, "out"); }

void command(sim::Bus& bus, char* line, unsigned& speed) {
  int a, o;
  unsigned n;
  char word[16];
  irrigation::Supervisor& s = bus.supervisor;
  if (sscanf(line, "open %d", &a) == 1) {
    s.request((uint8_t)a, true);
  } else if (sscanf(line, "close %d", &a) == 1) {
    s.request((uint8_t)a, false);
  } else if (sscanf(line, "service %d %15s", &a, word) == 2) {
    s.set_in_service((uint8_t)a, !flag(word));
  } else if (sscanf(line, "short %d %d %15s", &a, &o, word) == 3 && bus.node((uint8_t)a)) {
    bus.node((uint8_t)a)->shorted_triac[o - 1] = flag(word);
  } else if (sscanf(line, "wire %d %d %15s", &a, &o, word) == 3 && bus.node((uint8_t)a)) {
    bus.node((uint8_t)a)->open_wire[o - 1] = flag(word);
  } else if (sscanf(line, "dead %d %d %15s", &a, &o, word) == 3 && bus.node((uint8_t)a)) {
    bus.node((uint8_t)a)->dead_triac[o - 1] = flag(word);
  } else if (sscanf(line, "mute %d %15s", &a, word) == 2 && bus.node((uint8_t)a)) {
    bus.node((uint8_t)a)->mute = flag(word);
  } else if (sscanf(line, "restart %d", &a) == 1 && bus.node((uint8_t)a)) {
    bus.restart((uint8_t)a);
  } else if (sscanf(line, "transformer %15s", word) == 1) {
    bus.transformer = flag(word);
  } else if (sscanf(line, "weld %15s", word) == 1) {
    bus.welded = flag(word);
  } else if (sscanf(line, "speed %u", &n) == 1 && n >= 1) {
    speed = n;
  } else {
    fprintf(stderr, "unknown command: %s\n", line);
  }
}

void report(sim::Bus& bus) {
  irrigation::Supervisor& s = bus.supervisor;
  std::string json = "{";
  char buffer[256];
  snprintf(buffer, sizeof(buffer), "\"t\":%.1f,\"state\":\"%s\",\"relay\":%s,\"ac\":%s,\"transformer\":%s,\"welded\":%s,",
           bus.now_us / 1e6, state_name(s.state()), s.relay() ? "true" : "false", bus.ac_on_cable() ? "true" : "false",
           bus.transformer ? "true" : "false", bus.welded ? "true" : "false");
  json += buffer;
  json += "\"fault\":\"" + escape(s.fault()) + "\",";
  snprintf(buffer, sizeof(buffer), "\"faults\":%u,\"requests\":%u,", (unsigned)s.fault_counter(), (unsigned)s.requests_sent());
  json += buffer;
  json += "\"valves\":[";
  for (uint8_t v = 0; v < s.valve_count(); v++) {
    snprintf(buffer, sizeof(buffer), "%s{\"name\":\"%s\",\"on\":%s,\"in_service\":%s}", v ? "," : "",
             escape(s.valve_name(v)).c_str(), s.valve_on(v) ? "true" : "false", s.in_service(v) ? "true" : "false");
    json += buffer;
  }
  json += "],\"nodes\":[";
  for (size_t i = 0; i < bus.nodes.size(); i++) {
    sim::Node& n = bus.nodes[i];
    uint8_t index = 0xFF;
    for (uint8_t k = 0; k < s.node_count(); k++) {
      if (s.node_address(k) == n.address) index = k;
    }
    bool online = index != 0xFF && s.node_online(index);
    snprintf(buffer, sizeof(buffer), "%s{\"address\":%u,\"online\":%s,\"mute\":%s,\"errors\":%u,\"outputs\":[", i ? "," : "",
             n.address, online ? "true" : "false", n.mute ? "true" : "false", n.core.reg(4));
    json += buffer;
    for (uint8_t o = 0; o < 2; o++) {
      snprintf(buffer, sizeof(buffer),
               "%s{\"driven\":%s,\"watering\":%s,\"monitor\":%u,\"closed_by\":%u,\"short\":%s,\"open_wire\":%s,\"dead\":%s}",
               o ? "," : "", n.core.driven(o) ? "true" : "false", n.watering[o] ? "true" : "false", n.core.reg(5 + o),
               n.core.reg(10 + o), n.shorted_triac[o] ? "true" : "false", n.open_wire[o] ? "true" : "false",
               n.dead_triac[o] ? "true" : "false");
      json += buffer;
    }
    json += "]}";
  }
  json += "]}";
  printf("%s\n", json.c_str());
  fflush(stdout);
}

}  // namespace

int main() {
  sim::Bus bus;
  // The names of irrigation.yaml, in its order.
  const struct { const char* name; uint8_t address; uint8_t output; } valves[] = {
      {"Garten Relais 1", 1, 1}, {"Garten Relais 2.1", 2, 1}, {"Garten Relais 2.2", 2, 2},
      {"Garten Relais 3", 3, 1}, {"Garten Relais 4.1", 4, 1}, {"Garten Relais 4.2", 4, 2},
  };
  for (const auto& v : valves) bus.supervisor.add_valve(v.name, v.address, v.output);
  for (uint8_t address = 1; address <= 4; address++) bus.add_node(address);
  bus.node(1)->open_wire[1] = true;  // single-valve nodes: nothing on output 2
  bus.node(3)->open_wire[1] = true;
  bus.begin();

  unsigned speed = 1;
  uint64_t last = wall_us();
  uint64_t next_report = 0;
  char line[256];
  size_t line_length = 0;
  while (true) {
    pollfd pfd = {STDIN_FILENO, POLLIN, 0};
    if (poll(&pfd, 1, 5) > 0) {
      char chunk[256];
      ssize_t n = read(STDIN_FILENO, chunk, sizeof(chunk));
      if (n <= 0) return 0;  // bench.py went away
      for (ssize_t i = 0; i < n; i++) {
        if (chunk[i] == '\n' || line_length == sizeof(line) - 1) {
          line[line_length] = 0;
          if (line_length) command(bus, line, speed);
          line_length = 0;
        } else {
          line[line_length++] = chunk[i];
        }
      }
    }
    uint64_t now = wall_us();
    uint64_t real_ms = (now - last) / 1000;
    if (real_ms) {
      last += real_ms * 1000;
      bus.run_ms((uint32_t)real_ms * speed);
      if (bus.frames.size() > 1000) bus.frames.clear();  // only the tests look at them
    }
    if (now >= next_report) {
      next_report = now + 100000;
      report(bus);
    }
  }
}
