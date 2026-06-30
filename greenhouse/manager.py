"""Manager — the GreenCtl server.

Responsibilities (per the proposal's functional requirements):
  3.1 accept sensor/actuator connections and register them
  3.2 receive every sensor reading and store the last value
  3.3 drive actuators (with hysteresis) to keep variables within min/max limits
  3.4 answer client queries with the last reading of any sensor
  +   accept client limit configuration (CONFIG_LIMITS)

One thread per accepted TCP connection. Shared registries are guarded by a lock.
"""

from __future__ import annotations

import copy
import socket
import threading
import time

from greenctl import messages
from greenctl.protocol import ProtocolError, recv_message, send_message


class Manager:
    def __init__(self) -> None:
        # sensor_id -> {"type", "unit", "value", "timestamp"}
        self.sensors = {}
        # actuator_id -> {"type", "state", "conn", "send_lock"}
        self.actuators = {}
        # variable -> {"min", "max"} (starts from defaults, mutable via client)
        self.limits = copy.deepcopy(messages.DEFAULT_LIMITS)
        self.lock = threading.Lock()

    # --- registration --------------------------------------------------------

    def register(self, payload: dict, conn: socket.socket) -> bool:
        ctype = payload.get("component_type")
        cid = payload.get("id")
        if ctype == "sensor":
            with self.lock:
                self.sensors[cid] = {
                    "type": payload.get("type"),
                    "unit": payload.get("unit", messages.SENSOR_UNITS.get(payload.get("type"), "")),
                    "value": None,
                    "timestamp": None,
                }
            print(f"[manager] sensor registered: {cid} ({payload.get('type')})", flush=True)
        elif ctype == "actuator":
            with self.lock:
                self.actuators[cid] = {
                    "type": payload.get("type"),
                    "state": "OFF",
                    "conn": conn,
                    "send_lock": threading.Lock(),
                }
            print(f"[manager] actuator registered: {cid} ({payload.get('type')})", flush=True)
        else:
            return False
        send_message(conn, messages.REGISTER_OK,
                     {"status": "success", "message": "Component registered"})
        return True

    # --- sensor data + control loop -----------------------------------------

    def on_sensor_data(self, payload: dict) -> None:
        sid = payload.get("sensor_id")
        with self.lock:
            if sid not in self.sensors:
                return
            self.sensors[sid]["value"] = payload.get("value")
            self.sensors[sid]["timestamp"] = payload.get("timestamp")
            variable = self.sensors[sid]["type"]
        print(f"[manager] reading {sid} = {payload.get('value'):.2f}", flush=True)
        self.control(variable)

    def control(self, variable: str) -> None:
        """Decide actuator states for `variable` using hysteresis, then act."""
        with self.lock:
            value = self._last_value_for(variable)
            if value is None:
                return
            limits = self.limits.get(variable)
            if not limits:
                return
            deadband = messages.HYSTERESIS_DEADBAND.get(variable, 0.0)
            decisions = self._decide(variable, value, limits, deadband)

        for actuator_id, desired, reason in decisions:
            self._apply(actuator_id, desired, reason)

    def _last_value_for(self, variable: str) -> float | None:
        for s in self.sensors.values():
            if s["type"] == variable and s["value"] is not None:
                return s["value"]
        return None

    def _decide(self, variable: str, value: float, limits: dict,
                deadband: float) -> list[tuple[str, str, str]]:
        """Return [(actuator_id, desired_state, reason), ...] for this variable.

        Hysteresis:
          raising actuator: ON when value < min, OFF when value > min + deadband
          lowering actuator: ON when value > max, OFF when value < max - deadband
        Only emits a decision when the desired state differs from current state.
        """
        decisions = []
        for aid, a in self.actuators.items():
            effect = messages.ACTUATOR_EFFECTS.get(a["type"])
            if not effect or effect[0] != variable:
                continue
            direction = effect[1]
            current = a["state"]
            if direction == "raise":
                if value < limits["min"] and current == "OFF":
                    decisions.append((aid, "ON", f"{variable}_below_min"))
                elif value > limits["min"] + deadband and current == "ON":
                    decisions.append((aid, "OFF", f"{variable}_recovered"))
            else:  # lower
                if value > limits["max"] and current == "OFF":
                    decisions.append((aid, "ON", f"{variable}_above_max"))
                elif value < limits["max"] - deadband and current == "ON":
                    decisions.append((aid, "OFF", f"{variable}_recovered"))
        return decisions

    def _apply(self, actuator_id: str, desired: str, reason: str) -> None:
        with self.lock:
            a = self.actuators.get(actuator_id)
            if not a:
                return
            conn = a["conn"]
            send_lock = a["send_lock"]
        print(f"[manager] -> {actuator_id} {desired} ({reason})", flush=True)
        try:
            with send_lock:
                send_message(conn, messages.ACTUATOR_CMD,
                             {"actuator_id": actuator_id, "action": desired, "reason": reason})
        except OSError as exc:
            print(f"[manager] failed to command {actuator_id}: {exc}", flush=True)

    def on_actuator_ack(self, payload: dict) -> None:
        aid = payload.get("actuator_id")
        with self.lock:
            if aid in self.actuators:
                self.actuators[aid]["state"] = payload.get("current_state", self.actuators[aid]["state"])
        print(f"[manager] ack {aid} -> {payload.get('current_state')}", flush=True)

    # --- client requests -----------------------------------------------------

    def on_client_query(self, payload: dict, conn: socket.socket) -> None:
        sid = payload.get("sensor_id")
        with self.lock:
            s = self.sensors.get(sid)
            response = None if s is None else {
                "sensor_id": sid,
                "value": s["value"],
                "timestamp": s["timestamp"],
                "unit": s["unit"],
            }
        if response is None:
            response = {"sensor_id": sid, "value": None, "timestamp": None,
                        "unit": None, "error": "unknown_sensor"}
        send_message(conn, messages.CLIENT_RESPONSE, response)

    def on_config_limits(self, payload: dict, conn: socket.socket) -> None:
        variable = payload.get("variable")
        error = None
        with self.lock:
            if variable not in self.limits:
                error = "unknown_variable"
            else:
                # Apply against the current limits so a partial update (only min
                # or only max) is still validated as a whole.
                new_min = payload.get("min_value")
                new_max = payload.get("max_value")
                if new_min is None:
                    new_min = self.limits[variable]["min"]
                if new_max is None:
                    new_max = self.limits[variable]["max"]
                if new_min >= new_max:
                    error = "min_must_be_less_than_max"
                else:
                    self.limits[variable]["min"] = new_min
                    self.limits[variable]["max"] = new_max
                    limits = dict(self.limits[variable])
        if error is None:
            print(f"[manager] limits {variable} = {limits}", flush=True)
            send_message(conn, messages.CONFIG_ACK,
                         {"status": "success", "variable": variable,
                          "min_value": limits["min"], "max_value": limits["max"]})
            self.control(variable)  # re-evaluate immediately against new limits
        else:
            print(f"[manager] rejected limits {variable}: {error}", flush=True)
            send_message(conn, messages.CONFIG_ACK,
                         {"status": "error", "variable": variable, "error": error})

    # --- connection handling -------------------------------------------------

    def handle_connection(self, conn: socket.socket, addr) -> None:
        try:
            first = recv_message(conn)
            if first is None:
                return
            msg_type, payload = first
            if msg_type == messages.REGISTER:
                self._serve_component(conn, payload)
            else:
                # Treat as a client (query/config) connection.
                self._serve_client(conn, (msg_type, payload))
        except (ProtocolError, OSError) as exc:
            print(f"[manager] connection {addr} error: {exc}", flush=True)
        finally:
            self._cleanup(conn)
            conn.close()

    def _serve_component(self, conn: socket.socket, register_payload: dict) -> None:
        if not self.register(register_payload, conn):
            return
        while True:
            msg = recv_message(conn)
            if msg is None:
                break
            msg_type, payload = msg
            if msg_type == messages.SENSOR_DATA:
                self.on_sensor_data(payload)
            elif msg_type == messages.ACTUATOR_ACK:
                self.on_actuator_ack(payload)

    def _serve_client(self, conn: socket.socket, first_msg: tuple[int, dict]) -> None:
        msg = first_msg
        while msg is not None:
            msg_type, payload = msg
            if msg_type == messages.CLIENT_QUERY:
                self.on_client_query(payload, conn)
            elif msg_type == messages.CONFIG_LIMITS:
                self.on_config_limits(payload, conn)
            msg = recv_message(conn)

    def _cleanup(self, conn: socket.socket) -> None:
        with self.lock:
            for aid, a in list(self.actuators.items()):
                if a["conn"] is conn:
                    del self.actuators[aid]
                    print(f"[manager] actuator disconnected: {aid}", flush=True)


def main() -> None:
    mgr = Manager()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((messages.HOST, messages.MANAGER_PORT))
    server.listen()
    print(f"[manager] GreenCtl server on tcp://{messages.HOST}:{messages.MANAGER_PORT}", flush=True)
    try:
        while True:
            conn, addr = server.accept()
            threading.Thread(target=mgr.handle_connection, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()


if __name__ == "__main__":
    main()
