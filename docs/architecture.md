# MeshWeaver Architecture

This short index replaces an earlier architecture snapshot. For the current
module map, data flows, scheduler scoring, fault-recovery behaviour, and security
boundaries, see the canonical [Architecture Guide](../ARCHITECTURE.md).

At a glance:

- `MeshWeaverRuntime` composes UDP/TCP transports, discovery, DHT, heartbeat,
  resource gossip, task execution, and optional browser dashboard.
- UDP carries peer discovery, PING/PONG, DHT, and resource updates. Task
  assignments/results prefer framed TCP when a peer advertises a TCP endpoint;
  UDP is a fallback when it does not.
- The task dispatcher scores eligible peers using CPU, RAM pressure and
  availability, active/local task load, report freshness, and heartbeat RTT.
- Worker failure may cause reassignment with at-least-once execution. A
  worker-at-capacity rejection is recorded as failure and is not automatically
  retried.
- Optional mTLS requires normal CA/hostname validation and a certificate
  fingerprint pin for each remote node ID. UDP is not encrypted by TLS.

See the [Final Acceptance Report](../FINAL_ACCEPTANCE_REPORT.md) for verified
behaviour and explicit untested items.
