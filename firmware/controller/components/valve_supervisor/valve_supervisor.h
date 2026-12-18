// ESPHome component around the valve supervisor (supervisor.h): UART, pins and entities.
// Documentation: docs/controller-firmware.md.
#pragma once

#include <vector>

#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/components/switch/switch.h"
#include "esphome/components/text_sensor/text_sensor.h"
#include "esphome/components/uart/uart.h"
#include "esphome/core/component.h"
#include "esphome/core/hal.h"
#include "supervisor.h"

namespace esphome {
namespace valve_supervisor {

class ValveSupervisorComponent;

// A valve as Home Assistant sees it: on while it is to be open.
class ValveSwitch : public switch_::Switch {
 public:
  void set_parent(ValveSupervisorComponent* parent, uint8_t index) {
    parent_ = parent;
    index_ = index;
  }

 protected:
  void write_state(bool state) override;
  ValveSupervisorComponent* parent_{nullptr};
  uint8_t index_{0};
};

// On: the valve is out of service, cannot be opened and is not checked.
class ServiceSwitch : public switch_::Switch {
 public:
  void set_parent(ValveSupervisorComponent* parent, uint8_t index) {
    parent_ = parent;
    index_ = index;
  }

 protected:
  void write_state(bool state) override;
  ValveSupervisorComponent* parent_{nullptr};
  uint8_t index_{0};
};

class ValveSupervisorComponent : public Component, public uart::UARTDevice {
 public:
  // Node registers that can be published as sensors, in the order of set_node_sensor's slot.
  static constexpr uint8_t NODE_SENSOR_REGISTERS[] = {4, 5, 6, 10, 11, 12, 13};
  static constexpr uint8_t NODE_SENSORS = sizeof(NODE_SENSOR_REGISTERS);

  void set_flow_control_pin(GPIOPin* pin) { flow_control_pin_ = pin; }
  void set_relay_pin(GPIOPin* pin) { relay_pin_ = pin; }
  void set_ac_sense_pin(InternalGPIOPin* pin) { ac_sense_pin_ = pin; }
  void set_bus_voltage_sensor(sensor::Sensor* sensor, float minimum) {
    bus_voltage_ = sensor;
    bus_voltage_min_ = minimum;
  }
  void set_run_time_limit(uint32_t ms) { settings_.run_time_limit_ms = ms; }
  void set_close_without_home_assistant(uint32_t ms) { settings_.api_loss_close_ms = ms; }

  void add_node(uint8_t address, binary_sensor::BinarySensor* offline);
  void set_node_sensor(uint8_t address, uint8_t slot, sensor::Sensor* sensor);
  void add_valve(const char* name, uint8_t address, uint8_t output, ValveSwitch* valve, ServiceSwitch* service);

  void set_fault_sensor(text_sensor::TextSensor* sensor) { fault_sensor_ = sensor; }
  void set_ac_sensor(binary_sensor::BinarySensor* sensor) { ac_sensor_ = sensor; }
  void set_relay_sensor(binary_sensor::BinarySensor* sensor) { relay_sensor_ = sensor; }

  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::DATA; }

  void request(uint8_t valve, bool open) {
    if (supervisor_ != nullptr) supervisor_->request(valve, open);
  }
  bool valve_on(uint8_t valve) const { return supervisor_ != nullptr && supervisor_->valve_on(valve); }
  // Opens the relay at once and closes every valve, waiting up to 2 s for the nodes: for a
  // firmware update, which stops the main loop.
  void stop(const char* reason);
  void set_in_service(uint8_t valve, bool in_service) {
    if (supervisor_ != nullptr) supervisor_->set_in_service(valve, in_service);
  }

 protected:
  struct NodeConfig {
    uint8_t address;
    binary_sensor::BinarySensor* offline;
    sensor::Sensor* sensors[NODE_SENSORS];
    int32_t published[NODE_SENSORS];
    int8_t offline_published;
  };
  struct ValveConfig {
    const char* name;
    uint8_t address;
    uint8_t output;
    ValveSwitch* valve;
    ServiceSwitch* service;
  };

  static void ac_pulse(ValveSupervisorComponent* self);
  static void watchdog(void* arg);
  void check_stall();
  void write_relay();
  void update_inputs(uint32_t now);
  void publish();

  ::irrigation::Settings settings_;
  ::irrigation::Supervisor* supervisor_{nullptr};
  std::vector<NodeConfig> nodes_;
  std::vector<ValveConfig> valves_;

  GPIOPin* flow_control_pin_{nullptr};
  GPIOPin* relay_pin_{nullptr};
  InternalGPIOPin* ac_sense_pin_{nullptr};
  sensor::Sensor* bus_voltage_{nullptr};
  float bus_voltage_min_{0};
  text_sensor::TextSensor* fault_sensor_{nullptr};
  binary_sensor::BinarySensor* ac_sensor_{nullptr};
  binary_sensor::BinarySensor* relay_sensor_{nullptr};

  volatile uint32_t ac_pulses_{0};
  uint32_t ac_pulses_seen_{0};
  uint32_t ac_window_ms_{0};
  bool ac_present_{false};
  bool relay_{false};
  // Shared with the watchdog timer, which runs in its own task: it opens the relay when the main
  // loop stops for longer than a second (a blocking call, a firmware update).
  volatile uint32_t loop_ms_{0};
  volatile bool relay_on_{false};
  volatile bool stalled_{false};
  uint32_t bus_voltage_ms_{0};  // last reading of the bus voltage
  ::irrigation::State state_{::irrigation::State::MAKE_SAFE};
  uint32_t fault_counter_{0};
};

}  // namespace valve_supervisor
}  // namespace esphome
