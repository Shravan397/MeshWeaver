
# MeshWeaver Architecture

## 1. Project scope

MeshWeaver is a Python peer-to-peer asynchronous task-broker project for distributed systems and edge computing. Independent nodes discover peers, exchange network messages, monitor resource availability and coordinate task processing without requiring a centralized message broker.

The current prototype includes UDP peer communication, reusable TCP task transport, peer discovery and registry management, heartbeat monitoring, Kademlia-style DHT lookup, resource monitoring and task queue/scheduling/execution.

The presence of a component does not by itself mean that every production capability is complete. Use the tests and operations guide to verify supported behaviour.

## 2. Current repository layout

```text
MeshWeaver/
├── .github/workflows/          # CI workflows
├── docs/                       # Architecture, operations and progress docs
├── reports/                    # Review evidence and test records
├── scripts/                    # Demonstration and utility scripts
├── src/meshweaver/
│   ├── __main__.py             # CLI and runtime composition/lifecycle
│   ├── config.py               # NodeConfig and validation
│   ├── node.py                 # Node identity and metadata
│   ├── network/
│   │   ├── protocol.py         # JSON message model/encoding/decoding
│   │   ├── udp.py              # asyncio UDP listener
│   │   ├── tcp.py              # asyncio TCP server/client and framing
│   │   ├── discovery.py        # Peer discovery from protocol messages
│   │   ├── peer_registry.py    # Peer records, endpoints and status
│   │   ├── heartbeat.py        # PING/PONG health checks and timeout tracking
│   │   └── dht.py              # Kademlia IDs, buckets, routing and lookups
│   ├── monitoring/
│   │   └── resource_monitor.py # Local CPU/RAM snapshots
│   └── tasks/
│       ├── task.py             # Task model and lifecycle status
│       ├── queue.py            # In-memory task queue
│       ├── scheduler.py        # Resource-aware peer selection
│       ├── serializer.py       # Optional callable serialization and hashing
│       └── executor.py         # Task submission, dispatch and result handling
├── tests/                      # Pytest suite
├── pyproject.toml              # Packaging, optional dependencies and tooling
├── README.md
└── .gitignore
```

This is a map of the current repository, not a list of planned files. Do not create empty modules merely to make the tree resemble a future design.

## 3. Runtime composition

The command-line entry point in `meshweaver.__main__` composes the runtime:

1. Parse CLI arguments and build a validated `NodeConfig`.
2. Create the local `Node` identity and `PeerRegistry`.
3. Create peer discovery and heartbeat components using the shared registry.
4. Start the asyncio UDP listener and route decoded messages to the runtime message handler.
5. Initialize `KademliaDHT`, attach its runtime transport and synchronize known registry peers.
6. Initialize the TCP task transport and its message-handling callback.
7. Initialize `TaskExecutor` and the task queue/scheduling workflow.
8. Start background loops for heartbeat/status checks, resource sampling and updates, DHT lookups, bootstrap probing and task dispatch as configured.
9. Start the live terminal dashboard alongside the runtime loops.
10. Stop background work and close transports during shutdown.

The entry point still owns several orchestration loops. Extracting these into dedicated runtime modules may improve maintainability, but should be done as a separate refactor with import compatibility and integration tests.

## 4. Networking

### UDP and protocol

- `network/udp.py` provides the asyncio datagram listener.
- `network/protocol.py` defines the JSON message representation and encoding, decoding and validation helpers.
- UDP handles peer discovery, PING/PONG heartbeat, DHT messages, resource updates and fallback task communication.

### TCP task transport

- `network/tcp.py` provides reusable asyncio TCP server, client and connection functionality.
- TCP messages use four-byte length-prefixed frames.
- The transport includes frame-size validation, write timeouts and graceful shutdown.
- The runtime uses TCP for task assignment and task result delivery.
- `TaskExecutor` prefers TCP when a destination peer's TCP endpoint is known.
- UDP is used when the peer's TCP endpoint is unavailable.
- If a TCP send fails, the task is reset and requeued for a later dispatch attempt. The executor does not immediately retry that assignment over UDP.

The default TCP listen port is `0`, allowing the operating system to assign an available port. The runtime advertises the active TCP port through peer heartbeat information.

TCP ingress checks the claimed sender against the known peer registry and validates the observed remote IP address. These checks provide endpoint and registry validation, not cryptographic peer authentication.

### Peer registry and discovery

- `network/peer_registry.py` stores peer records, status, endpoint and resource metadata.
- `network/discovery.py` processes discovery messages and updates the shared registry.
- The registry is in-memory; it is not a persistent peer database.

### Heartbeat

`network/heartbeat.py` tracks heartbeat requests, matches responses, records round-trip timing and detects peers whose requests time out.

Runtime defaults are configured through `NodeConfig` (5-second heartbeat interval and 15-second timeout by default).

### DHT

`network/dht.py` currently contains the DHT implementation in one module, including node-ID validation/conversion, XOR distance, K-buckets, routing table, lookup result models and `KademliaDHT`.

The runtime handles FIND_NODE and NODES messages, synchronizes known registry peers into the DHT routing table and performs periodic network lookups.

The proposed future package split (`network/dht/routing.py`, `network/dht/storage.py`, etc.) is not yet present. Do not describe DHT storage as implemented until a storage component and its tests exist.

## 5. Monitoring and resource information

- `monitoring/resource_monitor.py` collects local CPU/RAM snapshots.
- Runtime code in `__main__.py` samples resource information and sends RESOURCE_UPDATE messages to peers.
- Incoming RESOURCE_UPDATE messages are accepted only from known peers whose registered UDP host and port match the observed sender address.
- Resource metadata can inform peer selection and task scheduling.

Resource sampling and update orchestration are still part of the runtime entry point. A separate general-purpose `gossip.py` module does not currently exist.

## 6. Task subsystem

- `tasks/task.py`: task data model and task status.
- `tasks/queue.py`: in-memory queue operations.
- `tasks/scheduler.py`: selects an eligible peer using available peer/resource metadata.
- `tasks/serializer.py`: optional cloudpickle-backed task/result serialization, Base64 transport encoding and SHA-256 integrity helpers.
- `tasks/executor.py`: task submission, dispatch coordination and result processing used by the runtime.

The runtime supports registered task handlers and handles TASK_ASSIGN and TASK_RESULT messages over TCP-preferred transport. UDP is used when the destination peer's TCP endpoint is unavailable.

If a TCP send fails, the task is reset and requeued for a later dispatch attempt. This is not an immediate UDP retry.

Built-in handlers include ordinary registered operations such as `echo`, `sum` and `sha256`.

The executor also supports `submit_serialized_task()` for remote callable execution when the optional cloudpickle dependency is installed. The worker verifies the task hash, deserializes and executes the callable, then returns a serialized result with its own integrity hash. This is a trusted-peer-only capability, not a secure sandbox.

## 7. Security and limitations

The current source tree does not contain a complete TLS, cryptographic peer authentication or signature implementation. Do not expose the prototype to untrusted networks as if it were a hardened service.

TCP ingress performs registry and observed-IP checks, but these are not cryptographic authentication. Incoming RESOURCE_UPDATE messages also validate known peer and observed UDP endpoint information.

The UDP task-assignment path still requires a complete trusted-peer authorization boundary.

Cloudpickle deserialization can execute arbitrary code. Only use serialized callables between trusted processes in controlled environments. Do not accept serialized tasks from unknown peers.

A safer deployment requires authentication, authorization, transport security, execution isolation, resource limits and a restricted task policy. These protections are not yet fully implemented.

Other limitations include in-memory peer/task state and the need for broader multi-host and failure-injection testing.

## 8. Test strategy

Tests currently live directly under `tests/`; the repository does not yet use `tests/unit/`, `tests/integration/` and `tests/system/` subdirectories.

Keep the current test paths stable until a deliberate test-layout migration updates pytest discovery, imports and CI together.

Run the complete suite and Ruff checks as described in [Development](development.md).
