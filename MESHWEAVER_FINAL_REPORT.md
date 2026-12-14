# MeshWeaver Final Internship Report

## Abstract

MeshWeaver is a Python asynchronous peer-to-peer task broker with UDP discovery,
TCP task transport, a Kademlia-style DHT, resource monitoring, heartbeat fault
detection, distributed task execution and optional HMAC/TLS security.

## Implementation status

The repository contains an integrated runtime and 355 automated tests. A real
ten-process cluster acceptance run and the release-readiness preflight have passed.
The implementation remains a prototype for controlled environments: it is not a
general secure-code sandbox and does not persist peer/task state.

## Architecture

Independent nodes compose the peer registry, discovery protocol, heartbeat manager,
DHT, resource monitor, task queue, scheduler and executor under
`src/meshweaver/__main__.py`. UDP carries discovery and network control traffic;
TCP carries task assignment/results by default when an advertised peer endpoint is
known. Resource and task state are primarily in memory.

## Security

Serialized task messages support HMAC-SHA256, replay guards and explicit peer
authorization. TCP mutual TLS is optional. Cloudpickle deserialization is
arbitrary-code capable and must only be used with trusted peers.

## Validation

Required checks:

```bat
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m compileall -q src tests scripts
git diff --check
.venv\Scripts\python.exe scripts\dev\run_meshweaver_cluster_acceptance.py --nodes 10 --timeout 90 --failure-observation 8
.venv\Scripts\python.exe scripts\dev\run_release_readiness_audit.py
```

## Delivery entry points

- `LAUNCH_MESHWEAVER_10_NODES.cmd`: one-click ten-CMD-window launch.
- `OPEN_MESHWEAVER_DASHBOARD.cmd`: opens the same live dashboard launcher.
- `RUN_MESHWEAVER_DEMO.cmd`: starts the interactive demonstration cluster.
- `STOP_MESHWEAVER_10_NODES.cmd`: stops only the recorded launcher process tree.
- `HOW_TO_RUN_MESHWEAVER.md`: complete operating guide.
- `docs/PROJECT_REQUIREMENT_AUDIT.md`: specification-to-code evidence matrix.

## Packaging

Build and inspect the wheel with:

```bat
.venv\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
```

Do not package `.venv`, `certs`, private keys, peer-key JSON, caches or local build
artifacts.

## Limitations

- In-memory peer and task state.
- No process sandbox for cloudpickle.
- UDP task traffic is not encrypted.
- General-purpose resource gossip module is not a separate component.
- Ten-machine and NAT deployment require explicit network, firewall and key setup.
