# MeshWeaver

**MeshWeaver** is a Python peer-to-peer asynchronous task-broker project for
distributed systems and edge computing. It is designed to let independent
nodes discover peers, exchange network messages, monitor resource availability
and coordinate task processing without requiring a centralized message broker.

> **Development status:** Active prototype. The repository contains working
> foundations for UDP communication, peer discovery and registry management,
> heartbeat monitoring, Kademlia-style DHT lookup, resource monitoring, and
> task queue/scheduling/execution. End-to-end capabilities and deployment
> readiness must be assessed against the current tests and documentation.

## Current capabilities

- Node identity and validated runtime configuration.
- Asyncio UDP listener and JSON message protocol.
- Peer discovery and in-memory peer registry.
- PING/PONG heartbeat monitoring and inactive-peer detection.
- Kademlia-style node IDs, XOR distance, routing buckets and network lookup.
- CPU/RAM resource collection and runtime resource updates.
- Task model, in-memory queue, resource-aware peer selection and executor.
- Optional callable serialization and SHA-256 integrity helpers.
- Automated tests and Ruff linting.

## Important current boundaries

- The actual runtime currently uses UDP; a reusable TCP transport module has
  not yet been added under `src/meshweaver/network/`.
- The TCP handshake in the mid-review demo is demonstration code, not a
  production TCP transport abstraction.
- DHT logic currently lives in `network/dht.py`; the proposed DHT package
  split is future work.
- Resource sampling and update orchestration currently includes logic in the
  runtime entry point; a separate gossip module is not yet present.
- TLS, peer authentication, signatures and a dashboard are not implemented.
- Peer and task state are primarily in-memory.

## Requirements

- Python 3.10 or newer.
- Core runtime has no mandatory third-party dependencies.
- Development tools: pytest and Ruff.
- The mid-review serialization demonstration optionally uses cloudpickle.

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

The demo is a controlled local demonstration. Its TCP handshake and callable
serialization checks should not be confused with a completed, secure,
multi-host production transport.

## Documentation

- [Architecture](docs/architecture.md) — current module responsibilities and runtime flow.
- [Development guide](docs/development.md) — setup, checks and contribution workflow.
- [Operations guide](docs/OPERATIONS_GUIDE.md) — starting and operating nodes.
- [Mid-review guide](docs/MID_REVIEW.md) — local network and serialization demonstration.
- [Progress records](docs/progress/README.md) — milestone reports.

## Security warning

Cloudpickle deserialization can execute arbitrary code. Only use serialized
callables between trusted processes in a controlled environment. Do not accept
serialized callables from unknown peers. MeshWeaver is an active prototype and
does not yet provide a complete authentication and secure-execution boundary.
