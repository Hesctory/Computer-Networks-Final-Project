# Development & Execution Environment

This document specifies the operating system and the language interpreter used to
develop and run the **Estufa Inteligente / GreenCtl** project.

## Operating System

- **OS:** Ubuntu 22.04.5 LTS
- **Kernel:** Linux 6.8.0-124-generic

## Interpreter

The project is written in **pure Python 3** using only the standard library
(no third-party runtime dependencies).

- **Language:** Python 3 (interpreted — no compilation step)
- **Interpreter:** CPython 3.10.12
- **Interpreter path:** `/usr/bin/python3`

> The code targets Python 3.10+. It uses only standard-library modules
> (`socket`, `threading`, `struct`, `json`, `subprocess`, etc.), so any CPython
> 3.8 or newer should run it without changes.

## How to run

From the `greenhouse/` directory:

```bash
python3 launch.py     # starts environment, manager, 3 sensors, 4 actuators
python3 client.py     # in a second terminal: query / configure
```

Tests:

```bash
python3 -m pytest tests/ -v
```
