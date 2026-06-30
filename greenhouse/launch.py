"""Launcher — start the whole simulated greenhouse on localhost.

Spawns, as separate processes:
  - environment simulator (UDP physics bus)
  - manager (GreenCtl TCP server)
  - 3 sensors (temperature, soil_moisture, co2)
  - 4 actuators (heater, cooler, irrigation, injector)

Each child's stdout is prefixed with its name and streamed to this terminal.
The interactive client is started separately:  python client.py

Stop everything with Ctrl-C.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

COMPONENTS = [
    ("environment", [PY, "environment.py"]),
    ("manager", [PY, "manager.py"]),
    ("TEMP_01", [PY, "sensor.py", "TEMP_01", "temperature"]),
    ("SOIL_01", [PY, "sensor.py", "SOIL_01", "soil_moisture"]),
    ("CO2_01", [PY, "sensor.py", "CO2_01", "co2"]),
    ("HEATER_01", [PY, "actuator.py", "HEATER_01", "heater"]),
    ("COOLER_01", [PY, "actuator.py", "COOLER_01", "cooler"]),
    ("IRRIG_01", [PY, "actuator.py", "IRRIG_01", "irrigation"]),
    ("INJECT_01", [PY, "actuator.py", "INJECT_01", "injector"]),
]


def pump(name: str, proc: subprocess.Popen) -> None:
    for line in iter(proc.stdout.readline, b""):
        sys.stdout.write(line.decode("utf-8", "replace"))
        sys.stdout.flush()


def main() -> None:
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    procs = []
    for name, cmd in COMPONENTS:
        proc = subprocess.Popen(
            cmd, cwd=HERE, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        procs.append((name, proc))
        threading.Thread(target=pump, args=(name, proc), daemon=True).start()
        # Let environment + manager bind their sockets before clients connect.
        time.sleep(1.0 if name in ("environment", "manager") else 0.2)

    print("\n[launch] all components started. Run `python client.py` in another "
          "terminal. Ctrl-C to stop.\n", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[launch] shutting down...", flush=True)
    finally:
        for _, proc in reversed(procs):
            proc.send_signal(signal.SIGINT)
        for _, proc in reversed(procs):
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
