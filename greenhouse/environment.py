"""Environment Simulator — models the *physical* greenhouse world.

This is deliberately NOT part of the GreenCtl protocol. GreenCtl is the network/
control plane (sensor <-> manager <-> actuator <-> client). This simulator stands
in for physical reality: the air actually warming when the heater runs, the soil
drying out over time, plants consuming CO2, etc.

It exposes a trivial line-based UDP API on ENV_PORT:

    READ <variable>            -> "<value>"        (current true value + noise)
    STATE <actuator_id> <type> <ON|OFF>  -> "OK"   (toggle an actuator's effect)

Sensors poll READ once per second; actuators push STATE whenever the manager
turns them on/off. A background thread integrates natural drift + active actuator
effects every TICK seconds.
"""

from __future__ import annotations

import random
import socket
import threading
import time

from greenctl import messages

TICK = 0.5  # seconds between physics updates

# Ambient values the environment naturally drifts toward when nothing acts.
AMBIENT = {"temperature": 15.0, "soil_moisture": 30.0, "co2": 450.0}

# Starting state — within the default limits so the demo begins "in control".
START = {"temperature": 22.0, "soil_moisture": 55.0, "co2": 800.0}

# Per-tick pull toward ambient (natural drift) as a fraction of the gap.
DRIFT_RATE = {"temperature": 0.02, "soil_moisture": 0.03, "co2": 0.02}

# Per-tick magnitude an active actuator applies to its variable.
ACTUATOR_STRENGTH = {
    "temperature": 0.8,   # heater (+) / cooler (-)
    "soil_moisture": 1.5,  # irrigation (+)
    "co2": 25.0,           # injector (+)
}

# Sensor read noise (gaussian sigma) per variable.
NOISE_SIGMA = {"temperature": 0.1, "soil_moisture": 0.3, "co2": 5.0}


class Environment:
    def __init__(self) -> None:
        self.state = dict(START)
        # actuator_id -> (variable, direction) for actuators currently ON.
        self.active = {}
        self.lock = threading.Lock()

    def step(self) -> None:
        with self.lock:
            for var, value in self.state.items():
                # Natural drift toward ambient.
                value += (AMBIENT[var] - value) * DRIFT_RATE[var]
                # Active actuator effects.
                for actuator_var, direction in self.active.values():
                    if actuator_var != var:
                        continue
                    strength = ACTUATOR_STRENGTH[var]
                    value += strength if direction == "raise" else -strength
                self.state[var] = value

    def read(self, var: str) -> float | None:
        with self.lock:
            base = self.state.get(var)
        if base is None:
            return None
        return base + random.gauss(0, NOISE_SIGMA.get(var, 0.0))

    def set_state(self, actuator_id: str, actuator_type: str, on: bool) -> None:
        effect = messages.ACTUATOR_EFFECTS.get(actuator_type)
        if effect is None:
            return
        with self.lock:
            if on:
                self.active[actuator_id] = effect
            else:
                self.active.pop(actuator_id, None)


def _physics_loop(env: Environment, stop: threading.Event) -> None:
    while not stop.is_set():
        env.step()
        time.sleep(TICK)


def handle(env: Environment, sock: socket.socket) -> None:
    while True:
        data, addr = sock.recvfrom(1024)
        parts = data.decode("utf-8").strip().split()
        if not parts:
            continue
        cmd = parts[0].upper()
        if cmd == "READ" and len(parts) == 2:
            value = env.read(parts[1])
            reply = "ERR" if value is None else f"{value:.3f}"
            sock.sendto(reply.encode("utf-8"), addr)
        elif cmd == "STATE" and len(parts) == 4:
            _, actuator_id, actuator_type, on = parts
            env.set_state(actuator_id, actuator_type, on.upper() == "ON")
            sock.sendto(b"OK", addr)
        else:
            sock.sendto(b"ERR", addr)


def main() -> None:
    env = Environment()
    stop = threading.Event()
    threading.Thread(target=_physics_loop, args=(env, stop), daemon=True).start()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((messages.HOST, messages.ENV_PORT))
    print(f"[environment] physics bus on udp://{messages.HOST}:{messages.ENV_PORT}", flush=True)
    try:
        handle(env, sock)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        sock.close()


if __name__ == "__main__":
    main()
