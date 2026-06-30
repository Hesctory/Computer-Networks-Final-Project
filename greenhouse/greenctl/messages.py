"""GreenCtl protocol constants: message types, magic id, ports, defaults.

This module is the single source of truth for the wire-level constants and the
simulation tunables (network endpoints, default limits, hysteresis deadband).
"""

# --- Protocol header ---------------------------------------------------------

PROTO_ID = 0x4743          # magic identifier, ASCII "GC"
HEADER_FORMAT = ">HBH"     # PROTO_ID (2) | MSG_TYPE (1) | PAYLOAD_LEN (2), big-endian
HEADER_SIZE = 5

# --- Message types (MSG_TYPE) ------------------------------------------------

REGISTER = 0x01            # Sensor/Actuator -> Manager
REGISTER_OK = 0x02         # Manager -> Sensor/Actuator
SENSOR_DATA = 0x03         # Sensor -> Manager (every 1s)
ACTUATOR_CMD = 0x04        # Manager -> Actuator (turn ON/OFF)
ACTUATOR_ACK = 0x05        # Actuator -> Manager
CLIENT_QUERY = 0x06        # Client -> Manager
CLIENT_RESPONSE = 0x07     # Manager -> Client
CONFIG_LIMITS = 0x08       # Client -> Manager
CONFIG_ACK = 0x09          # Manager -> Client

MSG_NAMES = {
    REGISTER: "REGISTER",
    REGISTER_OK: "REGISTER_OK",
    SENSOR_DATA: "SENSOR_DATA",
    ACTUATOR_CMD: "ACTUATOR_CMD",
    ACTUATOR_ACK: "ACTUATOR_ACK",
    CLIENT_QUERY: "CLIENT_QUERY",
    CLIENT_RESPONSE: "CLIENT_RESPONSE",
    CONFIG_LIMITS: "CONFIG_LIMITS",
    CONFIG_ACK: "CONFIG_ACK",
}

# --- Network endpoints -------------------------------------------------------

HOST = "127.0.0.1"
MANAGER_PORT = 5000        # GreenCtl TCP server (manager)
ENV_PORT = 6000            # Environment simulator UDP "physics bus"

# --- Controlled variables ----------------------------------------------------

# Maps each sensor type to its physical unit.
SENSOR_UNITS = {
    "temperature": "celsius",
    "soil_moisture": "percent",
    "co2": "ppm",
}

# Maps each actuator type to (variable it affects, direction it pushes).
# direction "raise" -> increases the variable; "lower" -> decreases it.
ACTUATOR_EFFECTS = {
    "heater": ("temperature", "raise"),
    "cooler": ("temperature", "lower"),
    "irrigation": ("soil_moisture", "raise"),
    "injector": ("co2", "raise"),
}

# Default min/max limits per variable; overridable at runtime via CONFIG_LIMITS.
DEFAULT_LIMITS = {
    "temperature": {"min": 18.0, "max": 26.0},
    "soil_moisture": {"min": 40.0, "max": 70.0},
    "co2": {"min": 600.0, "max": 1000.0},
}

# Hysteresis deadband applied around the threshold to avoid actuator chatter.
HYSTERESIS_DEADBAND = {
    "temperature": 1.0,
    "soil_moisture": 3.0,
    "co2": 50.0,
}
