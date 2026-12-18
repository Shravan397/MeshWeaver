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
| Scheduler | Weighted CPU, RAM pressure/availability, task-load, freshness, and RTT selection | Verified | `tasks/scheduler.py`, scheduler tests, live scheduler evidence |
| Task queue and lifecycle | In-memory pending/running/completed/failed tasks | Verified | `tasks/queue.py`, `task.py`, executor tests |
| Remote execution | Registered handlers and optional cloudpickle | Verified | `tasks/executor.py`, serializer tests |
| Task result validation | Sender, attempt, status and serialized hashes | Verified | Executor and security tests |
| Heartbeats | PING/PONG, timeout, inactive/recovery state | Verified | `network/heartbeat.py`, heartbeat/failover tests |
| Orphan recovery | Failed-worker task reassignment | Verified | Latest live cluster report records worker failure and successful reassignment/result |
| HMAC-SHA256 | Serialized task assignment/results | Verified | `security/signatures.py`, authenticated integration tests |
| Replay protection | TTL, skew and duplicate message IDs | Verified | `security/replay.py`, replay tests |
| Trusted authorization | Node ID, host and UDP/TCP endpoint allowlist | Verified | `security/task_authorization.py`, authorization tests |
| Mutual TLS | Optional CA/hostname validation plus per-node certificate fingerprint pins | Verified | `network/tcp.py`, TLS identity-binding integration tests |
| Browser dashboard | Live nodes/tasks, authenticated task submission, WebSocket completion updates | Verified | Latest live cluster report and browser acceptance evidence |
| Interactive terminal dashboard | Terminal UI implementation and state rendering | NOT TESTED interactively | `cli/dashboard.py`; unit tests do not verify live TTY refresh |
| Ten independent processes | Real process cluster acceptance | Verified | December 18, 2026 live report; 10 independent node processes |
| Ten separate CMD windows | Windows launcher implementation | PASS; process-level smoke test (not visually inspected) | `OPEN_MESHWEAVER_DASHBOARD.cmd --no-tasks --no-browser`, launcher output and process inspection |
| Session shutdown | PID/session-scoped process termination | PASS WITH NOTE; all processes/ports cleared, helper reported 8 successful PID stops | `stop_cluster.py`, launcher supervisor output and post-stop process/port inspection |
| Wheel | Packaging and secret exclusion | Not re-verified in this delivery audit | Prior release-readiness evidence is historical |

## Known limitations

- Peer/task state is in-memory.
- Normal UDP control traffic is not encrypted.
- Cloudpickle requires a trusted peer environment and is not isolated execution.
- Bootstrap is used for initial discovery; loss of the bootstrap node after
  discovery did not isolate the remaining nodes in the latest live acceptance
  run. Peer state is not persisted across restarts.
- The latest live run verified worker failure and reassignment; retries are
  at-least-once and can duplicate side effects.
- Running-task cancellation is unsupported. Capacity rejections fail at the
  origin and are not automatically retried.
- The live cluster evidence is from Windows loopback. Physical multi-host and
  internet-wide NAT deployments are not verified.
- In the launcher smoke test, the stop helper reported 8 successful PID stops,
  while the supervisor confirmed all 10 node windows closed and post-stop
  inspection found no node/dashboard listeners or launcher session file. The
  helper's count discrepancy was not explained; do not use that count alone as
  proof of cleanup.
