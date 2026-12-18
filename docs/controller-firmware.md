# Controller: firmware

The controller's ESPHome configuration and the component in it that keeps at most one valve open.
The rules come from the specification's
["Behaviour"](controller-spec.md#behaviour-input-for-the-esphome-configuration) and requirement C9;
this page says how they are implemented, what was decided on the way and what is still untested.

Status: written on 2026-12-18 and tested on the computer against simulated valve nodes that run
the nodes' own firmware. Both configurations compile for their chips. Nothing of it has run on an
ESP32 yet; the next step is the [trial on a dev board](#trial-on-a-dev-board) at the real bus.

Sources are in [`firmware/controller/`](../firmware/controller/):

| File | Content |
|---|---|
| `irrigation.yaml` | Shared by both configurations: network, the supervisor, every entity Home Assistant sees |
| `controller.yaml` | The controller board: ESP32-C3, transceiver with driver enable, relay, 24 VAC sense, bus voltage |
| `devboard.yaml` | An ESP32 dev board on the old RS485 adapter, for the trial before the board exists |
| `secrets.example.yaml` | The keys `secrets.yaml` needs; the real file is ignored by git |
| `components/valve_supervisor/supervisor.h`, `.cpp` | The supervisor: Modbus client and the rules, plain C++ without ESPHome |
| `components/valve_supervisor/valve_supervisor.h`, `.cpp`, `__init__.py` | The ESPHome component around it: UART, pins, entities |
| `test/bus_sim.h`, `test/test_supervisor.cpp` | The supervisor and simulated nodes on one simulated cable; 32 tests |
| `bench/` | Test bench in the browser on the same simulation |

## Why a component of its own

ESPHome has two candidates, and neither does the job.

- **`sprinkler`** runs valves one after the other with a timer each. It switches ESPHome switches,
  so the valves would still be `modbus_controller` switches underneath, and it knows nothing of the
  relay, the monitors or a node that falls silent. Home Assistant's own script and timer already do
  what `sprinkler` adds.
- **`modbus_controller`** polls registers and writes switches, each request on its own. The rules
  need the bus in one hand: read every supervised node once a second while a valve is open, stop
  asking a silent node for 70 s, open the relay when a round of answers is incomplete, and order
  "close the open valve, check, open the next" without another request in between. Interlocks
  between `modbus_controller` switches would only cover the commands, not the checks.

So `valve_supervisor` is the controller's only Modbus client. Its logic is plain C++ without
ESPHome (`supervisor.cpp`), so the tests run it on the computer against the valve node's firmware
core (`firmware/valve-node/core/`), byte for byte, with real frame timing at 9600 baud. The ESPHome
part (`valve_supervisor.cpp`) only moves bytes, pins and entity states.

## Entities in Home Assistant

The six valve switches, the four offline sensors, the restart switch, the network sensors and the
diagnostics of node 1 keep the names they had on the old controller. They are German because Home
Assistant shows them so, and Home Assistant's automations, scripts and history refer to them. New
entities have English names; they can be renamed in Home Assistant without changing the
configuration.

| Entity | Kind | Since |
|---|---|---|
| Garten Relais 1, 2.1, 2.2, 3, 4.1, 4.2 | Switch: on while the valve is to be open | Old controller |
| Controller 1 to 4 offline | Binary sensor | Old controller |
| Controller 1 Fehlerzaehler, Ausgang 1 Monitor, Ventil 1 Schliessgrund, Resetursache, Minuten seit Reset | Sensors, registers 4, 5, 10, 12, 13 of node 1 | Old controller, 2026-12-05 |
| Garten Bewässerung Neustart, Uptime, WiFi Signal, IP Address and the other Wi-Fi texts | As before | Old controller |
| Irrigation fault | Text: the last fault, "OK" after a valve opened correctly | New |
| Garten Relais *n* out of service | Switch per valve, restored after a restart | New |
| Node 2 to 4 errors, output monitors, closed by, reset cause, minutes since reset | Diagnostic sensors, registers 4 to 6 and 10 to 13 | New |
| 24 VAC on the cable, Valve relay, Bus voltage | Diagnostics; controller board only | New |

A valve switch turns on as soon as it is asked to and turns off again if the controller refuses or
a check fails; the reason is in "Irrigation fault". A valve opens about 1.5 s after the request
when the relay was open, because the checks before it take that long.

Home Assistant identifies an ESPHome entity by the device's MAC address. The new chip has another,
so Home Assistant sees a new device: [Swap in Home Assistant](#swap-in-home-assistant).

## Behaviour

The rules are the specification's; the numbers are in `Settings` in `supervisor.h`.

| Step | What the supervisor does |
|---|---|
| Start | Relay open. Every node is told to close both outputs (function 16 on registers 0 to 2), then read back. A node that does not answer is left alone (below) |
| No valve open | Every answering node is read every 5 s, all 14 registers in one request. An output found open is closed, and reported |
| A valve is asked for | Refused if a node fell silent less than 70 s ago (it may hold an open command whose answer was lost), if the relay's contacts may be welded, or without 12 V on the bus |
| Before the relay closes | Every supervised node answers with nothing driven, and the controller sees no 24 VAC |
| Relay closed | 0.5 s later every supervised output reads 0 and 24 VAC is there, within 2 s of closing the relay. Anything else opens the relay |
| Opening | The node confirms the command; at least 200 ms later the valve's monitor reads 1, with 24 VAC present |
| Open | All supervised nodes and every other answering node are read once a second. Expected: 1 at the open valve, 0 everywhere else, 24 VAC present. Three seconds after the last complete correct round, counted from the check before opening, the relay opens. These 3 s hold until the relay opens, also while a valve closes or another one is switched to, and they are checked before a late answer can move the sequence on |
| Another valve asked for | The open one is closed and confirmed; the relay stays closed, 0.5 s later (the node's monitor needs a full window after closing) the check round runs again, then the next one opens. Refused, with the open one closed, if a node fell silent less than 70 s ago |
| Closing | The relay opens 1 s after the node confirmed, or once three attempts failed |
| Run-time limit | 100 min, then the valve closes, whatever Home Assistant says. Home Assistant's longest setting is 90 min; the nodes' own limit of 120 min stays behind it |
| Home Assistant away | A running valve closes after 15 min without Home Assistant ([open point](#open-points)). "Home Assistant" is any API client that subscribes to states; a second one, such as another Home Assistant or a monitoring tool, keeps the valve running to the 100 min limit. A log viewer does not count |
| Making safe | After a fault, an unconfirmed command, a loss of 24 VAC or 12 V, a restart and before a firmware update: relay open, the request and anything waiting dropped, every answering node told to close both outputs and read back. Nothing opens again by itself. Before a firmware update the controller waits up to 2 s for the nodes to confirm, because the update stops the main loop |
| Main loop stopped | A timer of its own opens the relay when the main loop has not run for 1 s (a call that blocks, the start of a firmware update before `on_begin`), and the supervisor makes safe when it runs again. Controller board only; the dev board has no relay |
| Bus voltage | No reading, or none for 5 s, counts as missing (the ADC reads once a second) |
| Silent node | Three attempts of 200 ms each without a valid answer. Then it is not asked for 70 s, so that its own 60 s timeout closes its valves even if it hears the controller and only its answers get lost. Then it is looked for once a minute, only while the relay is open |
| Bus | 200 ms for an answer, at least 20 ms between the end of one frame and the next request, two retries; one request at a time |

Supervised outputs are those with a valve that is in service. The outputs without a valve (output 2
of nodes 1 and 3) are not checked for their monitor, only for being driven.

What a request does while a sequence runs. A valve withdrawn before the command to open went out
leaves nothing open; the relay opens. A command to open that may have reached the node (it was sent,
or sent and not answered) is followed at once by a command to close. A valve asked for instead of
another before it opened takes its place in the sequence. A valve taken back into service after
the check and before the command to open went out has the check run again; one taken back while
watering joins the round that runs.

Without a relay (the dev board) the supervisor waits 0.5 s before every check as well: a node
reports a shorted triac only a monitor window (100 ms) after its output closed, and the check right
after a close would read the output as fine.

### Out of service

A valve out of service is neither checked nor opened. The specification asks that the switch asks
for a confirmation that the valve cannot water: its wire is disconnected, or it was seen not to
water with the relay closed. A shorted triac at a valve out of service waters with every other
valve. The switch's state is written to flash at once, so that a power cut does not bring back the
state from before. ESPHome cannot ask for a confirmation; the switch does what it is told. In Home Assistant a
dashboard card can ask (a tile or button card with `tap_action: {action: toggle, confirmation:
{text: ...}}`). The controller's own web page switches it without asking.

The rule about nodes that fell silent within 70 s holds for nodes out of service too. Taking the
valve of a node that just fell silent out of service does not let the next valve open before that
node's own timeout closed it.

### Fault messages

"Irrigation fault" names the valve and the reason, for example:

- `Garten Relais 1 not opened: Garten Relais 3: no voltage across the closed valve (shorted triac, open wire, tripped fuse or no 24 VAC)`
- `Garten Relais 2.1 closed: no correct check for 3000 ms: node 4 does not answer`
- `Garten Relais 1 not opened: node 3 fell silent less than 70 s ago and may still have a valve open`
- `24 VAC on the cable with the relay open: its contacts may be welded. No valve opens until the relay is replaced and the controller restarted`
- `Garten Relais 4.2 closed by the controller's run-time limit of 100 min`

A Home Assistant automation can notify on every change of this entity away from "OK".

### What differs from the old controller

| Old controller | This configuration |
|---|---|
| Any number of valves at once | One; opening a valve closes the other first |
| A valve opened at once | After the checks, about 1.5 s with the relay open; switching between valves takes a little longer |
| Nodes polled every 5 to 5.6 s, the switch registers only | Every 5 s idle, every second while watering, all 14 registers |
| A missing node probed on every update | Left alone for 70 s, then once a minute while no valve is open |
| No run-time limit in the controller | 100 min |
| The web page switches valves directly | Through the same rules |
| Rebooted after 15 min without Home Assistant | Does not reboot for that (`reboot_timeout: 0s` in `api`); closes a running valve instead. Without Wi-Fi it still reboots after 15 min, ESPHome's default |

## Tests

`make controller-test` builds and runs them; `make firmware-test` runs them after the node's tests,
and `make verify-changes` runs those for any change under `firmware/`. The supervisor and four
simulated nodes share one simulated cable: each byte takes 1.04 ms, a node answers after
3.5 characters of silence as on the board, and relay, transformer and solenoids are levels. A node
can be cut off, lose only its answers, send damaged answers, restart, or have a shorted triac, a
dead triac or an open wire.

| Test | Checks |
|---|---|
| Start, open and close, one closes the other | Make safe after a start; timing of relay and valve; never two outputs commanded open, never two watering |
| Shorted triac, open wire, dead triac, no 24 VAC, 24 VAC lost while watering, with one supervised output | Refused or closed with the right message; a shorted valve waters for less than a second during the check |
| Triac that fails, node that falls silent, node that restarts while watering | Relay open within 3 s |
| Silent node | Opening refused; not asked for 70 s, then one probe (three attempts) a minute; found again |
| Node that hears but is not heard | Its valve stays commanded open until its own timeout; nothing else opens in that time, also after taking its valve out of service |
| Withdrawn or replaced at every moment of the opening sequence, 20 ms apart | Nothing left open, never two commanded open, an open command that went out is closed within 100 ms |
| Back in service during the check, fault on another node while opening | The check covers the node; the 3 s count from the last complete check |
| Welded relay, unconfirmed close, run-time limit, Home Assistant away, 12 V missing, firmware update | As in the table above |
| Damaged answers, bus timing, the clock's wrap after 49.7 days | Retries carry them; pauses and timeouts; timers across the wrap |
| Dev board without relay, one node present | The same rules with 24 VAC always on the cable |
| Fault while switching: a triac shorts, then the open valve is closed or replaced at every moment up to the deadline, 100 ms apart | Relay open within 3.3 s of the short; the next valve never commanded open |
| Back in service while opening and while watering | No command to open goes out; the running round covers it |
| Dev board, switching from a valve whose triac shorted while it was open | The next valve never opens |
| Silent node out of service while watering, then another valve asked for | Refused; the relay opens |
| Main loop stalls while the node confirms a close | The relay opens at once when it runs again; the late answer does not hold it closed |

`make selftest` builds the supervisor without its check of the other valves and expects the tests to
fail. While writing them, three more changes were tried by hand, each undone afterwards, and each
was caught: requests that went out after their state ended, no wait for nodes that fell silent, and
an opening sequence that ignored a withdrawn request.

What the simulation does not cover: the ESPHome part (UART, pins, interrupt, entities, the timer
that opens the relay when the main loop stops, the wait for the nodes before an update), the
transceiver's direction switching, Wi-Fi, the module's watchdog and real timing of the main loop.
The ESPHome part and the transceiver are tried on the dev board and at the bring-up.

## Review

Codex reviewed the component, the configuration and the tests on 2026-12-18 and reported 6 findings
of high, 7 of medium and 4 of low severity, plus weak tests. Each was checked against the code.

| Finding | Result |
|---|---|
| A request dropped by a change of state was still sent: a command to open could go out after the decision to make safe | Right. Requests that have not gone out are dropped now; only one on the line is waited for |
| A valve withdrawn or replaced during opening was opened, checked and only then closed | Right. Withdrawn before the command went out: nothing opens. After: closed at once |
| A node that hears but is not heard keeps its valve open for up to 60 s; taking that valve out of service let another one open meanwhile | Right. No valve opens while any node fell silent less than 70 s ago |
| A valve brought back into service during the check was not checked | Right. The running check takes its node in |
| The 3 s while open counted from entering "open", not from the last complete check | Right. They count from the check before opening |
| A firmware update stops the main loop with the relay closed | Right. The update's start opens the relay and makes safe (`on_begin` in `irrigation.yaml`) |
| A lost answer of an abandoned request marked the node silent | Right. Only a request that used all its retries does |
| Closing writes to the open valve's node even if it fell silent | Kept: a command to close is harmless, and the alternative is to wait 60 s. The relay opens in any case when the node does not confirm |
| 12 V missing during the check before the relay closes still closed the relay | Right. Checked there too |
| 24 VAC lost between the check and the open valve's monitor reading | Right. The reading needs 24 VAC present |
| The 2 s after closing the relay counted from the end of the 0.5 s wait | Right. They count from closing the relay |
| ESPHome reboots after 15 min without Home Assistant or Wi-Fi | Right. For Home Assistant switched off; the supervisor decides instead. Without Wi-Fi the reboot stays |
| The out-of-service switch asks for no confirmation | Right, and not possible in ESPHome; see [Out of service](#out-of-service) |
| A log viewer counted as Home Assistant | Right. Only a client that subscribes to states counts |
| Offline sensors flickered at start | Right. Published once the first request ended |
| A missing bus voltage reading counted as 12 V present | Right. No reading, no valve |
| A silent node's waiting time could go wrong after 24.9 days | Right. Latched once reached |
| The tests counted watering outputs, not commanded ones; no node that only loses its answers; no change of request during opening; no wrap | Right. All added (table above) |

Codex (GPT-6.3 Astra) reviewed the changes again on 2026-12-18, at the owner's request: 4 findings of
high, 6 of medium and 4 of low severity. It confirmed most fixes above and found where they fell
short.

| Finding | Result |
|---|---|
| Closing or switching near the 3 s deadline postponed it: closing, release, the wait and the check had only their own timers | Right. The 3 s from the last correct check hold in every state until the relay opens |
| A valve taken back into service during opening, after the check, was not checked | Right. The check runs again if the command to open has not gone out; while watering the running round takes the node in |
| The start of a firmware update blocks the main loop before `on_begin` (ESPHome reads the update's header first, up to 105 s) | Right. A timer of its own opens the relay when the main loop stops for 1 s |
| Without a relay, the check after closing a valve read its monitor within the node's first window, which reports no fault yet | Right. The supervisor waits 0.5 s before every check, also without a relay |
| The update's `stop()` opened the relay but did not wait for the nodes to close, and said they had | Right. It waits up to 2 s for them; the message says "told to close" |
| A replaced valve during opening restarted the 2 s of the check | Right. They count from the relay closing; the 3 s above bound the rest |
| The 70 s after a node fell silent blocked opening only from idle, not switching | Right. Switching is refused as well |
| A late answer was taken before the deadlines were checked | Right. Deadlines first |
| Sending a frame could block without end (UART flush without a timeout) with the relay closed | Right. The relay is set before sending, the flush gives up after 100 ms, and the timer above covers the rest |
| The out-of-service state reached flash only at the next periodic sync (60 s) | Right. Written at once |
| A bus voltage reading that stopped coming stayed valid | Right. Older than 5 s counts as missing |
| Any API client that subscribes to states counts as Home Assistant | Right; documented (table above) |
| "Close the relay" where open was meant | Right. Corrected |
| The dev-board trial cannot switch between two real valves, and a fault there cannot stop a shorted triac | Right. Said in [Trial on a dev board](#trial-on-a-dev-board) |
| Tests: deadline only without a change of request, back in service only during the check, the update test let the supervisor run on, the dev-board switch with a working valve, a stall | Right. Tests added (table above); the update now waits for the nodes inside `stop()` itself |

## Build and flash

ESPHome 2026.11.2, pinned in `firmware/controller/Makefile` and fetched by `uvx`. The ESP32
toolchains compile natively on Apple silicon; no Docker or Rosetta is needed (the ESP8266 needed
them).

| Command | Result |
|---|---|
| `make controller-test` | The tests above |
| `make controller-bench` | The bench at `http://127.0.0.1:8486/`: the six valve switches, the relay, every node's outputs and monitors, faults to inject, what happened |
| `make controller-firmware` | Compiles `controller.yaml` and `devboard.yaml` under `build/controller/firmware/esphome/`, with `secrets.yaml` or else the example |
| `make controller-upload CONFIG=devboard DEVICE=/dev/cu.usbserial-…` | Builds and flashes; the first time over USB, then over Wi-Fi (`DEVICE` = the address, or left out) |

`firmware/controller/secrets.yaml` is copied from `secrets.example.yaml` and filled in: Wi-Fi, the
controller's fixed address, gateway and subnet mask. It stays out of git. The controller board
takes its first firmware through its USB-C socket.

## Trial on a dev board

Before the board exists, `devboard.yaml` runs the same rules on an ESP32 dev board (ESP32-DevKitC
or similar, pins in the file) in place of the D1 Mini, on the old RS485 adapter. It has no relay
and no 24 VAC sense: 24 VAC stays on the cable as today, so the monitors mean something all the
time and the checks run against them. A fault then tells the nodes to close, and the controller
cannot take 24 VAC off the cable: a shorted triac keeps watering until someone switches the
transformer off.

1. Flash the dev board over USB with `make controller-upload CONFIG=devboard DEVICE=<port>`.
2. Switch off the D1 Mini, so that only one controller is on the bus and on the network address.
3. Wire the dev board to the adapter where the D1 Mini was (`devboard.yaml`).
4. In Home Assistant, add the device ([below](#swap-in-home-assistant)).
5. Set the valves of nodes 2 to 4 out of service: those nodes are not built. Their valves cannot
   water, because their nodes are not there.
6. Wait 70 s after the start: nodes that did not answer at the start block opening that long.
7. Open and close "Garten Relais 1" from Home Assistant and from the script; watch "Irrigation
   fault", the monitor sensors and the node's LED. Asking for another valve shows that it is
   refused (out of service). Switching between two real valves needs a second node; the tests and
   the bench show it.

What the trial shows: the ESPHome part, the bus timing with the real node and adapter, the entity
names in Home Assistant. What it cannot show: the relay, the 24 VAC sense and the bus voltage; those
come with the board.

To go back: switch off the dev board, switch the D1 Mini on again.

## Swap in Home Assistant

The device keeps its name `garten-bewaesserung` and its entities keep their names. Home Assistant
still sees a new device, because the chip's MAC address is new, and it would give the new entities
IDs with a suffix (`switch.garten_relais_1_2`) while the old ones exist. Automations and scripts
refer to the IDs. So: delete the old ESPHome device in Home Assistant (Settings, Devices, ESPHome)
before adding the new one, or rename the new entities' IDs to the old ones afterwards. Check the
IDs in the "water everything" script and the timer automations once.

The old controller's configuration is not part of this repository; it stays as it is, to go back.

## Open points

| Point | Needed for | Who, when |
|---|---|---|
| A running valve without Home Assistant: close after 15 min (configured), or run to the 100 min limit | Configuration | Owner, before the trial |
| The ESPHome part on a chip: UART timing, entities, restore of the out-of-service switches, the wait for the nodes before an update | Trial | Dev board at the real bus |
| The timer that opens the relay when the main loop stops | Relay | Bring-up: block the loop for 2 s on purpose and watch the relay |
| Direction switching of the controller's transceiver (GPIO5) | Bring-up | Board |
| 24 VAC sense: three or more pulses in 100 ms count as present | Bring-up: count the pulses with and without 24 VAC | Board |
| Bus voltage: the reading against a multimeter; 9 V as the lower limit | Bring-up | Board |
| Time until the watchdog restarts a hung module with this firmware | Relay ([`controller-spec.md`](controller-spec.md#open-points)) | Bring-up |
| Confirmation for the out-of-service switch | Out of service | A dashboard card in Home Assistant, if wanted |
