# MeshWeaver Operations Guide

This index replaces an earlier operations snapshot. Use the current root guides
for setup and verified commands:

- [How to Run](../HOW_TO_RUN_MESHWEAVER.md) — Windows setup, 10-node launch,
  browser access, CLI submission, and shutdown.
- [Deployment](../DEPLOYMENT.md) — profiles, network/firewall configuration,
  and TLS setup.
- [Security Setup](../MESHWEAVER_SECURITY_SETUP.md) — serialized-task
  authorization, HMAC, TLS fingerprint pinning, and secret handling.
- [Testing](../TESTING.md) — full test commands, current results, and live
  acceptance report.
- [Demo Guide](../DEMO_GUIDE.md) — reproducible browser-based demonstration.

## Current operational facts

- The core runtime requires Python 3.10+ and `cloudpickle`; the `dev` extra
  installs pytest, Ruff, and `cryptography` for local TLS test-certificate
  generation.
- UDP carries discovery, heartbeat, DHT, and resource updates. Task assignment
  and result delivery prefer framed TCP when the advertised TCP endpoint is
  known; UDP fallback is used if it is unavailable.
- Resource, peer, and task state is in memory.
- The Browser Control Center is loopback-only and requires a bearer token.
- The final 10-node acceptance run was on Windows loopback. Linux and physical
  edge-device deployments have not been verified.

## Limitations

- Assigned/running tasks cannot be cancelled remotely; only pending,
  undispatched tasks can be cancelled.
- A worker at `max_concurrent_tasks` rejects new assignments before execution.
  The originating node records this as failure and does not automatically retry
  the capacity rejection.
- Retries are at-least-once, not exactly-once.
- UDP is not encrypted by TLS. Optional mTLS protects TCP and requires peer
  certificate fingerprint pins in addition to CA and hostname validation.
- Interactive terminal-dashboard refresh is **NOT TESTED**.
