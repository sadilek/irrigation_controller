#include "valve_supervisor.h"

#include <cmath>
#include <cstring>

#include "esphome/core/log.h"

#ifdef USE_API
#include "esphome/components/api/api_server.h"
#endif

namespace esphome {
namespace valve_supervisor {

static const char* const TAG = "valve_supervisor";

// The optocoupler behind the relay pulls its pin low around each peak of the mains half-wave:
// about ten pulses in a window of 100 ms at 50 Hz.
static const uint32_t AC_WINDOW_MS = 100;
static const uint32_t AC_MIN_PULSES = 3;

static const char* state_name(::irrigation::State state) {
  using ::irrigation::State;
  switch (state) {
    case State::MAKE_SAFE: return "making safe";
    case State::IDLE: return "idle";
    case State::PRECHECK: return "check before the relay closes";
    case State::SETTLE: return "relay closed";
    case State::POSTCHECK: return "check with the relay closed";
    case State::OPENING: return "opening";
    case State::VERIFY: return "checking the open valve";
    case State::OPEN: return "open";
    case State::CLOSING: return "closing";
    case State::RELEASE: return "closed, relay opens";
  }
  return "?";
}

void ValveSwitch::write_state(bool state) {
  parent_->request(index_, state);
  publish_state(parent_->valve_on(index_));
}

void ServiceSwitch::write_state(bool state) {
  parent_->set_in_service(index_, !state);
  publish_state(state);
}

void ValveSupervisorComponent::add_node(uint8_t address, binary_sensor::BinarySensor* offline) {
  NodeConfig node{};
  node.address = address;
  node.offline = offline;
  for (uint8_t i = 0; i < NODE_SENSORS; i++) node.published[i] = -1;
  node.offline_published = -1;
  nodes_.push_back(node);
}

void ValveSupervisorComponent::set_node_sensor(uint8_t address, uint8_t slot, sensor::Sensor* sensor) {
  for (auto& node : nodes_) {
    if (node.address == address && slot < NODE_SENSORS) node.sensors[slot] = sensor;
  }
}

void ValveSupervisorComponent::add_valve(const char* name, uint8_t address, uint8_t output, ValveSwitch* valve,
                                         ServiceSwitch* service) {
  valves_.push_back(ValveConfig{name, address, output, valve, service});
}

void ValveSupervisorComponent::ac_pulse(ValveSupervisorComponent* self) { self->ac_pulses_ = self->ac_pulses_ + 1; }

void ValveSupervisorComponent::setup() {
  if (relay_pin_ != nullptr) {
    relay_pin_->setup();
    relay_pin_->digital_write(false);
  }
  if (flow_control_pin_ != nullptr) {
    flow_control_pin_->setup();
    flow_control_pin_->digital_write(false);
  }
  settings_.relay = relay_pin_ != nullptr;
  settings_.ac_sense = ac_sense_pin_ != nullptr;
  if (ac_sense_pin_ != nullptr) {
    ac_sense_pin_->setup();
    ac_sense_pin_->attach_interrupt(&ValveSupervisorComponent::ac_pulse, this, gpio::INTERRUPT_FALLING_EDGE);
  }

  supervisor_ = new ::irrigation::Supervisor(settings_);
  for (auto& node : nodes_) supervisor_->add_node(node.address);
  for (uint8_t i = 0; i < valves_.size(); i++) {
    ValveConfig& valve = valves_[i];
    if (supervisor_->add_valve(valve.name, valve.address, valve.output) != i) {
      ESP_LOGE(TAG, "Valve %s: node %u output %u is used twice", valve.name, valve.address, valve.output);
      mark_failed();
      return;
    }
    valve.valve->set_parent(this, i);
    valve.valve->publish_state(false);
    if (valve.service != nullptr) {
      valve.service->set_parent(this, i);
      bool out_of_service = valve.service->get_initial_state_with_restore_mode().value_or(false);
      supervisor_->set_in_service(i, !out_of_service);
      valve.service->publish_state(out_of_service);
    }
  }
  ac_window_ms_ = millis();
  supervisor_->begin(millis());
}

void ValveSupervisorComponent::stop(const char* reason) {
  if (supervisor_ == nullptr) return;
  supervisor_->stop(reason);
  if (relay_pin_ != nullptr) relay_pin_->digital_write(false);
  publish();
}

void ValveSupervisorComponent::update_inputs(uint32_t now) {
  using ::irrigation::Ac;
  if (ac_sense_pin_ != nullptr && now - ac_window_ms_ >= AC_WINDOW_MS) {
    uint32_t count = ac_pulses_;
    ac_present_ = count - ac_pulses_seen_ >= AC_MIN_PULSES;
    ac_pulses_seen_ = count;
    ac_window_ms_ = now;
    supervisor_->set_ac(ac_present_ ? Ac::PRESENT : Ac::ABSENT);
  }
  if (bus_voltage_ != nullptr) {
    // No reading yet, or none at all, counts as missing: no valve opens without a measured 12 V.
    float volts = bus_voltage_->state;
    supervisor_->set_bus_voltage_ok(bus_voltage_->has_state() && !std::isnan(volts) && volts >= bus_voltage_min_);
  }
#ifdef USE_API
  // Home Assistant subscribes to states; a log viewer does not, and does not count.
  supervisor_->set_api_connected(api::global_api_server != nullptr && api::global_api_server->is_connected(true));
#endif
}

void ValveSupervisorComponent::loop() {
  if (supervisor_ == nullptr) return;
  uint32_t now = millis();
  update_inputs(now);

  uint8_t byte;
  while (available() && read_byte(&byte)) supervisor_->receive(byte);

  uint8_t length = supervisor_->tick(now);
  if (length) {
    if (flow_control_pin_ != nullptr) flow_control_pin_->digital_write(true);
    write_array(supervisor_->frame(), length);
    flush();
    if (flow_control_pin_ != nullptr) flow_control_pin_->digital_write(false);
    // Whatever came in while sending is not an answer: an adapter that hears itself.
    while (available() && read_byte(&byte)) {
    }
    supervisor_->sent(millis());
  }

  if (relay_pin_ != nullptr) relay_pin_->digital_write(supervisor_->relay());
  publish();
}

void ValveSupervisorComponent::publish() {
  if (supervisor_->state() != state_) {
    state_ = supervisor_->state();
    ESP_LOGD(TAG, "State: %s", state_name(state_));
  }
  if (supervisor_->relay() != relay_ || (relay_sensor_ != nullptr && !relay_sensor_->has_state())) {
    relay_ = supervisor_->relay();
    ESP_LOGI(TAG, "Relay %s", relay_ ? "closed: 24 VAC on the cable" : "open");
    if (relay_sensor_ != nullptr) relay_sensor_->publish_state(relay_);
  }
  if (ac_sensor_ != nullptr && (!ac_sensor_->has_state() || ac_sensor_->state != ac_present_)) {
    ac_sensor_->publish_state(ac_present_);
  }
  if (supervisor_->fault_counter() != fault_counter_ || (fault_sensor_ != nullptr && !fault_sensor_->has_state())) {
    fault_counter_ = supervisor_->fault_counter();
    if (strcmp(supervisor_->fault(), "OK") != 0) ESP_LOGW(TAG, "%s", supervisor_->fault());
    if (fault_sensor_ != nullptr) fault_sensor_->publish_state(supervisor_->fault());
  }
  for (uint8_t i = 0; i < valves_.size(); i++) {
    ValveSwitch* valve = valves_[i].valve;
    if (valve->state != supervisor_->valve_on(i)) valve->publish_state(supervisor_->valve_on(i));
  }
  for (uint8_t n = 0; n < nodes_.size(); n++) {
    NodeConfig& node = nodes_[n];
    if (!supervisor_->node_known(n)) continue;
    int8_t offline = supervisor_->node_online(n) ? 0 : 1;
    if (node.offline != nullptr && node.offline_published != offline) {
      node.offline_published = offline;
      node.offline->publish_state(offline);
    }
    if (!supervisor_->node_registers_valid(n)) continue;
    for (uint8_t s = 0; s < NODE_SENSORS; s++) {
      if (node.sensors[s] == nullptr) continue;
      int32_t value = supervisor_->node_register(n, NODE_SENSOR_REGISTERS[s]);
      if (value != node.published[s]) {
        node.published[s] = value;
        node.sensors[s]->publish_state(value);
      }
    }
  }
}

void ValveSupervisorComponent::dump_config() {
  ESP_LOGCONFIG(TAG, "Valve supervisor:");
  LOG_PIN("  Flow control pin: ", flow_control_pin_);
  LOG_PIN("  Relay pin: ", relay_pin_);
  LOG_PIN("  24 VAC sense pin: ", ac_sense_pin_);
  ESP_LOGCONFIG(TAG, "  Run-time limit: %u min", (unsigned)(settings_.run_time_limit_ms / 60000));
  if (settings_.api_loss_close_ms) {
    ESP_LOGCONFIG(TAG, "  Closes a valve after %u s without Home Assistant", (unsigned)(settings_.api_loss_close_ms / 1000));
  }
  for (auto& valve : valves_) ESP_LOGCONFIG(TAG, "  Valve %s: node %u, output %u", valve.name, valve.address, valve.output);
  if (is_failed()) ESP_LOGE(TAG, "  Configuration failed");
}

}  // namespace valve_supervisor
}  // namespace esphome
