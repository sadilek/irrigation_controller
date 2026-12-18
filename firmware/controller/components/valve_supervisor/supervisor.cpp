// Valve supervisor. Behaviour: docs/controller-firmware.md.
#include "supervisor.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

namespace irrigation {

namespace {

const uint8_t FN_READ = 3;
const uint8_t FN_WRITE = 6;
const uint8_t FN_WRITE_MULTIPLE = 16;
const uint8_t NO_NODE = 0xFF;

uint16_t bit(uint8_t node) { return (uint16_t)(1u << node); }

}  // namespace

uint16_t crc16(const uint8_t* data, uint8_t length) {
  uint16_t crc = 0xFFFF;
  for (uint8_t i = 0; i < length; i++) {
    crc ^= data[i];
    for (uint8_t b = 0; b < 8; b++) crc = (crc & 1) ? (uint16_t)((crc >> 1) ^ 0xA001) : (uint16_t)(crc >> 1);
  }
  return crc;
}

Supervisor::Supervisor(const Settings& settings) : settings_(settings) {
  memset(nodes_, 0, sizeof(nodes_));
  memset(valves_, 0, sizeof(valves_));
  memset(safe_step_, 0, sizeof(safe_step_));
  memset(&txn_, 0, sizeof(txn_));
  node_count_ = 0;
  valve_count_ = 0;
  started_ = false;
  now_ = 0;
  state_ = State::IDLE;
  state_ms_ = 0;
  timer_ms_ = 0;
  mask_ = 0;
  round_ok_ = false;
  round_running_ = false;
  good_round_ms_ = 0;
  check_from_ms_ = 0;
  watching_ = false;
  recheck_ = false;
  round_start_ms_ = 0;
  problem_[0] = 0;
  want_ = NO_VALVE;
  target_ = NO_VALVE;
  confirmed_ = false;
  opened_ms_ = 0;
  relay_ = false;
  relay_off_ms_ = 0;
  ac_ = settings.ac_sense ? Ac::ABSENT : Ac::UNKNOWN;
  bus_voltage_ok_ = true;
  welded_ = false;
  api_connected_ = true;
  api_lost_ms_ = 0;
  bus_free_ms_ = 0;
  rx_length_ = 0;
  rx_done_ = false;
  rx_ok_ = false;
  requests_sent_ = 0;
  idle_cursor_ = 0;
  idle_read_node_ = NO_NODE;
  strcpy(fault_, "OK");
  fault_counter_ = 0;
}

int Supervisor::add_node(uint8_t address) {
  if (address < 1 || address > 247) return -1;
  for (uint8_t i = 0; i < node_count_; i++) {
    if (nodes_[i].address == address) return i;
  }
  if (node_count_ == MAX_NODES) return -1;
  Node& node = nodes_[node_count_];
  memset(&node, 0, sizeof(node));
  node.address = address;
  return node_count_++;
}

int Supervisor::add_valve(const char* name, uint8_t address, uint8_t output) {
  if (output < 1 || output > NODE_OUTPUTS || valve_count_ == MAX_VALVES) return -1;
  int node = add_node(address);
  if (node < 0) return -1;
  for (uint8_t i = 0; i < valve_count_; i++) {
    if (valves_[i].node == node && valves_[i].output == output - 1) return -1;
  }
  Valve& valve = valves_[valve_count_];
  valve.name = name;
  valve.node = (uint8_t)node;
  valve.output = (uint8_t)(output - 1);
  valve.in_service = true;
  return valve_count_++;
}

void Supervisor::begin(uint32_t now_ms) {
  started_ = true;
  now_ = now_ms;
  relay_ = false;
  relay_off_ms_ = now_ms;
  bus_free_ms_ = now_ms;
  api_lost_ms_ = now_ms;
  make_safe(nullptr);
}

// --- Commands and inputs -----------------------------------------------------------------------

void Supervisor::request(uint8_t valve, bool open) {
  if (valve >= valve_count_) return;
  if (!open) {
    if (want_ == valve) want_ = NO_VALVE;
    return;
  }
  if (!valves_[valve].in_service) {
    set_fault("%s is out of service", valves_[valve].name);
    return;
  }
  want_ = valve;
}

void Supervisor::set_in_service(uint8_t valve, bool in_service) {
  if (valve >= valve_count_) return;
  valves_[valve].in_service = in_service;
  if (!in_service && want_ == valve) want_ = NO_VALVE;
  if (!in_service) return;
  // A node that came back into service is covered by the check that is running, or the check is
  // done again if the command to open has not gone out yet.
  const uint16_t node = bit(valves_[valve].node);
  if (state_ == State::PRECHECK || state_ == State::POSTCHECK || (state_ == State::OPEN && round_running_)) {
    mask_ |= node;
  } else if (state_ == State::OPENING) {
    recheck_ = true;
  }
}

void Supervisor::set_api_connected(bool connected) {
  if (api_connected_ && !connected) api_lost_ms_ = now_;
  api_connected_ = connected;
}

uint8_t Supervisor::open_valve() const {
  if (state_ == State::VERIFY || state_ == State::OPEN || (state_ == State::CLOSING && !confirmed_)) return target_;
  return NO_VALVE;
}

// --- Bus ---------------------------------------------------------------------------------------

void Supervisor::receive(uint8_t byte) {
  if (!txn_.out || txn_.sending) return;
  if (rx_length_ < sizeof(rx_)) rx_[rx_length_++] = byte;
}

void Supervisor::sent(uint32_t now_ms) {
  txn_.sending = false;
  txn_.sent_ms = now_ms;
  rx_length_ = 0;
}

uint8_t Supervisor::tick(uint32_t now_ms) {
  now_ = now_ms;
  if (!started_) return 0;

  // A deadline that ran out is acted on before an answer that came late can move the state on.
  deadlines();

  if (txn_.active && txn_.out && !txn_.sending) {
    parse_response();
    if (rx_done_) {
      if (rx_ok_) {
        finish(true);
      } else {
        attempt_failed();
      }
    } else if (elapsed(txn_.sent_ms, settings_.response_timeout_ms)) {
      attempt_failed();
    }
  }

  step();

  if (!txn_.active) choose_request();
  // One more millisecond, because the clock counts whole milliseconds.
  if (txn_.active && !txn_.out && elapsed(bus_free_ms_, settings_.turnaround_ms + 1)) {
    uint8_t length = build_frame();
    txn_.out = true;
    txn_.sending = true;
    txn_.sent_ms = now_;
    rx_length_ = 0;
    requests_sent_++;
    Node& node = nodes_[txn_.node];
    node.asked = true;
    node.requests++;
    node.request_ms = now_;
    return length;
  }
  return 0;
}

void Supervisor::start(Op op, uint8_t node, uint8_t reg, uint16_t value) {
  txn_.op = op;
  txn_.node = node;
  txn_.reg = reg;
  txn_.value = value;
  txn_.attempt = 0;
  txn_.active = true;
  txn_.out = false;
  txn_.sending = false;
  txn_.discard = false;
}

uint8_t Supervisor::build_frame() {
  uint8_t n = 0;
  tx_[n++] = nodes_[txn_.node].address;
  switch (txn_.op) {
    case Op::READ:
      tx_[n++] = FN_READ;
      tx_[n++] = 0;
      tx_[n++] = 0;
      tx_[n++] = 0;
      tx_[n++] = NODE_REGISTERS;
      break;
    case Op::WRITE:
      tx_[n++] = FN_WRITE;
      tx_[n++] = 0;
      tx_[n++] = txn_.reg;
      tx_[n++] = (uint8_t)(txn_.value >> 8);
      tx_[n++] = (uint8_t)txn_.value;
      break;
    case Op::CLOSE_ALL:
      // Registers 0 to 2 set to 0 in one request: both setpoints. The node ignores the write to
      // register 1, which is read-only.
      tx_[n++] = FN_WRITE_MULTIPLE;
      tx_[n++] = 0;
      tx_[n++] = 0;
      tx_[n++] = 0;
      tx_[n++] = 3;
      tx_[n++] = 6;
      for (uint8_t i = 0; i < 6; i++) tx_[n++] = 0;
      break;
    case Op::NONE:
      break;
  }
  uint16_t crc = crc16(tx_, n);
  tx_[n++] = (uint8_t)crc;
  tx_[n++] = (uint8_t)(crc >> 8);
  return n;
}

void Supervisor::parse_response() {
  rx_done_ = false;
  const uint8_t function = txn_.op == Op::READ ? FN_READ : txn_.op == Op::WRITE ? FN_WRITE : FN_WRITE_MULTIPLE;
  const uint8_t address = nodes_[txn_.node].address;
  const uint8_t expected = txn_.op == Op::READ ? (uint8_t)(5 + 2 * NODE_REGISTERS) : 8;
  while (rx_length_ > 0) {
    bool drop = false;
    if (rx_[0] != address) {
      drop = true;
    } else if (rx_length_ < 2) {
      return;
    } else if (rx_[1] == (function | 0x80)) {
      // An exception: a valid answer, but not the one asked for.
      if (rx_length_ < 5) return;
      if (crc16(rx_, 3) == (uint16_t)(rx_[3] | rx_[4] << 8)) {
        rx_done_ = true;
        rx_ok_ = false;
        return;
      }
      drop = true;
    } else if (rx_[1] != function || (txn_.op == Op::READ && rx_length_ >= 3 && rx_[2] != 2 * NODE_REGISTERS)) {
      drop = true;
    } else if (rx_length_ < expected) {
      return;
    } else if (crc16(rx_, (uint8_t)(expected - 2)) != (uint16_t)(rx_[expected - 2] | rx_[expected - 1] << 8)) {
      drop = true;
    } else {
      bool ok = true;
      if (txn_.op == Op::WRITE) {
        ok = rx_[2] == 0 && rx_[3] == txn_.reg && rx_[4] == (uint8_t)(txn_.value >> 8) && rx_[5] == (uint8_t)txn_.value;
      } else if (txn_.op == Op::CLOSE_ALL) {
        ok = rx_[2] == 0 && rx_[3] == 0 && rx_[4] == 0 && rx_[5] == 3;
      }
      if (ok) {
        rx_done_ = true;
        rx_ok_ = true;
        return;
      }
      drop = true;
    }
    if (drop) {
      // Not the start of the answer: an echo, noise or the tail of an earlier frame.
      memmove(rx_, rx_ + 1, --rx_length_);
    }
  }
}

void Supervisor::attempt_failed() {
  bus_free_ms_ = now_;
  txn_.out = false;
  rx_length_ = 0;
  if (!txn_.discard && txn_.attempt < settings_.retries) {
    txn_.attempt++;
    return;
  }
  finish(false);
}

void Supervisor::finish(bool ok) {
  bus_free_ms_ = now_;
  txn_.active = false;
  txn_.out = false;
  Node& node = nodes_[txn_.node];
  if (ok) {
    node.online = true;
    node.known = true;
    node.silent = false;
    node.recently_silent = false;
    if (txn_.op == Op::READ) {
      for (uint8_t i = 0; i < NODE_REGISTERS; i++) node.regs[i] = (uint16_t)(rx_[3 + 2 * i] << 8 | rx_[4 + 2 * i]);
      node.registers_valid = true;
    }
  } else if (txn_.discard) {
    // Abandoned after one attempt: a single lost answer says nothing about the node.
  } else if (node.silent) {
    // Looked for and still silent: try again in a minute.
    node.wait_from_ms = now_;
    node.wait_ms = settings_.silent_probe_ms;
  } else {
    // Fell silent: leave it alone long enough for its own bus-loss timeout to close its valves.
    node.online = false;
    node.known = true;
    node.silent = true;
    node.recently_silent = true;
    node.silent_ms = now_;
    node.wait_from_ms = now_;
    node.wait_ms = settings_.silent_quiet_ms;
  }
  rx_length_ = 0;
  if (!txn_.discard) handle_result(ok);
}

bool Supervisor::askable(uint8_t node) const {
  const Node& n = nodes_[node];
  if (!n.silent) return true;
  // A silent node is looked for only while the relay is open, and not before its time.
  return !relay_ && elapsed(n.wait_from_ms, n.wait_ms);
}

bool Supervisor::any_recently_silent(uint8_t* address) const {
  for (uint8_t i = 0; i < node_count_; i++) {
    if (nodes_[i].recently_silent) {
      *address = nodes_[i].address;
      return true;
    }
  }
  return false;
}

bool Supervisor::may_open(uint8_t valve, char* text, uint8_t size) const {
  uint8_t silent_address;
  if (any_recently_silent(&silent_address)) {
    // It may have heard the last command and lost only its answer: until its own bus-loss timeout
    // closed its valves, nothing else opens. This holds for nodes out of service too.
    snprintf(text, size, "%s not opened: node %u fell silent less than %u s ago and may still have a valve open",
             valves_[valve].name, silent_address, (unsigned)(settings_.silent_quiet_ms / 1000));
    return false;
  }
  if (welded_) {
    snprintf(text, size, "%s not opened: the relay's contacts may be welded", valves_[valve].name);
    return false;
  }
  if (!bus_voltage_ok_) {
    snprintf(text, size, "%s not opened: 12 V on the bus missing", valves_[valve].name);
    return false;
  }
  return true;
}

// --- Rules -------------------------------------------------------------------------------------

void Supervisor::set_fault(const char* format, ...) {
  va_list args;
  va_start(args, format);
  vsnprintf(fault_, sizeof(fault_), format, args);
  va_end(args);
  fault_counter_++;
}

void Supervisor::relay_off() {
  if (relay_) {
    relay_ = false;
    relay_off_ms_ = now_;
  }
}

void Supervisor::make_safe(const char* reason) {
  if (reason) set_fault("%s", reason);
  relay_off();
  want_ = NO_VALVE;
  target_ = NO_VALVE;
  enter(State::MAKE_SAFE);
}

void Supervisor::refuse(const char* reason) {
  set_fault("%s", reason);
  want_ = NO_VALVE;
  target_ = NO_VALVE;
  relay_off();
  enter(State::IDLE);
}

void Supervisor::enter(State state) {
  // A request belongs to the state that asked for it. One that has not gone out yet, or waits for
  // a retry, is dropped. One on the line is waited for, and its result ignored.
  if (txn_.active) {
    if (txn_.out) {
      txn_.discard = true;
    } else {
      txn_.active = false;
    }
  }
  // The check round counts from the relay closing (or, without a relay, from the start of the
  // sequence), also when it is done again for another valve.
  if (state == State::SETTLE) check_from_ms_ = now_;
  if (state == State::OPENING) watching_ = true;
  if (state == State::IDLE || state == State::MAKE_SAFE) watching_ = false;
  recheck_ = false;
  state_ = state;
  state_ms_ = now_;
  timer_ms_ = now_;
  confirmed_ = false;
  switch (state) {
    case State::MAKE_SAFE:
      mask_ = 0;
      for (uint8_t i = 0; i < node_count_; i++) {
        safe_step_[i] = 0;
        if (askable(i)) mask_ |= bit(i);
      }
      break;
    case State::PRECHECK:
    case State::POSTCHECK:
      mask_ = supervised_mask();
      break;
    case State::VERIFY:
      mask_ = bit(valves_[target_].node);
      break;
    case State::OPEN:
      // The first round starts at once. Its deadline runs from the check before opening, not from
      // here: reading the open valve alone does not count as a complete check.
      round_start_ms_ = now_ - settings_.round_ms;
      round_running_ = false;
      mask_ = 0;
      break;
    case State::IDLE:
      idle_read_node_ = NO_NODE;
      mask_ = 0;
      break;
    default:
      mask_ = 0;
      break;
  }
}

uint16_t Supervisor::supervised_mask() const {
  uint16_t mask = 0;
  for (uint8_t i = 0; i < node_count_; i++) {
    if (node_supervised(i)) mask |= bit(i);
  }
  if (target_ != NO_VALVE) mask |= bit(valves_[target_].node);
  return mask;
}

uint16_t Supervisor::online_mask() const {
  uint16_t mask = 0;
  for (uint8_t i = 0; i < node_count_; i++) {
    if (nodes_[i].online) mask |= bit(i);
  }
  return mask;
}

bool Supervisor::node_supervised(uint8_t node) const {
  for (uint8_t i = 0; i < valve_count_; i++) {
    if (valves_[i].node == node && valves_[i].in_service) return true;
  }
  return false;
}

bool Supervisor::output_supervised(uint8_t node, uint8_t output) const {
  for (uint8_t i = 0; i < valve_count_; i++) {
    if (valves_[i].node == node && valves_[i].output == output && valves_[i].in_service) return true;
  }
  return false;
}

uint8_t Supervisor::valve_at(uint8_t node, uint8_t output) const {
  for (uint8_t i = 0; i < valve_count_; i++) {
    if (valves_[i].node == node && valves_[i].output == output) return i;
  }
  return NO_VALVE;
}

bool Supervisor::node_driven(uint8_t node) const {
  return nodes_[node].regs[REG_STATE1] != 0 || nodes_[node].regs[REG_STATE2] != 0;
}

uint8_t Supervisor::first_in(uint16_t mask) const {
  for (uint8_t i = 0; i < node_count_; i++) {
    if (mask & bit(i)) return i;
  }
  return NO_NODE;
}

const char* Supervisor::monitor_text(uint16_t value) const {
  switch (value) {
    case MONITOR_CLOSED: return "closed";
    case MONITOR_OPEN: return "open";
    case MONITOR_CLOSED_FAULT:
      return "no voltage across the closed valve (shorted triac, open wire, tripped fuse or no 24 VAC)";
    case MONITOR_OPEN_FAULT: return "voltage across the open valve (the triac did not fire)";
  }
  return "unknown monitor value";
}

void Supervisor::describe_output(uint8_t node, uint8_t output, char* text, uint8_t size) const {
  uint8_t valve = valve_at(node, output);
  if (valve != NO_VALVE) {
    snprintf(text, size, "%s", valves_[valve].name);
  } else {
    snprintf(text, size, "Node %u output %u", nodes_[node].address, output + 1);
  }
}

bool Supervisor::check_outputs(uint8_t node, bool target_open, char* problem, uint8_t size) const {
  const Node& n = nodes_[node];
#ifdef VALVE_SUPERVISOR_IGNORE_OTHER_VALVES
  // Only for `make selftest`, which expects the tests to notice that the other valves go unchecked.
  const bool check_others = false;
#else
  const bool check_others = true;
#endif
  for (uint8_t out = 0; out < NODE_OUTPUTS; out++) {
    char what[40];
    describe_output(node, out, what, sizeof(what));
    uint16_t monitor = n.regs[REG_MONITOR1 + out];
    bool driven = n.regs[REG_STATE1 + 2 * out] != 0;
    bool is_target = target_ != NO_VALVE && valves_[target_].node == node && valves_[target_].output == out;
    if (is_target && target_open) {
      if (monitor != MONITOR_OPEN) {
        snprintf(problem, size, "%s: %s", what, monitor_text(monitor));
        return false;
      }
    } else if (driven) {
      snprintf(problem, size, "%s is open although it should be closed", what);
      return false;
    } else if (output_supervised(node, out) && monitor != MONITOR_CLOSED && check_others) {
      snprintf(problem, size, "%s: %s", what, monitor_text(monitor));
      return false;
    }
  }
  return true;
}

bool Supervisor::deadlines() {
  char text[sizeof(fault_)];
  if (watching_ && elapsed(good_round_ms_, settings_.open_deadline_ms)) {
    // A valve may be open: whatever the state, 3 s without a complete correct check open the relay.
    const unsigned limit = (unsigned)settings_.open_deadline_ms;
    const char* problem = problem_[0] ? problem_ : nullptr;
    if (state_ == State::OPENING || state_ == State::VERIFY) {
      snprintf(text, sizeof(text), "%s: opening took longer than %u ms", valves_[target_].name, limit);
    } else if (state_ == State::OPEN) {
      snprintf(text, sizeof(text), "%s closed: no correct check for %u ms: %.140s", valves_[target_].name, limit,
               problem ? problem : "no complete answer");
    } else {
      bool closing = state_ == State::RELEASE || (state_ == State::CLOSING && want_ == NO_VALVE);
      snprintf(text, sizeof(text), "No correct check for %u ms while %s: %.140s", limit,
               closing ? "closing" : "switching valves", problem ? problem : "it took too long");
    }
    make_safe(text);
    return true;
  }
  if (state_ == State::POSTCHECK && elapsed(check_from_ms_, settings_.check_deadline_ms)) {
    snprintf(text, sizeof(text), "%s not opened: no complete check within %u ms", valves_[target_].name,
             (unsigned)settings_.check_deadline_ms);
    make_safe(text);
    return true;
  }
  if (state_ == State::CLOSING && !confirmed_ && elapsed(state_ms_, settings_.close_deadline_ms)) {
    snprintf(text, sizeof(text), "%s: the node did not confirm the command to close", valves_[target_].name);
    make_safe(text);
    return true;
  }
  return false;
}

void Supervisor::step() {
  // Latch the end of a silent node's waiting times, so that a clock that wraps cannot bring them
  // back.
  for (uint8_t i = 0; i < node_count_; i++) {
    Node& n = nodes_[i];
    if (n.silent && n.wait_ms && elapsed(n.wait_from_ms, n.wait_ms)) n.wait_ms = 0;
    if (n.recently_silent && elapsed(n.silent_ms, settings_.silent_quiet_ms)) n.recently_silent = false;
  }

  // Faults that hold in every state.
  if (settings_.ac_sense && !relay_ && !welded_ && ac_ == Ac::PRESENT && elapsed(relay_off_ms_, settings_.welded_ms)) {
    welded_ = true;
    make_safe("24 VAC on the cable with the relay open: its contacts may be welded. No valve opens until the "
              "relay is replaced and the controller restarted");
    return;
  }
  bool relay_states = state_ != State::MAKE_SAFE && state_ != State::IDLE && state_ != State::PRECHECK;
  if (!bus_voltage_ok_ && relay_states) {
    make_safe("12 V on the bus missing");
    return;
  }

  char text[sizeof(fault_)];
  switch (state_) {
    case State::MAKE_SAFE: {
      while (mask_ && !askable(first_in(mask_))) mask_ &= (uint16_t)~bit(first_in(mask_));
      if (!mask_ && !txn_.active) enter(State::IDLE);
      break;
    }

    case State::IDLE: {
      if (want_ == NO_VALVE || txn_.active) break;
      if (!may_open(want_, text, sizeof(text))) {
        refuse(text);
      } else {
        target_ = want_;
        // Without a relay the wait stays: a node reports a shorted triac only a monitor window
        // after its output closed, and the last close may have been a moment ago.
        enter(settings_.relay ? State::PRECHECK : State::SETTLE);
      }
      break;
    }

    case State::PRECHECK: {
      if (want_ == NO_VALVE) {
        target_ = NO_VALVE;
        enter(State::IDLE);
        break;
      }
      if (want_ != target_) {
        target_ = want_;
        mask_ |= bit(valves_[target_].node);
      }
      if (!bus_voltage_ok_) {
        snprintf(text, sizeof(text), "%s not opened: 12 V on the bus missing", valves_[target_].name);
        refuse(text);
        break;
      }
      uint8_t node = first_in(mask_);
      if (node != NO_NODE && !txn_.active && !askable(node)) {
        snprintf(text, sizeof(text), "%s not opened: node %u does not answer", valves_[target_].name, nodes_[node].address);
        refuse(text);
      } else if (node == NO_NODE && !txn_.active) {
        if (settings_.ac_sense && ac_ == Ac::PRESENT) {
          snprintf(text, sizeof(text), "%s not opened: 24 VAC on the cable with the relay open", valves_[target_].name);
          refuse(text);
        } else {
          relay_ = true;
          enter(State::SETTLE);
        }
      }
      break;
    }

    case State::SETTLE:
    case State::POSTCHECK: {
      if (want_ == NO_VALVE) {
        // Withdrawn before anything opened.
        target_ = NO_VALVE;
        relay_off();
        enter(State::IDLE);
        break;
      }
      if (want_ != target_) {
        target_ = want_;
        if (state_ == State::POSTCHECK) mask_ |= bit(valves_[target_].node);
      }
      if (state_ == State::SETTLE) {
        if (elapsed(timer_ms_, settings_.relay_settle_ms)) enter(State::POSTCHECK);
        break;
      }
      uint8_t node = first_in(mask_);
      if (node != NO_NODE && !txn_.active && !askable(node)) {
        snprintf(text, sizeof(text), "%s not opened: node %u does not answer", valves_[target_].name, nodes_[node].address);
        (settings_.relay || watching_) ? make_safe(text) : refuse(text);
      } else if (node == NO_NODE && !txn_.active) {
        if (settings_.ac_sense && ac_ != Ac::PRESENT) {
          snprintf(text, sizeof(text), "%s not opened: no 24 VAC on the cable after the relay closed", valves_[target_].name);
          make_safe(text);
        } else {
          good_round_ms_ = now_;
          problem_[0] = 0;
          enter(State::OPENING);
        }
      }
      break;
    }

    case State::OPENING:
    case State::VERIFY: {
      if (state_ == State::OPENING && recheck_ && !txn_.out && !(txn_.active && txn_.attempt > 0)) {
        // A valve came back into service before the command to open went out: check it first.
        enter(State::POSTCHECK);
        break;
      }
      if (want_ == target_ || (state_ == State::OPENING && txn_.out)) break;
      // Withdrawn or replaced. An answer on the line is waited for (handle_result). A command to
      // open that may have reached the node is followed by a command to close; one that never
      // went out is dropped.
      bool maybe_sent = state_ == State::VERIFY || (txn_.active && txn_.attempt > 0);
      if (maybe_sent) {
        enter(State::CLOSING);
      } else if (want_ == NO_VALVE) {
        target_ = NO_VALVE;
        relay_off();
        enter(State::IDLE);
      } else {
        target_ = want_;
        enter(State::POSTCHECK);
      }
      break;
    }

    case State::OPEN: {
      const char* name = valves_[target_].name;
      if (want_ != target_) {
        enter(State::CLOSING);
        break;
      }
      if (elapsed(opened_ms_, settings_.run_time_limit_ms)) {
        set_fault("%s closed by the controller's run-time limit of %u min", name,
                  (unsigned)(settings_.run_time_limit_ms / 60000));
        want_ = NO_VALVE;
        enter(State::CLOSING);
        break;
      }
      if (settings_.api_loss_close_ms && !api_connected_ && elapsed(api_lost_ms_, settings_.api_loss_close_ms) &&
          elapsed(opened_ms_, settings_.api_loss_close_ms)) {
        set_fault("%s closed: no connection to Home Assistant for %u s", name,
                  (unsigned)(settings_.api_loss_close_ms / 1000));
        want_ = NO_VALVE;
        enter(State::CLOSING);
        break;
      }
      if (round_running_) {
        // Supervised nodes that are silent cannot be asked: the round cannot succeed.
        uint8_t node = first_in(mask_);
        while (node != NO_NODE && !askable(node)) {
          if (node_supervised(node) || valves_[target_].node == node) {
            round_ok_ = false;
            snprintf(problem_, sizeof(problem_), "node %u does not answer", nodes_[node].address);
          }
          mask_ &= (uint16_t)~bit(node);
          node = first_in(mask_);
        }
        if (!mask_ && !txn_.active) {
          if (settings_.ac_sense && ac_ != Ac::PRESENT) {
            round_ok_ = false;
            snprintf(problem_, sizeof(problem_), "no 24 VAC on the cable");
          }
          if (round_ok_) {
            good_round_ms_ = now_;
            problem_[0] = 0;
          }
          round_running_ = false;
        }
      } else if (elapsed(round_start_ms_, settings_.round_ms)) {
        mask_ = (uint16_t)(supervised_mask() | online_mask());
        round_running_ = true;
        round_ok_ = true;
        round_start_ms_ = now_;
      }
      break;
    }

    case State::CLOSING:
      break;  // deadlines()

    case State::RELEASE:
      if (want_ != NO_VALVE && settings_.relay) {
        // Another valve was asked for meanwhile: keep the relay closed and check again, if a valve
        // may open at all.
        if (!may_open(want_, text, sizeof(text))) {
          refuse(text);
        } else {
          target_ = want_;
          enter(State::SETTLE);
        }
      } else if (elapsed(timer_ms_, settings_.relay_release_ms)) {
        relay_off();
        enter(State::IDLE);
      }
      break;
  }
}

void Supervisor::choose_request() {
  switch (state_) {
    case State::MAKE_SAFE: {
      uint8_t node = first_in(mask_);
      if (node != NO_NODE && askable(node)) start(safe_step_[node] == 0 ? Op::CLOSE_ALL : Op::READ, node);
      break;
    }

    case State::IDLE: {
      if (want_ != NO_VALVE) break;  // step() starts the sequence once the bus is free
      if (idle_read_node_ != NO_NODE) {
        uint8_t node = idle_read_node_;
        idle_read_node_ = NO_NODE;
        start(Op::READ, node);
        break;
      }
      for (uint8_t i = 0; i < node_count_; i++) {
        uint8_t node = (uint8_t)((idle_cursor_ + i) % node_count_);
        const Node& n = nodes_[node];
        if (!askable(node)) continue;
        if (n.silent || !n.asked || elapsed(n.request_ms, settings_.idle_poll_ms)) {
          idle_cursor_ = (uint8_t)(node + 1);
          // With welded relay contacts, every poll also tells the node to close.
          start(welded_ ? Op::CLOSE_ALL : Op::READ, node);
          break;
        }
      }
      break;
    }

    case State::PRECHECK:
    case State::POSTCHECK: {
      uint8_t node = first_in(mask_);
      if (node != NO_NODE && askable(node)) start(Op::READ, node);
      break;
    }

    case State::OPENING: {
      const Valve& valve = valves_[target_];
      start(Op::WRITE, valve.node, valve.output == 0 ? REG_SETPOINT1 : REG_SETPOINT2, 0xFFFF);
      break;
    }

    case State::VERIFY:
      if (mask_ && elapsed(state_ms_, settings_.monitor_delay_ms)) {
        uint8_t node = first_in(mask_);
        mask_ = 0;
        start(Op::READ, node);
      }
      break;

    case State::OPEN:
      if (round_running_) {
        uint8_t node = first_in(mask_);
        if (node != NO_NODE && askable(node)) start(Op::READ, node);
      }
      break;

    case State::CLOSING:
      if (!confirmed_) {
        const Valve& valve = valves_[target_];
        start(Op::WRITE, valve.node, valve.output == 0 ? REG_SETPOINT1 : REG_SETPOINT2, 0);
      }
      break;

    case State::SETTLE:
    case State::RELEASE:
      break;
  }
}

void Supervisor::handle_result(bool ok) {
  const uint8_t node = txn_.node;
  const uint8_t address = nodes_[node].address;
  char text[sizeof(fault_)];
  char problem[sizeof(problem_)];

  switch (state_) {
    case State::MAKE_SAFE:
      if (!ok) {
        mask_ &= (uint16_t)~bit(node);
      } else if (txn_.op == Op::CLOSE_ALL) {
        safe_step_[node] = 1;
      } else {
        if (node_driven(node)) {
          set_fault("Node %u keeps an output open after the command to close", address);
        }
        mask_ &= (uint16_t)~bit(node);
      }
      break;

    case State::IDLE:
      if (!ok) break;
      if (txn_.op == Op::CLOSE_ALL) {
        idle_read_node_ = node;
      } else if (node_driven(node) && !welded_) {
        snprintf(text, sizeof(text), "Node %u had an output open although no valve was to be open", address);
        make_safe(text);
      }
      break;

    case State::PRECHECK:
      if (!ok) {
        snprintf(text, sizeof(text), "%s not opened: node %u does not answer", valves_[target_].name, address);
        refuse(text);
      } else if (node_driven(node)) {
        snprintf(text, sizeof(text), "%s not opened: node %u had an output open", valves_[target_].name, address);
        make_safe(text);
      } else {
        mask_ &= (uint16_t)~bit(node);
      }
      break;

    case State::POSTCHECK:
      if (!ok) {
        snprintf(text, sizeof(text), "%s not opened: node %u does not answer", valves_[target_].name, address);
        settings_.relay ? make_safe(text) : refuse(text);
      } else if (!check_outputs(node, false, problem, sizeof(problem))) {
        snprintf(text, sizeof(text), "%s not opened: %s", valves_[target_].name, problem);
        // Without a relay nothing was switched on, but an open output still has to be closed.
        (settings_.relay || node_driven(node)) ? make_safe(text) : refuse(text);
      } else {
        mask_ &= (uint16_t)~bit(node);
      }
      break;

    case State::OPENING:
      if (!ok) {
        snprintf(text, sizeof(text), "%s: the node did not confirm the command to open", valves_[target_].name);
        make_safe(text);
      } else {
        opened_ms_ = now_;
        enter(want_ == target_ ? State::VERIFY : State::CLOSING);
      }
      break;

    case State::VERIFY:
      if (!ok) {
        snprintf(text, sizeof(text), "%s: node %u does not answer after opening", valves_[target_].name, address);
        make_safe(text);
      } else if (!check_outputs(node, true, problem, sizeof(problem))) {
        snprintf(text, sizeof(text), "%s closed after opening: %s", valves_[target_].name, problem);
        make_safe(text);
      } else if (settings_.ac_sense && ac_ != Ac::PRESENT) {
        // Without 24 VAC an open output reads "open" as well.
        snprintf(text, sizeof(text), "%s closed after opening: no 24 VAC on the cable", valves_[target_].name);
        make_safe(text);
      } else {
        set_fault("OK");
        enter(State::OPEN);
      }
      break;

    case State::OPEN:
      if (!round_running_ || !(mask_ & bit(node))) break;
      mask_ &= (uint16_t)~bit(node);
      if (!ok) {
        if (node_supervised(node) || valves_[target_].node == node) {
          round_ok_ = false;
          snprintf(problem_, sizeof(problem_), "node %u does not answer", address);
        }
      } else if (!check_outputs(node, true, problem, sizeof(problem))) {
        round_ok_ = false;
        snprintf(problem_, sizeof(problem_), "%s", problem);
      }
      break;

    case State::CLOSING:
      if (!ok) {
        snprintf(text, sizeof(text), "%s: the node did not confirm the command to close", valves_[target_].name);
        make_safe(text);
      } else if (want_ != NO_VALVE && want_ != target_ && may_open(want_, text, sizeof(text))) {
        // Another valve was asked for: the relay stays closed, the check round runs again after
        // the closed output's monitor window.
        target_ = want_;
        enter(State::SETTLE);
      } else {
        if (want_ != NO_VALVE && want_ != target_) {
          set_fault("%s", text);  // may_open() refused it
          want_ = NO_VALVE;
        }
        target_ = NO_VALVE;
        if (settings_.relay) {
          enter(State::RELEASE);
        } else {
          enter(State::IDLE);
        }
      }
      break;

    case State::SETTLE:
    case State::RELEASE:
      break;
  }
}

}  // namespace irrigation
