# MeshWeaver Project Requirement Audit

This audit maps the master specification to the current repository. Status means
verified evidence exists unless explicitly marked otherwise.

| Area | Implementation | Status | Evidence |
|---|---|---|---|
| Branch and repository | Existing project preserved on `shravan-work` | Verified | Git status/history |
| UDP networking | asyncio datagram listener and JSON protocol | Verified | `src/meshweaver/network/udp.py`, `protocol.py`, UDP tests |
| TCP networking | Length-prefixed asyncio TCP server/client | Verified | `src/meshweaver/network/tcp.py`, TCP tests |
| Peer discovery | PING/PONG discovery and peer registry | Verified | `discovery.py`, `peer_registry.py`, heartbeat tests |
| Kademlia DHT | Node IDs, XOR routing, lookup and NODES handling | Verified | `network/dht.py`, DHT tests and cluster acceptance |
| Resource monitoring | Real CPU/RAM sampling | Verified | `monitoring/resource_monitor.py`, resource tests |
| Resource gossip | Timestamped peer resource updates | Verified | Runtime `RESOURCE_UPDATE` handling and acceptance evidence |
| Scheduler | Active, fresh, low-CPU/resource-aware selection | Verified | `tasks/scheduler.py`, scheduler tests |
| Task queue and lifecycle | In-memory pending/running/completed/failed tasks | Verified | `tasks/queue.py`, `task.py`, executor tests |
| Remote execution | Registered handlers and optional cloudpickle | Verified | `tasks/executor.py`, serializer tests |
| Task result validation | Sender, attempt, status and serialized hashes | Verified | Executor and security tests |
| Heartbeats | PING/PONG, timeout, inactive/recovery state | Verified | `network/heartbeat.py`, heartbeat/failover tests |
| Orphan recovery | Requeue/reset and reassignment implementation | Implemented; separate live in-flight proof pending | `requeue_orphaned_tasks()` and automatic failover tests |
| HMAC-SHA256 | Serialized task assignment/results | Verified | `security/signatures.py`, authenticated integration tests |
| Replay protection | TTL, skew and duplicate message IDs | Verified | `security/replay.py`, replay tests |
| Trusted authorization | Node ID, host and UDP/TCP endpoint allowlist | Verified | `security/task_authorization.py`, authorization tests |
| Mutual TLS | Optional server/client certificate validation | Verified | `network/tcp.py`, TLS integration tests |
| Live terminal dashboard | Real peer, resource, DHT and task state | Verified | `cli/dashboard.py`, dashboard tests |
| Ten independent processes | Real process cluster acceptance | Verified | 355-test suite and cluster acceptance script |
| Ten separate CMD windows | Windows launcher implemented | Implemented; GUI manual verification pending | `LAUNCH_MESHWEAVER_10_NODES.cmd`, launcher script |
| Session shutdown | PID/session-scoped process termination | Implemented | `STOP_MESHWEAVER_10_NODES.cmd`, `stop_cluster.py` |
| Wheel | Wheel build and secret exclusion | Verified | Release readiness audit |

## Known limitations

- Peer/task state is in-memory.
- Normal UDP control traffic is not encrypted.
- Cloudpickle requires a trusted peer environment and is not isolated execution.
- The cluster implementation is not a permanent central coordinator, but currently
  relies on a bootstrap endpoint for initial discovery.
- In-flight reassignment is tested at the executor/failover level; live GUI
  in-flight worker termination remains a manual demonstration scenario.
- Bootstrap-failure behavior depends on remaining peers' existing registry state;
  no persisted bootstrap configuration or internet-wide NAT traversal is provided.
