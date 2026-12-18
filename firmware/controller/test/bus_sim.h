// The controller's supervisor and simulated valve nodes on one simulated cable, in one process,
// with a clock the caller controls.
//
// The nodes run the valve node's own firmware core (firmware/valve-node/core/), so the supervisor
// is tested against the code that runs on the nodes, byte for byte and with real frame timing at
// 9600 baud. Relay, transformer and the solenoids are modelled as levels: 24 VAC is on the cable
// while the transformer is on and the relay closed (or its contacts welded); a valve waters while
// 24 VAC is on the cable and its triac conducts.
#pragma once

#include <stdint.h>
#include <string.h>

#include <deque>
#include <utility>
#include <vector>

#include "supervisor.h"
#include "valve_node.h"

namespace sim {

using irrigation::Settings;
using irrigation::Supervisor;

const uint32_t BYTE_US = 1042;  // 10 bits at 9600 baud
const uint32_t STEP_US = 250;

struct Node {
  valve_node::ValveNode core;
  uint8_t address = 0;
  bool mute = false;          // cut off: hears nothing, says nothing
  bool answers_lost = false;  // hears everything, its answers never arrive
  bool corrupt = false;       // every answer arrives with one byte wrong
  bool open_wire[2] = {false, false};
  bool dead_triac[2] = {false, false};     // never conducts
  bool shorted_triac[2] = {false, false};  // always conducts
  bool watering[2] = {false, false};
  uint64_t watering_us[2] = {0, 0};        // total time this output watered
  uint64_t driven_us[2] = {0, 0};          // total time this output was commanded open
};

struct Frame {
  uint64_t start_us;  // first bit on the line
  uint64_t end_us;    // last bit on the line
  bool from_controller;
  std::vector<uint8_t> bytes;
};

class Bus {
 public:
  explicit Bus(const Settings& settings = Settings()) : supervisor(settings), settings_(settings) {}

  Supervisor supervisor;
  std::vector<Node> nodes;
  bool transformer = true;  // 24 VAC at the controller's input
  bool welded = false;      // relay contacts welded shut
  bool bus_voltage_ok = true;
  bool api_connected = true;
  uint64_t now_us = 0;
  uint64_t stalled_until_us = 0;  // the controller's main loop does not run before this (a blocking call)
  std::vector<Frame> frames;  // everything that went over the line
  int max_watering = 0;       // most outputs that watered at the same time
  int max_driven = 0;         // most outputs commanded open at the same time, on all nodes

  // The installation of today: nodes 1 to 4, six valves.
  void add_garden() {
    const struct { const char* name; uint8_t address; uint8_t output; } valves[] = {
        {"Valve 1", 1, 1}, {"Valve 2.1", 2, 1}, {"Valve 2.2", 2, 2},
        {"Valve 3", 3, 1}, {"Valve 4.1", 4, 1}, {"Valve 4.2", 4, 2},
    };
    for (const auto& v : valves) supervisor.add_valve(v.name, v.address, v.output);
    for (uint8_t address = 1; address <= 4; address++) add_node(address);
    // The two single-valve nodes have nothing on output 2.
    node(1)->open_wire[1] = true;
    node(3)->open_wire[1] = true;
  }

  Node& add_node(uint8_t address) {
    nodes.emplace_back();
    Node& n = nodes.back();
    n.address = address;
    n.core.begin(address, 0x01, ms());
    return n;
  }

  Node* node(uint8_t address) {
    for (auto& n : nodes) {
      if (n.address == address) return &n;
    }
    return nullptr;
  }

  void begin() { supervisor.begin(ms()); }

  uint32_t ms() const { return (uint32_t)(now_us / 1000); }

  bool ac_on_cable() const {
    if (!settings_.relay) return transformer;
    return transformer && (supervisor.relay() || welded);
  }

  // A node restarts, as after a brown-out: both valves closed.
  void restart(uint8_t address) { node(address)->core.begin(address, 0x02, ms()); }

  // Opens an output by writing to the node directly, as a controller that restarted would find it.
  // The node's answer goes nowhere.
  void force_open(uint8_t address, uint8_t output) {
    uint8_t frame[8] = {address, 6, 0, (uint8_t)(output == 1 ? 0 : 2), 0xFF, 0xFF, 0, 0};
    uint16_t crc = valve_node::crc16(frame, 6);
    frame[6] = (uint8_t)crc;
    frame[7] = (uint8_t)(crc >> 8);
    Node* n = node(address);
    for (uint8_t b : frame) n->core.receive(b, (uint32_t)now_us);
    forced_ = n;
  }

  int watering_count() const {
    int count = 0;
    for (const auto& n : nodes) count += n.watering[0] + n.watering[1];
    return count;
  }

  bool watering(uint8_t address, uint8_t output) { return node(address)->watering[output - 1]; }

  // Runs the simulation for this long.
  void run_ms(uint32_t milliseconds) {
    uint64_t end = now_us + (uint64_t)milliseconds * 1000;
    while (now_us < end) step();
  }

  // Runs until the condition holds, at most for limit_ms. Returns the time it took, or -1.
  template <typename F>
  long run_until(F condition, uint32_t limit_ms) {
    uint64_t start = now_us;
    uint64_t end = now_us + (uint64_t)limit_ms * 1000;
    while (now_us < end) {
      if (condition()) return (long)((now_us - start) / 1000);
      step();
    }
    return condition() ? (long)limit_ms : -1;
  }

  // Requests the controller sent to a node, counted from frame index `from`.
  int requests_to(uint8_t address, size_t from = 0) const {
    int count = 0;
    for (size_t i = from; i < frames.size(); i++) {
      if (frames[i].from_controller && frames[i].bytes[0] == address) count++;
    }
    return count;
  }

 private:
  void step() {
    now_us += STEP_US;
    const uint32_t now_ms = ms();

    // Bytes reach the other side when their last bit is on the line.
    while (!to_nodes_.empty() && to_nodes_.front().first <= now_us) {
      uint8_t b = to_nodes_.front().second;
      to_nodes_.pop_front();
      for (auto& n : nodes) {
        if (!n.mute) n.core.receive(b, (uint32_t)now_us);
      }
    }
    // While the main loop stalls, answers wait in the UART's buffer.
    const bool running = now_us >= stalled_until_us;
    while (running && !to_controller_.empty() && to_controller_.front().first <= now_us) {
      supervisor.receive(to_controller_.front().second);
      to_controller_.pop_front();
    }
    if (running && sending_ && now_us >= send_end_us_) {
      sending_ = false;
      supervisor.sent(now_ms);
    }

    // Nodes: answers, monitors, water.
    const bool ac = ac_on_cable();
    int watering = 0;
    int driven = 0;
    for (auto& n : nodes) {
      uint8_t length = n.core.poll(now_ms, (uint32_t)now_us);
      if (length && &n == forced_) {
        forced_ = nullptr;
      } else if (length && !n.mute && !n.answers_lost) {
        uint8_t answer[64];
        memcpy(answer, n.core.response(), length);
        if (n.corrupt) answer[length / 2] ^= 0x10;
        transmit(answer, length, false);
      }
      for (uint8_t out = 0; out < 2; out++) {
        bool conducts = (n.core.driven(out) && !n.dead_triac[out]) || n.shorted_triac[out];
        n.core.monitor(out, ac && !n.open_wire[out] && !conducts);
        n.watering[out] = ac && conducts && !n.open_wire[out];
        if (n.core.driven(out)) {
          driven++;
          n.driven_us[out] += STEP_US;
        }
        if (n.watering[out]) {
          n.watering_us[out] += STEP_US;
          watering++;
        }
      }
    }
    if (watering > max_watering) max_watering = watering;
    if (driven > max_driven) max_driven = driven;

    // Controller.
    if (!running) return;
    if (settings_.ac_sense) supervisor.set_ac(ac ? irrigation::Ac::PRESENT : irrigation::Ac::ABSENT);
    supervisor.set_bus_voltage_ok(bus_voltage_ok);
    supervisor.set_api_connected(api_connected);
    uint8_t length = supervisor.tick(now_ms);
    if (length) {
      transmit(supervisor.frame(), length, true);
      sending_ = true;
      send_end_us_ = now_us + (uint64_t)length * BYTE_US;
    }
  }

  void transmit(const uint8_t* bytes, uint8_t length, bool from_controller) {
    Frame frame;
    frame.from_controller = from_controller;
    frame.bytes.assign(bytes, bytes + length);
    if (now_us < line_end_us_) collisions++;
    uint64_t t = now_us;
    auto& queue = from_controller ? to_nodes_ : to_controller_;
    for (uint8_t i = 0; i < length; i++) {
      t += BYTE_US;
      queue.emplace_back(t, bytes[i]);
    }
    frame.start_us = now_us;
    frame.end_us = t;
    line_end_us_ = t;
    frames.push_back(frame);
  }

  Settings settings_;
  Node* forced_ = nullptr;
  std::deque<std::pair<uint64_t, uint8_t>> to_nodes_;
  std::deque<std::pair<uint64_t, uint8_t>> to_controller_;
  bool sending_ = false;
  uint64_t send_end_us_ = 0;
  uint64_t line_end_us_ = 0;

 public:
  int collisions = 0;  // two frames on the line at once
};

}  // namespace sim
