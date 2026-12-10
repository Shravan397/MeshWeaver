
# MeshWeaver

**MeshWeaver** is a Python peer-to-peer asynchronous task-broker project for distributed systems and edge computing. It is designed to let independent nodes discover peers, exchange network messages, monitor resource availability and coordinate task processing without requiring a centralized message broker.

> **Development status:** Active prototype. The repository contains working foundations for UDP communication, TCP task transport, peer discovery and registry management, heartbeat monitoring, Kademlia-style DHT lookup, resource monitoring, and task queue/scheduling/execution. End-to-end capabilities and deployment readiness must be assessed against the current tests and documentation.

## Current capabilities

- Node identity and validated runtime configuration.
- Asyncio UDP listener and JSON message protocol.
- Reusable asyncio TCP server/client with length-prefixed message framing.
- Peer discovery and in-memory peer registry.
- PING/PONG heartbeat monitoring and inactive-peer detection.
- Kademlia-style node IDs, XOR distance, routing buckets and network lookup.
- CPU/RAM resource collection and runtime resource updates.
- Task model, in-memory queue, resource-aware peer selection and executor.
- TCP-preferred task assignment and result delivery.
- UDP task communication when the destination peer's TCP endpoint is unavailable.
- Optional remote callable serialization and execution via cloudpickle, with SHA-256 integrity checks (trusted peers only).
- Live terminal dashboard for node, peer, resource, DHT and task monitoring.
- Automated tests and Ruff linting.

## Important current boundaries

- UDP handles peer discovery, heartbeat, DHT messages, resource updates and task communication when a destination TCP endpoint is unavailable.
- TCP is integrated into the runtime for task assignment and result delivery.
- The task executor prefers TCP when a peer TCP endpoint is known.
- If a TCP send fails, the task is reset and requeued for a later dispatch attempt. It is not immediately retried over UDP.
- The default TCP listen port is `0`; the operating system assigns an available port, which the runtime advertises through heartbeat information.
- TCP ingress performs registry and observed-IP checks, but these are not cryptographic peer authentication.
- Incoming resource updates validate known peer and observed UDP endpoint information.
- The UDP task-assignment path still requires a complete trusted-peer authorization boundary.
- DHT logic currently lives in `network/dht.py`; the proposed DHT package split is future work.
- Resource sampling and update orchestration still includes logic in the runtime entry point; a separate gossip module is not yet present.
- TLS, cryptographic peer authentication and message signatures are not implemented.
- Peer and task state are primarily in-memory.
- Serialized callable execution is supported for trusted peers only; the runtime does not cryptographically authenticate peers or isolate deserialized code.

## Requirements

- Python 3.10 or newer.
- Core runtime has no mandatory third-party dependencies.
- Development tools: pytest and Ruff.
- Cloudpickle is optional; install the `mid-review` extra before using remote serialized-callable tasks or the mid-review serialization demonstration.

## Installation

Create a virtual environment and install the development extras.

Windows Command Prompt:

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

For the optional mid-review callable-serialization demonstration:

```bat
python -m pip install -e ".[dev,mid-review]"
```

## Start nodes

Start the first node:

```bat
python -m meshweaver --host 127.0.0.1 --port 9000
```

Start a second node in another terminal:

```bat
python -m meshweaver --host 127.0.0.1 --port 9001 --peer-host 127.0.0.1 --peer-port 9000 --ping
```

The runtime starts a TCP listener using an operating-system-assigned port by default and advertises the active TCP port through heartbeat information.

## Run tests and lint

```bat
ruff check .
python -m pytest -q
```

## Mid-review demonstration

Install the optional dependency group, then run:

```bat
python -m scripts.mid_review_demo --nodes 10 --timeout 25
```

The demo is a controlled local demonstration. Its callable serialization checks should not be confused with completed, secure, arbitrary-code execution or multi-host production readiness.

## Documentation

- [Architecture](docs/architecture.md) — current module responsibilities and runtime flow.
- [Development guide](docs/development.md) — setup, checks and contribution workflow.
- [Operations guide](docs/OPERATIONS_GUIDE.md) — starting and operating nodes.
- [Mid-review guide](docs/MID_REVIEW.md) — local network and serialization demonstration.
- [Progress records](docs/progress/README.md) — milestone reports.

## Security warning

Cloudpickle deserialization can execute arbitrary code. Only use serialized callables between trusted processes in a controlled environment. Do not accept serialized callables from unknown peers. SHA-256 integrity hashes detect corruption; they do not authenticate the sender.

MeshWeaver does not yet provide a complete authentication and secure-execution boundary. Endpoint checks and SHA-256 integrity digests do not provide cryptographic peer authentication.
