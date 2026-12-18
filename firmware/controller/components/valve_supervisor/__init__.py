"""ESPHome component `valve_supervisor`: the controller's Modbus client for the valve nodes, with
the rules that keep at most one valve open. Documentation: docs/controller-firmware.md."""

import esphome.codegen as cg
from esphome import pins
from esphome.components import binary_sensor, sensor, switch, text_sensor, uart
import esphome.config_validation as cv
from esphome.const import (
    CONF_ADDRESS,
    CONF_ID,
    CONF_NAME,
    CONF_OUTPUT,
    DEVICE_CLASS_POWER,
    DEVICE_CLASS_PROBLEM,
    ENTITY_CATEGORY_CONFIG,
    ENTITY_CATEGORY_DIAGNOSTIC,
    STATE_CLASS_MEASUREMENT,
)

DEPENDENCIES = ["uart"]
AUTO_LOAD = ["binary_sensor", "sensor", "switch", "text_sensor"]

CONF_NODES = "nodes"
CONF_NODE = "node"
CONF_VALVES = "valves"
CONF_OFFLINE = "offline"
CONF_OUT_OF_SERVICE = "out_of_service"
CONF_FLOW_CONTROL_PIN = "flow_control_pin"
CONF_RELAY_PIN = "relay_pin"
CONF_AC_SENSE_PIN = "ac_sense_pin"
CONF_BUS_VOLTAGE = "bus_voltage"
CONF_BUS_VOLTAGE_MIN = "bus_voltage_min"
CONF_RUN_TIME_LIMIT = "run_time_limit"
CONF_CLOSE_WITHOUT_HOME_ASSISTANT = "close_without_home_assistant"
CONF_FAULT = "fault"
CONF_AC_PRESENT = "ac_present"
CONF_RELAY = "relay"

# Node registers published as sensors, in the order of NODE_SENSOR_REGISTERS in valve_supervisor.h.
NODE_SENSORS = (
    "errors",  # register 4
    "monitor_1",  # register 5
    "monitor_2",  # register 6
    "closed_by_1",  # register 10
    "closed_by_2",  # register 11
    "reset_cause",  # register 12
    "minutes_since_reset",  # register 13
)

ns = cg.esphome_ns.namespace("valve_supervisor")
ValveSupervisorComponent = ns.class_(
    "ValveSupervisorComponent", cg.Component, uart.UARTDevice
)
ValveSwitch = ns.class_("ValveSwitch", switch.Switch)
ServiceSwitch = ns.class_("ServiceSwitch", switch.Switch)

_diagnostic = sensor.sensor_schema(
    accuracy_decimals=0, entity_category=ENTITY_CATEGORY_DIAGNOSTIC
)

NODE_SCHEMA = cv.Schema(
    {
        cv.Required(CONF_ADDRESS): cv.int_range(min=1, max=247),
        cv.Optional(CONF_OFFLINE): binary_sensor.binary_sensor_schema(
            device_class=DEVICE_CLASS_PROBLEM
        ),
        **{
            cv.Optional(key): (
                sensor.sensor_schema(
                    accuracy_decimals=0,
                    entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
                    state_class=STATE_CLASS_MEASUREMENT,
                )
                if key in ("errors", "minutes_since_reset")
                else _diagnostic
            )
            for key in NODE_SENSORS
        },
    }
)

VALVE_SCHEMA = switch.switch_schema(
    ValveSwitch, default_restore_mode="ALWAYS_OFF", icon="mdi:sprinkler"
).extend(
    {
        cv.Required(CONF_NODE): cv.int_range(min=1, max=247),
        cv.Required(CONF_OUTPUT): cv.int_range(min=1, max=2),
        cv.Optional(CONF_OUT_OF_SERVICE): switch.switch_schema(
            ServiceSwitch,
            default_restore_mode="RESTORE_DEFAULT_OFF",
            entity_category=ENTITY_CATEGORY_CONFIG,
            icon="mdi:sprinkler-variant",
        ),
    }
)


def _validate(config):
    if CONF_AC_SENSE_PIN in config and CONF_RELAY_PIN not in config:
        raise cv.Invalid("ac_sense_pin needs relay_pin: it watches 24 VAC behind the relay")
    addresses = [node[CONF_ADDRESS] for node in config[CONF_NODES]]
    if len(set(addresses)) != len(addresses):
        raise cv.Invalid("Each node address may be listed once")
    used = set()
    for valve in config[CONF_VALVES]:
        if valve[CONF_NODE] not in addresses:
            raise cv.Invalid(f"Valve on node {valve[CONF_NODE]}: the node is not listed under nodes")
        key = (valve[CONF_NODE], valve[CONF_OUTPUT])
        if key in used:
            raise cv.Invalid(f"Node {key[0]} output {key[1]} has two valves")
        used.add(key)
    if len(addresses) > 8 or len(config[CONF_VALVES]) > 16:
        raise cv.Invalid("At most 8 nodes and 16 valves")
    return config


CONFIG_SCHEMA = cv.All(
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(ValveSupervisorComponent),
            cv.Optional(CONF_FLOW_CONTROL_PIN): pins.gpio_output_pin_schema,
            cv.Optional(CONF_RELAY_PIN): pins.gpio_output_pin_schema,
            cv.Optional(CONF_AC_SENSE_PIN): pins.internal_gpio_input_pin_schema,
            cv.Optional(CONF_BUS_VOLTAGE): cv.use_id(sensor.Sensor),
            cv.Optional(CONF_BUS_VOLTAGE_MIN, default=9.0): cv.float_range(min=0),
            cv.Optional(
                CONF_RUN_TIME_LIMIT, default="100min"
            ): cv.positive_time_period_milliseconds,
            cv.Optional(
                CONF_CLOSE_WITHOUT_HOME_ASSISTANT
            ): cv.positive_time_period_milliseconds,
            cv.Required(CONF_NODES): cv.ensure_list(NODE_SCHEMA),
            cv.Required(CONF_VALVES): cv.ensure_list(VALVE_SCHEMA),
            cv.Optional(CONF_FAULT): text_sensor.text_sensor_schema(
                icon="mdi:alert-circle-outline"
            ),
            cv.Optional(CONF_AC_PRESENT): binary_sensor.binary_sensor_schema(
                device_class=DEVICE_CLASS_POWER,
                entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            ),
            cv.Optional(CONF_RELAY): binary_sensor.binary_sensor_schema(
                entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
            ),
        }
    )
    .extend(cv.COMPONENT_SCHEMA)
    .extend(uart.UART_DEVICE_SCHEMA),
    _validate,
)

FINAL_VALIDATE_SCHEMA = uart.final_validate_device_schema(
    "valve_supervisor",
    baud_rate=9600,
    require_tx=True,
    require_rx=True,
    data_bits=8,
    parity="NONE",
    stop_bits=1,
)


async def to_code(config):
    var = await uart.new_uart_component(config)

    if CONF_FLOW_CONTROL_PIN in config:
        cg.add(var.set_flow_control_pin(await cg.gpio_pin_expression(config[CONF_FLOW_CONTROL_PIN])))
    if CONF_RELAY_PIN in config:
        cg.add(var.set_relay_pin(await cg.gpio_pin_expression(config[CONF_RELAY_PIN])))
    if CONF_AC_SENSE_PIN in config:
        cg.add(var.set_ac_sense_pin(await cg.gpio_pin_expression(config[CONF_AC_SENSE_PIN])))
    if CONF_BUS_VOLTAGE in config:
        voltage = await cg.get_variable(config[CONF_BUS_VOLTAGE])
        cg.add(var.set_bus_voltage_sensor(voltage, config[CONF_BUS_VOLTAGE_MIN]))
    cg.add(var.set_run_time_limit(config[CONF_RUN_TIME_LIMIT]))
    if CONF_CLOSE_WITHOUT_HOME_ASSISTANT in config:
        cg.add(var.set_close_without_home_assistant(config[CONF_CLOSE_WITHOUT_HOME_ASSISTANT]))

    for node in config[CONF_NODES]:
        address = node[CONF_ADDRESS]
        offline = None
        if CONF_OFFLINE in node:
            offline = await binary_sensor.new_binary_sensor(node[CONF_OFFLINE])
        cg.add(var.add_node(address, offline if offline is not None else cg.nullptr))
        for slot, key in enumerate(NODE_SENSORS):
            if key in node:
                sens = await sensor.new_sensor(node[key])
                cg.add(var.set_node_sensor(address, slot, sens))

    for valve in config[CONF_VALVES]:
        sw = await switch.new_switch(valve)
        service = cg.nullptr
        if CONF_OUT_OF_SERVICE in valve:
            service = await switch.new_switch(valve[CONF_OUT_OF_SERVICE])
        name = valve.get(CONF_NAME) or f"Valve {valve[CONF_NODE]}.{valve[CONF_OUTPUT]}"
        cg.add(var.add_valve(name, valve[CONF_NODE], valve[CONF_OUTPUT], sw, service))

    for key, setter, new in (
        (CONF_FAULT, var.set_fault_sensor, text_sensor.new_text_sensor),
        (CONF_AC_PRESENT, var.set_ac_sensor, binary_sensor.new_binary_sensor),
        (CONF_RELAY, var.set_relay_sensor, binary_sensor.new_binary_sensor),
    ):
        if key in config:
            cg.add(setter(await new(config[key])))
