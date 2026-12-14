# How to Run MeshWeaver

## Requirements

- Windows 10 or later for the one-click demonstration.
- Python 3.10 or newer.
- A repository virtual environment is optional but recommended.

## Setup

```bat
cd /d "C:\D Drive\MeshWeaver"
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## One-click ten-node launch

Double-click:

```text
LAUNCH_MESHWEAVER_10_NODES.cmd
```

This opens ten separate CMD dashboards. Node 01 is the coordinator and Nodes 02-10
are workers. Each process has its own UDP endpoint and runtime-assigned TCP endpoint.

Alternatively, use:

```bat
OPEN_MESHWEAVER_DASHBOARD.cmd
RUN_MESHWEAVER_DEMO.cmd
```

Stop the session with:

```bat
STOP_MESHWEAVER_10_NODES.cmd
```

The stop command terminates only the CMD process trees recorded by the launcher.

## Submit tasks

Tasks can be submitted on startup:

```bat
.venv\Scripts\python.exe -m meshweaver --host 127.0.0.1 --port 9200 --role coordinator --submit-task "sum:{""numbers"":[1,2,3]}" --peer-host 127.0.0.1 --peer-port 9000 --ping
```

Repeat `--submit-task` for multiple workloads:

```text
sum:{"numbers":[1,2,3]}
factorial:{"number":6}
prime:{"number":29}
transform:{"text":"MeshWeaver","mode":"upper"}
sha256:{"text":"meshweaver"}
```

## Run a single node

```bat
.venv\Scripts\python.exe -m meshweaver --host 127.0.0.1 --port 9000 --role coordinator
```

Join another node:

```bat
.venv\Scripts\python.exe -m meshweaver --host 127.0.0.1 --port 9001 --role worker --peer-host 127.0.0.1 --peer-port 9000 --ping
```

## Unattended acceptance

```bat
.venv\Scripts\python.exe scripts\dev\run_meshweaver_cluster_acceptance.py --nodes 10 --timeout 90 --failure-observation 8
```

## Tests and package

```bat
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m compileall -q src tests scripts
.venv\Scripts\python.exe scripts\dev\run_release_readiness_audit.py
.venv\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
```

## Troubleshooting

- Port already in use: choose a different UDP port or stop the occupying process.
- Node not discovered: verify bootstrap host/port and local UDP firewall rules.
- TCP task failure: verify the peer's advertised TCP port and firewall rules.
- Worker inactive: inspect heartbeat logs and process availability.
- Serialized tasks rejected: configure matching trusted peer entries and HMAC keys.
