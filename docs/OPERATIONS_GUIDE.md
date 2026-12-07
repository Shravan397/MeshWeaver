# MeshWeaver Operations Guide

## 1. Purpose and current status

This guide covers local setup, node startup, monitoring, testing and
troubleshooting for the current MeshWeaver prototype.

The runtime currently uses asyncio UDP for peer communication. A reusable
production TCP transport, TLS, peer authentication and secure execution
isolation are not yet part of the runtime.

## 2. Requirements

- Python 3.10 or newer.
- Git and pip.
- Windows, Linux or macOS.
- A terminal opened at the repository root.

The core package has no mandatory third-party runtime dependencies. Development
and demonstration dependencies are optional extras.

## 3. Install

Clone the repository:

```bash
git clone https://github.com/Shravan397/MeshWeaver.git
cd MeshWeaver
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate on Windows Command Prompt:

```bat
.venv\Scripts\activate.bat
```

Activate on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install development tools:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

For the optional mid-review serialization demonstration, install cloudpickle:

```bash
python -m pip install -e ".[dev,mid-review]"
```

## 4. Start nodes

Start the first node:

```bash
python -m meshweaver --host 127.0.0.1 --port 9000
```

Open another terminal, activate the same virtual environment, then start a
second node with the first node as its bootstrap peer:

```bash
python -m meshweaver --host 127.0.0.1 --port 9001 --peer-host 127.0.0.1 --peer-port 9000 --ping
```

Use a different UDP port for every node on the same computer. Stop a node
with Ctrl+C.

## 5. Peer discovery and heartbeat

Nodes use PING/PONG messages to establish and refresh peer information.
Discovered peers are stored in the local in-memory PeerRegistry.

Default heartbeat settings:

| Setting | Default |
|---|---:|
| Heartbeat interval | 5 seconds |
| Heartbeat timeout | 15 seconds |

The heartbeat manager tracks pending requests and response timing. Peers that
do not respond within the configured timeout can be marked INACTIVE. These
records are in-memory and are not persisted across process restarts.

## 6. DHT

The runtime initializes KademliaDHT and handles FIND_NODE and NODES messages.
It synchronizes known registry peers into the DHT routing table and runs
periodic network lookups.

The current DHT implementation is located in
`src/meshweaver/network/dht.py`. A future package split should preserve its
existing tests and public interfaces.

## 7. Resource monitoring

The runtime collects local CPU and RAM snapshots. It sends available resource
information to peers through RESOURCE_UPDATE messages. Resource metadata can
then inform task scheduling.

The default resource update interval in the runtime is five seconds. This is
not a separate general-purpose gossip service yet.

## 8. Task processing

The current task subsystem includes a task model, in-memory queue, peer
scheduler, serializer and executor.

At a high level, the runtime supports:

1. Task submission through the CLI.
2. Queueing and dispatch coordination.
3. Selecting an eligible peer using known peer/resource metadata.
4. Sending task assignment messages through the current UDP runtime.
5. Executing a registered task handler on the receiving node.
6. Returning a task result message.
7. Updating task execution/result state.

Built-in handlers include:

- `echo` — returns the supplied payload.
- `sum` — calculates the sum of a list of numbers.
- `sha256` — calculates a SHA-256 digest for supplied text.

The CLI accepts task submissions in this form:

```bash
python -m meshweaver --host 127.0.0.1 --port 9000 --submit-task "sum:{\"numbers\":[1,2,3]}"
```

Use the task executor tests and runtime integration tests to verify exact
behaviour. Do not assume that the demonstration's TCP handshake is the
transport used by the production runtime.

## 9. Mid-review demonstration

Install the optional dependencies and run:

```bash
python -m scripts.mid_review_demo --nodes 10 --timeout 25
```

The demo launches local processes, performs its local network audit and runs
the serialized callable check. It is a controlled demonstration and does not
establish secure arbitrary-code execution or general multi-host readiness.

## 10. Validation

Run lint and the full test suite:

```bash
ruff check .
python -m pytest -q
```

For a focused runtime test:

```bash
python -m pytest -q tests/test_peer_runtime_integration.py -v
```

## 11. Troubleshooting

- **Address already in use:** choose a different UDP port or stop the process
  already using that port.
- **Peer not discovered:** confirm both processes are running, the bootstrap
  host/port is correct and local firewall rules permit UDP traffic.
- **Peer becomes INACTIVE:** inspect heartbeat logs, endpoint configuration
  and process availability.
- **Serialization demo cannot import cloudpickle:** install the
  `mid-review` optional dependency group.
- **Tests fail after a module move:** search for stale imports in source,
  tests, scripts and documentation before changing the implementation again.

## 12. Security warning

Cloudpickle deserialization can execute arbitrary code. Only use serialized
callables between trusted processes in a controlled environment. Do not accept
serialized callables from unknown peers. A safe deployment needs authentication,
authorization, transport security, execution isolation and resource limits.
