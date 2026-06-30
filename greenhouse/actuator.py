"""Actuator process.

Usage: python actuator.py <id> <type>
  type: heater | cooler | irrigation | injector

Connects to the manager, registers, then waits for ACTUATOR_CMD messages. On
each command it updates its local state, tells the Environment Simulator (UDP)
to apply/remove its physical effect, and replies with ACTUATOR_ACK.
"""

import socket
import sys

from greenctl import messages
from greenctl.protocol import recv_message, send_message


def main() -> None:
    """Register with the manager, then apply ACTUATOR_CMD commands as they arrive."""
    if len(sys.argv) < 3:
        print("usage: python actuator.py <id> <type>", file=sys.stderr)
        sys.exit(1)
    actuator_id = sys.argv[1]
    actuator_type = sys.argv[2]
    if actuator_type not in messages.ACTUATOR_EFFECTS:
        print(f"unknown actuator type: {actuator_type}", file=sys.stderr)
        sys.exit(1)

    conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    conn.connect((messages.HOST, messages.MANAGER_PORT))
    send_message(conn, messages.REGISTER, {
        "component_type": "actuator",
        "id": actuator_id,
        "type": actuator_type,
    })
    msg = recv_message(conn)
    if not msg or msg[0] != messages.REGISTER_OK:
        print(f"[{actuator_id}] registration failed", flush=True)
        return
    print(f"[{actuator_id}] registered ({actuator_type}), waiting for commands", flush=True)

    env_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    state = "OFF"
    try:
        while True:
            msg = recv_message(conn)
            if msg is None:
                break
            msg_type, payload = msg
            if msg_type != messages.ACTUATOR_CMD:
                continue
            state = "ON" if payload.get("action", "").upper() == "ON" else "OFF"
            env_sock.sendto(
                f"STATE {actuator_id} {actuator_type} {state}".encode("utf-8"),
                (messages.HOST, messages.ENV_PORT),
            )
            print(f"[{actuator_id}] {state} ({payload.get('reason')})", flush=True)
            send_message(conn, messages.ACTUATOR_ACK, {
                "actuator_id": actuator_id,
                "status": "OK",
                "current_state": state,
            })
    except (KeyboardInterrupt, OSError):
        pass
    finally:
        conn.close()
        env_sock.close()


if __name__ == "__main__":
    main()
