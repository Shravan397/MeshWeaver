# MeshWeaver System Architecture

## 1. Overview

MeshWeaver is a decentralized peer-to-peer asynchronous task broker written in Python (`asyncio`). Nodes discover each other dynamically, maintain routing state via a Kademlia-style Distributed Hash Table (DHT), exchange CPU/RAM telemetry through bounded resource gossip, select remote workers using a transparent weighted scheduler, and detect failed workers with PING/PONG heartbeats. Task assignments and results use framed TCP when the peer advertises a TCP endpoint; UDP is a fallback when that endpoint is unavailable. TLS is optional and protects TCP only.

---

## 2. Layered Module Architecture

```
+-------------------------------------------------------------------+
| Layer 6: Interfaces                                               |
|  - Browser Control Center (src/meshweaver/web_dashboard.py,       |
|    src/meshweaver/dashboard/ui.py)                                |
|  - Python Developer API (src/meshweaver/client.py -> MeshClient)  |
|  - Subcommand CLI & Live Terminal UI (cli/commands.py,            |
|    cli/dashboard.py)                                              |
+-------------------------------------------------------------------+
| Layer 5: Core Runtime & Observability                             |
|  - MeshWeaverRuntime (src/meshweaver/runtime.py)                  |
|  - EventLog, MetricsCollector, SecurityAuditTracker               |
|    (src/meshweaver/observability.py)                              |
|  - NodeConfig & Profiles (src/meshweaver/config.py)               |
+-------------------------------------------------------------------+
| Layer 4: Task Engine, Serialization, Scheduling & Reliability     |
|  - Task & TaskLifecycleStage (src/meshweaver/tasks/task.py)       |
|  - TaskQueue (src/meshweaver/tasks/queue.py)                      |
|  - Weighted Scheduler & Scoring (src/meshweaver/tasks/scheduler.py)|
|  - TaskExecutor & Fault Reassignment (src/meshweaver/tasks/executor.py)|
|  - Cloudpickle & SHA-256 Envelope (src/meshweaver/tasks/serializer.py)|
|  - Validated Catalog (src/meshweaver/tasks/demo_workloads.py)     |
+-------------------------------------------------------------------+
| Layer 3: Discovery, DHT, Heartbeats & Resource Gossip             |
|  - PeerRegistry & PeerRecord (src/meshweaver/network/peer_registry.py)|
|  - PeerDiscovery (src/meshweaver/network/discovery.py)            |
|  - KademliaDHT & RoutingTable (src/meshweaver/network/dht.py)     |
|  - HeartbeatManager (src/meshweaver/network/heartbeat.py)         |
|  - ResourceMonitor (src/meshweaver/monitoring/resource_monitor.py)|
|  - ResourceGossipEngine (src/meshweaver/monitoring/gossip.py)     |
+-------------------------------------------------------------------+
| Layer 2: Transport, Protocol & Security                           |
|  - Versioned JSON Protocol (src/meshweaver/network/protocol.py)   |
|  - Asyncio UDP Listener (src/meshweaver/network/udp.py)           |
|  - Framed TCP Server/Client + mTLS (src/meshweaver/network/tcp.py)|
|  - HMAC-SHA256, ReplayGuard, Peer Allowlist (src/meshweaver/security/)|
+-------------------------------------------------------------------+
```

---

## 3. Node Lifecycle

1. **Initialization (`MeshWeaverRuntime.start`)**:
   - Validates `NodeConfig` (or loads a named profile: `development`, `cluster-demo`, `edge-small`, `constrained`).
   - Starts the asyncio UDP listener (`start_udp_listener`) and length-prefixed TCP listener (`MeshWeaverTCPServer`, optionally wrapped with `build_server_ssl_context`).
   - Initializes `PeerRegistry`, `PeerDiscovery`, `KademliaDHT`, `ResourceGossipEngine`, `TaskExecutor`, and `HeartbeatManager`.
   - Optionally starts `WebDashboard` on loopback (`127.0.0.1`) with HTTP REST + `/ws` WebSocket streaming.
2. **Bootstrap & Convergence**:
   - If configured with `--peer-host` / `--peer-port` (`bootstrap_peers`), sends an initial `PING` carrying its advertised `tcp_port`.
   - Periodic `dht_lookup_loop` runs iterative `FIND_NODE` queries, learning peers beyond the bootstrap node.
   - `ResourceMonitor` samples local CPU/RAM off the event loop via `asyncio.to_thread` and `ResourceGossipEngine` propagates `RESOURCE_UPDATE` frames.
3. **Graceful Shutdown (`MeshWeaverRuntime.stop`)**:
   - Broadcasts `NODE_LEAVE` to active peers so they immediately mark the departing node `inactive`.
   - Stops `HeartbeatManager`, cancels background loops cleanly, closes `WebDashboard`, `MeshWeaverTCPServer`, and UDP transport.

---

## 4. Distributed Task Execution Sequence

```
Browser / CLI / MeshClient
        |
        v
  TaskExecutor.submit_task()  --> [CREATED -> SUBMITTED -> QUEUED]
        |
        v  (dispatch_tasks_loop)
  evaluate_workers()  --> minimum eligible weighted score [SCHEDULED]
        |
        v          (TCP TASK_ASSIGN; UDP fallback only if tcp_port unavailable)
  Remote Worker handle_tcp_message()  --> [ASSIGNED]
        |
        v  (Authorization + HMAC + ReplayGuard for serialized tasks)
  TaskExecutor.execute_assigned_task()  --> [RUNNING in worker thread]
        |
        v  (TCP TASK_RESULT)
  Origin TaskExecutor.handle_result_message()  --> [COMPLETED / FAILED]
        |
        v
  WebSocket / REST / MeshClient.wait_for_result()
```

---

## 5. Intelligent Weighted Scheduler

`TaskExecutor.dispatch_next()` scores its eligible peers with
`evaluate_workers()` and chooses the lowest total score. Lower scores have
higher priority:

```
Worker Score =
    (cpu_percent * cpu_weight)
  + ((active_tasks + local_assigned_tasks) * queue_load_weight)
  + (ram_percent * memory_pressure_weight)
  + ((100 * (1 - ram_available_mb / ram_total_mb))
       * memory_availability_weight)
  + (resource_age_seconds * freshness_penalty_per_second)
  + (heartbeat_rtt_ms * network_health_penalty_per_ms)
```

The RAM-availability term is zero when total or available RAM is not reported.
The exact-score tie-break is a stable SHA-256 digest of `task_id` and worker ID.
The ten-node acceptance run checked live decisions against their recorded
eligible-worker scores and retained the selected workers' resource inputs and
score components in its JSON evidence.

Eligibility gates reject:
- The local node itself (`local_node_id`).
- Any peer whose status is not `active`.
- Missing, future, or expired `last_seen` heartbeat timestamps.
- Missing, unparseable, or stale `resource_timestamp` telemetry (`> heartbeat_timeout_seconds`).
- Invalid CPU (`< 0` or `> 100`) or negative available RAM.

---

## 6. Reliability, Failure Detection & Consistency Model

- **Heartbeat Detection**: `HeartbeatManager` sends UDP `PING` every `heartbeat_interval_seconds` (default 5s; 2.5s in `cluster-demo`) and marks unresponsive peers `INACTIVE` after `heartbeat_timeout_seconds`.
- **Orphan Reassignment**: `TaskExecutor.requeue_orphaned_tasks()` checks in-flight tasks on each dispatch tick. If the assigned worker becomes `INACTIVE` or exceeds `task_result_timeout_seconds` (or per-task `timeout_seconds`), the task is reset (`RETRYING`) and requeued up to `max_retries`, after which it transitions to `EXPIRED` or `FAILED`.
- **Late Result Protection**: `handle_result_message()` accepts a result only from the currently assigned `worker_id` and matching `assignment_attempt`, preventing stale results from earlier attempts from corrupting state.
- **Concurrency Backpressure**: A worker rejects an incoming assignment before execution when `active_task_count` reaches `max_concurrent_tasks`. The origin records the rejection as failure; capacity rejections are not automatically retried.
- **Consistency Guarantees & Limitations**:
  - Kademlia DHT provides decentralized peer routing and eventual local metadata caching—**not** distributed consensus or strong global consistency.
  - Task execution provides **at-least-once** delivery semantics across retries (if a worker completes a task right as its heartbeat expires, a retry may run on another worker). Tasks should therefore be idempotent.
  - Peer and task state are stored in memory and are not persisted across process restarts.
  - Assigned/running tasks cannot be cancelled remotely; only pending, undispatched tasks can be cancelled.

---

## 7. Security Boundaries

- **Browser Dashboard**: Binds strictly to loopback (`127.0.0.1` / `::1`), requires a Bearer token (`>= 32` UTF-8 bytes) compared via `hmac.compare_digest`, restricts submissions to a curated catalog of bounded workloads (`src/meshweaver/tasks/demo_workloads.py`), and enforces strict CSP (`frame-ancestors 'none'`).
- **Serialized Python Callables (`cloudpickle`)**: Never deserialized until the sender passes:
  1. Known peer & observed IP/port validation.
  2. Explicit `trusted_serialized_peers` allowlist (`authorize_serialized_peer`).
  3. Valid `HMAC-SHA256` signature (`verify_message_signature`) using per-peer shared secret (`>= 32` bytes).
  4. `ReplayGuard` freshness (`ttl_seconds`, `max_future_skew_seconds`, duplicate `(sender_id, message_id)` rejection).
  5. `SHA-256` payload integrity check (`verify_task_hash` / `verify_result_hash`).
- **Transport Encryption and Identity**: Optional mutual TLS (`TLSv1.2+`, `CERT_REQUIRED`, hostname check enabled) protects framed TCP traffic. Each remote node ID must also be pinned to the SHA-256 fingerprint of its authenticated peer certificate; missing or mismatched pins fail closed. Use a distinct leaf certificate per node. Normal UDP control traffic is unencrypted.

The final live acceptance run verified the browser dashboard and WebSocket task
updates. An interactive terminal-dashboard TTY refresh remains **NOT TESTED**.
