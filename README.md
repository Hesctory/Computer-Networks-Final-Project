# Estufa Inteligente — GreenCtl

Reference implementation of the **Smart Greenhouse** (`proposta_estufa_pt.md`) using the
**GreenCtl** application-layer protocol (`protocolo_pt.md`). Pure Python 3, standard library
only. The system is simulated as several processes communicating over `127.0.0.1`.

## Components

| Process            | Role                                                                 |
|--------------------|---------------------------------------------------------------------|
| `manager.py`       | GreenCtl **server**: registers components, stores last readings, drives actuators via hysteresis, answers client queries/config. TCP port 5000. |
| `sensor.py`        | Sensor (temperature / soil_moisture / co2). Reports a reading every 1 s. |
| `actuator.py`      | Actuator (heater / cooler / irrigation / injector). Turned ON/OFF by the manager. |
| `client.py`        | Interactive operator: query readings, configure min/max limits.     |
| `environment.py`   | **Physical-world simulator** (not GreenCtl). UDP port 6000.         |
| `launch.py`        | Starts everything except the client.                                 |

## GreenCtl on the wire

```
| PROTO_ID (2) | MSG_TYPE (1) | PAYLOAD_LEN (2) | JSON ... \n |
   0x4743 "GC"      0x01..0x09   big-endian uint16
```

`PAYLOAD_LEN` counts the JSON bytes **including** the trailing `\n`. Framing is driven by
`PAYLOAD_LEN` (the `\n` is a human-readable delimiter). See `greenctl/protocol.py`.

Message types: `REGISTER` 0x01, `REGISTER_OK` 0x02, `SENSOR_DATA` 0x03, `ACTUATOR_CMD` 0x04,
`ACTUATOR_ACK` 0x05, `CLIENT_QUERY` 0x06, `CLIENT_RESPONSE` 0x07, `CONFIG_LIMITS` 0x08,
`CONFIG_ACK` 0x09.

## Architecture note (important for the report)

GreenCtl is strictly the **network/control plane**: sensor ↔ manager ↔ actuator ↔ client.
To make the control loop *reactive* (heater ON actually warms the air), an **Environment
Simulator** models physical reality. Sensors and actuators talk to it over a **separate,
trivial UDP side-channel** (`READ <var>` / `STATE <id> <type> <ON|OFF>`) that is **not** part
of GreenCtl. This keeps the protocol implementation faithful to the spec while enabling a
closed-loop demonstration.

## Requirements

- **Python 3.8 or newer** (developed and tested on CPython 3.10, Ubuntu 22.04 — see
  `../ENVIRONMENT.md`).
- **No third-party dependencies** — only the Python standard library is used, so there is
  nothing to `pip install`.

## Installation

There is no build or dependency step. Obtain the project files and enter the application
directory from the repository root:

```bash
cd greenhouse
```

## Run it

From the `greenhouse/` directory, start all components in one terminal:

```bash
python3 launch.py           # starts environment, manager, 3 sensors, 4 actuators
```

In a second terminal, start the interactive client:

```bash
python3 client.py           # query readings / configure limits
```

Press **Ctrl-C** in the launcher terminal to stop every component.

### Running components individually (optional)

Instead of `launch.py` you can start each process by hand — this shows the unique-id
requirement directly. Start `environment.py` and `manager.py` first, then the components
(`<unique-id> <type>`):

```bash
python3 environment.py
python3 manager.py
python3 sensor.py   TEMP_01   temperature     # type: temperature | soil_moisture | co2
python3 actuator.py HEATER_01 heater           # type: heater | cooler | irrigation | injector
```

### Demo (closed loop + hysteresis)

In the client choose **2) Configure** and set `temperature` `max` *below* the current reading
(e.g. min 10, max 18). Watch the manager log: `COOLER_01 ON`, the temperature falls, and once
it drops past the deadband `COOLER_01 OFF`. Raise `min` above the current reading to trigger
`HEATER_01`. Same idea for `soil_moisture` (irrigation) and `co2` (injector).

Choose **1) Query** and pick `temperature`, `soil_moisture`, or `co2` from the list to get
that sensor's last stored reading.

## Tunables

All in `greenctl/messages.py`: ports, `DEFAULT_LIMITS`, `HYSTERESIS_DEADBAND`. Physics
(drift, actuator strength, noise, ambient/start values) in `environment.py`.
