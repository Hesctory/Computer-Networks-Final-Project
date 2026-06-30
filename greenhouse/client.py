"""Interactive client.

Lets an operator (1) query the last reading of any sensor and (2) configure the
min/max limits of any controlled variable. Talks GreenCtl to the manager.

Usage: python client.py
"""

from __future__ import annotations

import socket

from greenctl import messages
from greenctl.protocol import recv_message, send_message

MENU = """
GreenCtl client
  1) Query a sensor's last reading
  2) Configure variable limits (min/max)
  3) Quit
> """

# The three controlled variables, in menu order, with the conventional sensor id
# used by launch.py. CLIENT_QUERY addresses sensors by id, so we map the chosen
# variable to its sensor id here (no protocol change needed).
VARIABLES = [
    ("temperature", "TEMP_01"),
    ("soil_moisture", "SOIL_01"),
    ("co2", "CO2_01"),
]


def choose_variable(prompt: str) -> int | None:
    """Show the temperature/soil/co2 list and return the chosen index, or None."""
    print(prompt)
    for i, (variable, _) in enumerate(VARIABLES, start=1):
        print(f"  {i}) {variable}")
    choice = input("> ").strip()
    if choice in {"1", "2", "3"}:
        return int(choice) - 1
    print("  invalid choice")
    return None


def query(conn: socket.socket) -> None:
    """Ask the manager for the last reading of the chosen sensor and print it."""
    idx = choose_variable("Which sensor?")
    if idx is None:
        return
    sensor_id = VARIABLES[idx][1]
    send_message(conn, messages.CLIENT_QUERY, {"sensor_id": sensor_id})
    msg = recv_message(conn)
    if not msg:
        print("no response (connection closed)")
        return
    p = msg[1]
    if p.get("value") is None:
        print(f"  no reading available for {sensor_id} ({p.get('error', 'n/a')})")
    else:
        print(f"  {p['sensor_id']} = {p['value']} {p.get('unit', '')} "
              f"(t={p.get('timestamp')})")


def configure(conn: socket.socket) -> None:
    """Send new min/max limits for the chosen variable to the manager."""
    idx = choose_variable("Which variable?")
    if idx is None:
        return
    variable = VARIABLES[idx][0]
    try:
        min_value = float(input("min: ").strip())
        max_value = float(input("max: ").strip())
    except ValueError:
        print("  invalid number")
        return
    if min_value >= max_value:
        print("  min must be less than max")
        return
    send_message(conn, messages.CONFIG_LIMITS, {
        "variable": variable,
        "min_value": min_value,
        "max_value": max_value,
        "unit": messages.SENSOR_UNITS.get(variable, ""),
    })
    msg = recv_message(conn)
    if msg:
        p = msg[1]
        if p.get("status") == "success":
            print(f"  OK: {p['variable']} min={p['min_value']} max={p['max_value']}")
        else:
            print(f"  error configuring {variable}")


def main() -> None:
    """Connect to the manager and run the interactive query/configure menu."""
    conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    conn.connect((messages.HOST, messages.MANAGER_PORT))
    print(f"connected to manager at {messages.HOST}:{messages.MANAGER_PORT}")
    try:
        while True:
            choice = input(MENU).strip()
            if choice == "1":
                query(conn)
            elif choice == "2":
                configure(conn)
            elif choice == "3":
                break
            else:
                print("  pick 1, 2, or 3")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        conn.close()


if __name__ == "__main__":
    main()
