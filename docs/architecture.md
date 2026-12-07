# MeshWeaver Architecture

## 1. Project scope

MeshWeaver is a Python peer-to-peer asynchronous task-broker project. Its current
codebase contains node configuration and identity, UDP-based peer communication,
peer discovery and registry management, heartbeat monitoring, a Kademlia-style
DHT implementation, resource monitoring, and task queue/scheduling/execution
components.

The repository is under active development. The presence of a component does
not by itself mean that every end-to-end production capability is complete.
Use the tests and the operations guide to verify the behaviour that is currently
supported.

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
│   │   ├── discovery.py        # Peer discovery from protocol messages
│   │   ├── peer_registry.py    # Thread-safe peer records and status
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
├── tests/                      # Currently flat pytest suite
├── pyproject.toml              # Packaging, optional dependencies and tooling
├── README.md
└── .gitignore
```

This is a map of the current repository, not a list of planned files. Do not
create empty modules merely to make the tree resemble a future design.

## 3. Runtime composition

The command-line entry point in `meshweaver.__main__` currently composes the
runtime:

1. Parse CLI arguments and build a validated `NodeConfig`.
2. Create the local `Node` identity and `PeerRegistry`.
3. Create peer discovery and heartbeat components using the shared registry.
4. Start the asyncio UDP listener and route decoded messages to the runtime
   message handler.
5. Initialize `KademliaDHT`, attach its runtime transport and synchronize
   known registry peers.
6. Initialize `TaskExecutor` and the task queue/scheduling workflow.
7. Start background loops for heartbeat/status checks, resource sampling and
   updates, DHT lookups, bootstrap probing and task dispatch as configured.
8. Stop background work and close transports during shutdown.

The entry point currently owns several orchestration loops. Extracting these
into dedicated runtime modules may improve maintainability, but should be done
as a separate refactor with import compatibility and integration tests.

## 4. Networking

### UDP and protocol

- `network/udp.py` provides the asyncio datagram listener.
- `network/protocol.py` defines the JSON message representation and encoding
  and decoding/validation helpers.
- The runtime uses UDP for peer communication, including PING/PONG, resource
  updates, DHT messages and task control/result messages.

### Peer registry and discovery

- `network/peer_registry.py` stores peer records, status, endpoint and
  resource metadata.
- `network/discovery.py` processes discovery messages and updates the shared
  registry.
- The registry is in-memory; it is not a persistent peer database.

### Heartbeat

`network/heartbeat.py` tracks heartbeat requests, matches responses, records
round-trip timing and detects peers whose requests time out. Runtime defaults
are configured through `NodeConfig` (5-second heartbeat interval and
15-second timeout by default).

### DHT

`network/dht.py` currently contains the DHT implementation in one module,
including node-ID validation/conversion, XOR distance, K-buckets, routing
table, lookup result models and `KademliaDHT`. The runtime handles FIND_NODE
and NODES messages and performs periodic registry synchronization/lookups.

The proposed future package split (`network/dht/routing.py`,
`network/dht/storage.py`, etc.) is not yet present. Do not describe DHT
storage as implemented until a storage component and its tests exist.

### TCP status

There is currently no dedicated reusable TCP transport module in
`src/meshweaver/network/`. The mid-review demonstration script includes a
TCP handshake path, but that is separate from the production runtime's UDP
transport. A future `network/tcp.py` must define and test connection
management, message framing, payload limits, error handling and shutdown
before the runtime is migrated to it.

## 5. Monitoring and resource information

- `monitoring/resource_monitor.py` collects local CPU/RAM snapshots.
- Runtime code in `__main__.py` samples resource information and sends
  RESOURCE_UPDATE messages to peers.
- Resource update handling validates the sender against known peer and
  endpoint information before updating registry metadata.

A separate `gossip.py` module does not currently exist. If resource
dissemination grows beyond the runtime's current responsibilities, extract a
gossip component with explicit message and freshness rules rather than
duplicating resource-monitoring logic.

## 6. Task subsystem

- `tasks/task.py`: task data model and task status.
- `tasks/queue.py`: in-memory queue operations.
- `tasks/scheduler.py`: selects an eligible peer using available peer/resource
  metadata.
- `tasks/serializer.py`: optional cloudpickle-backed serialization and
  SHA-256 hash helpers.
- `tasks/executor.py`: task submission, dispatch coordination and result
  processing used by the runtime.

The runtime handles TASK_ASSIGN and TASK_RESULT messages over its current
network path. A separate TCP task transport, dedicated dispatcher module and
standalone result store are not yet established as independent modules.

## 7. Security and limitations

The current source tree does not contain a dedicated security package or
complete TLS/authentication/signature implementation. Do not expose the
prototype to untrusted networks as if it were a hardened service.

Cloudpickle deserialization can execute arbitrary code. Only use serialized
callables between trusted processes in controlled environments. Do not accept
serialized tasks from unknown peers. A safer deployment requires authentication,
authorization, transport security, execution isolation, resource limits and a
restricted task policy.

Other limitations to account for include in-memory peer/task state and the
need for broader multi-host and failure-injection testing.

## 8. Test strategy

Tests currently live directly under `tests/`; the repository does not yet use
`tests/unit/`, `tests/integration/` and `tests/system/` subdirectories.
Keep the current test paths stable until a deliberate test-layout migration
updates pytest discovery, imports and CI together.

Run the complete suite and Ruff checks as described in
[Development](development.md).
