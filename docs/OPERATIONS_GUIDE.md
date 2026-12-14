
# MeshWeaver Operations Guide

## 1. Purpose and current status

This guide covers local setup, node startup, monitoring, testing and troubleshooting for the current MeshWeaver prototype.

The runtime uses asyncio UDP and TCP transports. UDP handles peer discovery, heartbeat, DHT communication, resource updates and fallback task messages.

TCP is integrated into the runtime for task assignment and result delivery. The task executor prefers TCP when the destination peer's TCP endpoint is known. UDP is used when the destination peer's TCP endpoint is unavailable.

If a TCP send fails, the task is reset and requeued for a later dispatch attempt. The executor does not immediately retry that assignment over UDP.

TCP carries `TASK_ASSIGN` and `TASK_RESULT` messages. TCP ingress checks the claimed sender against the known peer registry and validates the observed remote IP address. These checks are not cryptographic peer authentication.

The default TCP listen port is `0`, allowing the operating system to assign an available port. The runtime advertises the active TCP port through peer heartbeat information.

Serialized task traffic can use HMAC-SHA256, replay protection and explicit
authorization. Optional TCP mutual TLS is available. Normal UDP control traffic
is not HMAC-authenticated and cloudpickle deserialization is not sandboxed.

## 2. Requirements

- Python 3.10 or newer.
- Git and pip.
- Windows, Linux or macOS.
- A terminal opened at the repository root.

The core package has no mandatory third-party runtime dependencies. Development and demonstration dependencies are optional extras.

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

For remote serialized-callable tasks and the optional mid-review serialization demonstration, install cloudpickle:

```bash
python -m pip install -e ".[dev,mid-review]"
```

## 4. Start nodes

Start the first node:

```bash
python -m meshweaver --host 127.0.0.1 --port 9000
```

Open another terminal, activate the same virtual environment, then start a second node with the first node as its bootstrap peer:

```bash
python -m meshweaver --host 127.0.0.1 --port 9001 --peer-host 127.0.0.1 --peer-port 9000 --ping
```

Use a different UDP port for every node on the same computer. Also ensure that configured TCP endpoints do not conflict.

The default TCP listen port is `0`, which lets the operating system assign an available port. The runtime advertises the active TCP port through peer heartbeat information.

Stop a node with Ctrl+C.

The runtime starts a TCP listener for task communication. Verify the advertised TCP endpoint and firewall settings when running nodes on different machines.

## 5. Peer discovery and heartbeat

Nodes use PING/PONG messages to establish and refresh peer information. Discovered peers are stored in the local in-memory `PeerRegistry`.

Default heartbeat settings:

| Setting | Default |
|---|---:|
| Heartbeat interval | 5 seconds |
| Heartbeat timeout | 15 seconds |

The heartbeat manager tracks pending requests and response timing. Peers that do not respond within the configured timeout can be marked `INACTIVE`.

These records are in-memory and are not persisted across process restarts.

## 6. DHT

The runtime initializes `KademliaDHT` and handles `FIND_NODE` and `NODES` messages.

It synchronizes known registry peers into the DHT routing table and runs periodic network lookups.

The current DHT implementation is located in `src/meshweaver/network/dht.py`. A future package split should preserve its existing tests and public interfaces.

## 7. Resource monitoring

The runtime collects local CPU and RAM snapshots. It sends available resource information to peers through `RESOURCE_UPDATE` messages. Resource metadata can then inform task scheduling.

Incoming RESOURCE_UPDATE messages are accepted only from known peers whose registered UDP host and port match the observed sender address.

The default resource update interval in the runtime is five seconds. This is not a separate general-purpose gossip service yet.

## 8. Task processing

The current task subsystem includes a task model, in-memory queue, peer scheduler, serializer and executor.

At a high level, the runtime supports:

1. Task submission through the CLI.
2. Queueing and dispatch coordination.
3. Selecting an eligible peer using known peer/resource metadata.
4. Sending task assignment messages over TCP when the peer TCP endpoint is known.
5. Using UDP when the peer TCP endpoint is unavailable.
6. Executing a registered task handler on the receiving node.
7. Returning a task result message.
8. Updating task execution/result state.

The `TaskExecutor.submit_serialized_task(function, *args, **kwargs)` API can send a Python callable and its arguments to a worker. Install the `mid-review` extra first. Use this only between trusted peers: cloudpickle deserialization can execute arbitrary code, and SHA-256 hashes do not authenticate the sender.

If a TCP send fails, the task is reset and requeued for a later dispatch attempt. It is not immediately retried over UDP.

Built-in handlers include:

- `echo` — returns the supplied payload.
- `sum` — calculates the sum of a list of numbers.
- `sha256` — calculates a SHA-256 digest for supplied text.

The CLI accepts task submissions in this form:

```bash
python -m meshweaver --host 127.0.0.1 --port 9000 --submit-task "sum:{\"numbers\":[1,2,3]}"
```

TCP task messages are handled by the runtime's TCP ingress callback. TCP ingress checks the sender against the known peer registry and validates the observed remote IP address. These checks do not provide cryptographic authentication.

The UDP task-assignment path still requires a complete trusted-peer authorization boundary. Do not use task execution in untrusted environments.

Use the task executor tests and runtime integration tests to verify exact behaviour.

## 9. Mid-review demonstration

Install the optional dependencies and run:

```bash
python -m scripts.mid_review_demo --nodes 10 --timeout 25
```

The demo launches local processes, performs its local network audit and runs the serialized callable check.

It is a controlled demonstration and does not establish secure arbitrary-code execution or general multi-host readiness.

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

- **Address already in use:** choose a different UDP port or stop the process already using that port.
- **Peer not discovered:** confirm both processes are running, the bootstrap host/port is correct and local firewall rules permit UDP traffic.
- **Peer becomes INACTIVE:** inspect heartbeat logs, endpoint configuration and process availability.
- **TCP connection fails:** verify the peer's advertised TCP endpoint and ensure the TCP listener is running and reachable.
- **Task is requeued after TCP failure:** check the destination peer's advertised TCP endpoint, listener status and firewall configuration.
- **Serialized task or serialization demo cannot import cloudpickle:** install the `mid-review` optional dependency group.
- **Tests fail after a module move:** search for stale imports in source, tests, scripts and documentation before changing the implementation again.

## 12. Security warning

Cloudpickle deserialization can execute arbitrary code. Only use serialized callables between trusted processes in a controlled environment. Do not accept serialized callables from unknown peers.

TCP registry and endpoint checks are not cryptographic peer authentication. A SHA-256 digest alone does not authenticate the sender.

A safe deployment needs authentication, authorization, transport security, execution isolation and resource limits. These are not yet fully implemented in MeshWeaver.
