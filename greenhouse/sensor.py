"""Sensor process.

Usage: python sensor.py <id> <type> [unit]
  type: temperature | soil_moisture | co2

Connects to the manager, registers (REGISTER -> REGISTER_OK), then every 1s
reads its variable from the Environment Simulator (UDP) and reports it to the
manager as SENSOR_DATA.
"""

from __future__ import annotations

import socket
import sys
import time

from greenctl import messages
from greenctl.protocol import recv_message, send_message


def read_env(env_sock: socket.socket, variable: str) -> float | None:
    """Ask the environment simulator for the current value of `variable`."""
    env_sock.sendto(f"READ {variable}".encode("utf-8"),
                    (messages.HOST, messages.ENV_PORT))
    data, _ = env_sock.recvfrom(1024)
    text = data.decode("utf-8").strip()
    return None if text == "ERR" else float(text)


def main() -> None:
    """Register with the manager, then stream a reading every second."""
    if len(sys.argv) < 3:
        print("usage: python sensor.py <id> <type> [unit]", file=sys.stderr)
        sys.exit(1)
    sensor_id = sys.argv[1]
    sensor_type = sys.argv[2]
    unit = sys.argv[3] if len(sys.argv) > 3 else messages.SENSOR_UNITS.get(sensor_type, "")

    conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    conn.connect((messages.HOST, messages.MANAGER_PORT))
    send_message(conn, messages.REGISTER, {
        "component_type": "sensor",
        "id": sensor_id,
        "unit": unit,
        "type": sensor_type,
    })
    msg = recv_message(conn)
    if not msg or msg[0] != messages.REGISTER_OK:
        print(f"[{sensor_id}] registration failed", flush=True)
        return
    print(f"[{sensor_id}] registered ({sensor_type}), streaming every 1s", flush=True)

    env_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    env_sock.settimeout(1.0)
    try:
        while True:
            try:
                value = read_env(env_sock, sensor_type)
            except (socket.timeout, ValueError):
                value = None
            if value is not None:
                send_message(conn, messages.SENSOR_DATA, {
                    "sensor_id": sensor_id,
                    "value": round(value, 3),
                    "timestamp": int(time.time()),
                })
            time.sleep(1.0)
    except (KeyboardInterrupt, OSError):
        pass
    finally:
        conn.close()
        env_sock.close()


if __name__ == "__main__":
    main()
