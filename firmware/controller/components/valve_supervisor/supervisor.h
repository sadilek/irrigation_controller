// Valve supervisor: the controller's Modbus client and the rules that keep at most one valve open.
//
// Plain C++ without ESPHome or hardware access, so the same code runs in the controller
// (valve_supervisor.cpp wraps it as an ESPHome component) and in the tests on a computer, against
// the valve node's own firmware core (firmware/controller/test/). Behaviour and reasons are in
// docs/controller-firmware.md; the rules come from docs/controller-spec.md, "Behaviour".
#pragma once

#include <stdint.h>

namespace irrigation {

const uint8_t MAX_NODES = 8;
const uint8_t MAX_VALVES = 16;
const uint8_t NODE_OUTPUTS = 2;
const uint8_t NODE_REGISTERS = 14;  // registers 0 to 13 of a valve node, read in one request
const uint8_t NO_VALVE = 0xFF;

// Registers of a valve node (docs/valve-node-firmware.md, "Registers").
enum Register {
  REG_SETPOINT1 = 0,
  REG_STATE1 = 1,
  REG_SETPOINT2 = 2,
  REG_STATE2 = 3,
  REG_ERRORS = 4,
  REG_MONITOR1 = 5,
  REG_MONITOR2 = 6,
  REG_VERSION = 8,
  REG_ADDRESS = 9,
  REG_CLOSED_BY1 = 10,
  REG_CLOSED_BY2 = 11,
  REG_RESET_CAUSE = 12,
  REG_UPTIME_MINUTES = 13,
};

// Values of a monitor register.
enum Monitor {
  MONITOR_CLOSED = 0,        // closed; 24 VAC, wire and solenoid are there
  MONITOR_OPEN = 1,          // open; the triac conducts
  MONITOR_CLOSED_FAULT = 2,  // closed, no voltage across the triac
  MONITOR_OPEN_FAULT = 3,    // open, voltage across the triac: it did not fire
};

// What the controller knows about 24 VAC behind its relay.
enum class Ac : uint8_t { UNKNOWN, ABSENT, PRESENT };

struct Settings {
  bool relay = true;     // a relay switches 24 VAC onto the cable (false: a dev board on the old bus)
  bool ac_sense = true;  // the controller sees whether 24 VAC is on the cable

  // Bus timing (docs/bus-protocol.md, "Controller").
  uint32_t response_timeout_ms = 200;
  uint32_t turnaround_ms = 20;
  uint8_t retries = 2;

  uint32_t idle_poll_ms = 5000;        // each answering node, while no valve is open
  uint32_t round_ms = 1000;            // a check round while a valve is open
  uint32_t open_deadline_ms = 3000;    // longest time without a complete correct round
  uint32_t relay_settle_ms = 500;      // from closing the relay to the check round
  uint32_t check_deadline_ms = 2000;   // the check round after the relay closed
  uint32_t monitor_delay_ms = 200;     // from the node's confirmation to reading its monitor
  uint32_t relay_release_ms = 1000;    // from a confirmed close to opening the relay
  uint32_t close_deadline_ms = 2000;   // from the close command to opening the relay anyway
  uint32_t silent_quiet_ms = 70000;    // a silent node is not asked for this long
  uint32_t silent_probe_ms = 60000;    // then it is looked for this often, with the relay open
  uint32_t welded_ms = 1000;           // 24 VAC seen this long with the relay open: contacts welded
  uint32_t run_time_limit_ms = 100UL * 60UL * 1000UL;
  uint32_t api_loss_close_ms = 0;      // close a running valve after this long without Home
                                       // Assistant; 0 keeps it running to the run-time limit
};

enum class State : uint8_t {
  MAKE_SAFE,  // relay open; every answering node is told to close both outputs
  IDLE,       // relay open, no valve open
  PRECHECK,   // relay open; every supervised node must answer with nothing driven
  SETTLE,     // relay closed, waiting before the check round
  POSTCHECK,  // relay closed; every supervised output must read "closed, voltage present"
  OPENING,    // the valve's node is told to open it
  VERIFY,     // waiting, then reading the open valve's monitor
  OPEN,       // a valve is open; check rounds once a second
  CLOSING,    // the open valve's node is told to close it
  RELEASE,    // close confirmed, the relay opens a second later
};

uint16_t crc16(const uint8_t* data, uint8_t length);

class Supervisor {
 public:
  explicit Supervisor(const Settings& settings = Settings());

  // Configuration, before begin(). Each returns an index, or -1 if full or invalid.
  int add_node(uint8_t address);
  // output: 1 or 2. Adds the node if it is not there yet. name is kept as a pointer.
  int add_valve(const char* name, uint8_t address, uint8_t output);

  // After every start of the controller: the relay opens and every answering node is told to
  // close both outputs.
  void begin(uint32_t now_ms);
  // The same at once, for something that is about to stop the main loop (a firmware update).
  void stop(const char* reason) { make_safe(reason); }

  // Commands, from Home Assistant, the web page or anything else. Opening one valve drops the
  // request for any other.
  void request(uint8_t valve, bool open);
  // A valve out of service is not checked and cannot be opened. Taking the open valve out of
  // service closes it.
  void set_in_service(uint8_t valve, bool in_service);

  // Inputs.
  void set_ac(Ac ac) { ac_ = ac; }
  void set_bus_voltage_ok(bool ok) { bus_voltage_ok_ = ok; }
  void set_api_connected(bool connected);

  // Bus. Pass every received byte to receive(); call tick() on every pass of the main loop. A
  // non-zero return is the length of a frame in frame() that has to go out now; call sent() once
  // its last bit has left the line.
  void receive(uint8_t byte);
  uint8_t tick(uint32_t now_ms);
  const uint8_t* frame() const { return tx_; }
  void sent(uint32_t now_ms);

  // Outputs.
  bool relay() const { return relay_; }
  State state() const { return state_; }
  bool valve_on(uint8_t valve) const { return want_ == valve; }
  // The valve whose node confirmed it open, or NO_VALVE.
  uint8_t open_valve() const;
  bool in_service(uint8_t valve) const { return valves_[valve].in_service; }
  uint8_t valve_count() const { return valve_count_; }
  const char* valve_name(uint8_t valve) const { return valves_[valve].name; }

  uint8_t node_count() const { return node_count_; }
  uint8_t node_address(uint8_t node) const { return nodes_[node].address; }
  // False until the node first answered, and after it fell silent.
  bool node_online(uint8_t node) const { return nodes_[node].online; }
  // True once the node answered, or failed all retries, at least once.
  bool node_known(uint8_t node) const { return nodes_[node].known; }
  bool node_registers_valid(uint8_t node) const { return nodes_[node].registers_valid; }
  uint16_t node_register(uint8_t node, uint8_t reg) const { return nodes_[node].regs[reg]; }
  uint32_t requests_sent() const { return requests_sent_; }
  uint32_t node_requests(uint8_t node) const { return nodes_[node].requests; }

  // The last fault, "OK" after a valve opened correctly. The counter changes with each message.
  const char* fault() const { return fault_; }
  uint32_t fault_counter() const { return fault_counter_; }

 private:
  enum class Op : uint8_t { NONE, READ, WRITE, CLOSE_ALL };

  struct Node {
    uint8_t address;
    bool online;
    bool asked;
    bool known;             // answered, or failed all retries, at least once
    bool silent;            // failed all retries; not asked until silent_quiet_ms passed
    bool recently_silent;   // fell silent less than silent_quiet_ms ago: may still hold an open valve
    bool registers_valid;
    uint32_t silent_ms;     // when it fell silent
    uint32_t wait_from_ms;  // a silent node is not asked before wait_ms after wait_from_ms
    uint32_t wait_ms;
    uint32_t request_ms;    // last request sent to it
    uint32_t requests;
    uint16_t regs[NODE_REGISTERS];
  };

  struct Valve {
    const char* name;
    uint8_t node;
    uint8_t output;  // 0 or 1
    bool in_service;
  };

  struct Transaction {
    Op op;
    uint8_t node;
    uint8_t reg;
    uint16_t value;
    uint8_t attempt;
    bool active;        // a request is out or about to go out
    bool out;           // the frame went out, the answer is awaited
    bool sending;       // tick() returned the frame, sent() not called yet
    bool discard;       // the state that asked for it is gone: wait for the end, ignore the result
    uint32_t sent_ms;
  };

  // Bus.
  void start(Op op, uint8_t node, uint8_t reg = 0, uint16_t value = 0);
  uint8_t build_frame();
  void parse_response();
  void attempt_failed();
  void finish(bool ok);
  bool askable(uint8_t node) const;

  // State machine.
  void enter(State state);
  void step();
  void choose_request();
  void handle_result(bool ok);
  void make_safe(const char* reason);
  void refuse(const char* reason);
  void set_fault(const char* format, ...);
  bool check_outputs(uint8_t node, bool target_open, char* problem, uint8_t size) const;
  void describe_output(uint8_t node, uint8_t output, char* text, uint8_t size) const;
  uint8_t valve_at(uint8_t node, uint8_t output) const;
  void relay_off();
  bool node_supervised(uint8_t node) const;
  bool output_supervised(uint8_t node, uint8_t output) const;
  bool node_driven(uint8_t node) const;
  uint8_t first_in(uint16_t mask) const;
  uint16_t supervised_mask() const;
  uint16_t online_mask() const;
  bool any_recently_silent(uint8_t* address) const;
  bool deadlines();
  bool may_open(uint8_t valve, char* text, uint8_t size) const;
  bool elapsed(uint32_t since, uint32_t duration) const { return (uint32_t)(now_ - since) >= duration; }
  const char* monitor_text(uint16_t value) const;

  Settings settings_;
  Node nodes_[MAX_NODES];
  uint8_t node_count_;
  Valve valves_[MAX_VALVES];
  uint8_t valve_count_;

  bool started_;
  uint32_t now_;
  State state_;
  uint32_t state_ms_;      // when the state was entered
  uint32_t timer_ms_;      // a state's own point in time
  uint16_t mask_;          // nodes still to handle in the running round
  uint8_t safe_step_[MAX_NODES];
  bool round_ok_;
  bool round_running_;
  uint32_t good_round_ms_;   // last complete check of every supervised output that was correct
  uint32_t check_from_ms_;   // the check round after the relay closed must end 2 s after this
  bool watching_;            // a valve may be open: good_round_ms_ is the deadline in every state
  bool recheck_;             // a valve came back into service before the command to open went out
  uint32_t round_start_ms_;
  char problem_[160];
  uint8_t idle_cursor_;     // where the next idle poll starts looking
  uint8_t idle_read_node_;  // node to read after telling it to close (welded relay)

  uint8_t want_;           // the valve that is to be open
  uint8_t target_;         // the valve the running sequence opens or keeps open
  bool confirmed_;
  uint32_t opened_ms_;

  bool relay_;
  uint32_t relay_off_ms_;
  Ac ac_;
  bool bus_voltage_ok_;
  bool welded_;
  bool api_connected_;
  uint32_t api_lost_ms_;

  Transaction txn_;
  uint32_t bus_free_ms_;   // end of the last exchange
  uint8_t tx_[16];
  uint8_t rx_[64];
  uint8_t rx_length_;
  bool rx_done_;
  bool rx_ok_;
  uint32_t requests_sent_;

  char fault_[192];  // Home Assistant takes up to 255 characters
  uint32_t fault_counter_;
};

}  // namespace irrigation
