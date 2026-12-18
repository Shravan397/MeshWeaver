# MeshWeaver Final Internship Report

## Abstract

MeshWeaver is a Python asynchronous peer-to-peer task broker with UDP discovery,
TCP task transport, a Kademlia-style DHT, resource monitoring, heartbeat fault
detection, distributed task execution and optional HMAC/TLS security.

## Implementation status

The latest complete automated run passed **411 tests**. The latest live
ten-process cluster acceptance run passed on December 18, 2026. Its report is
`reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.md`
with corresponding JSON evidence. See `FINAL_ACCEPTANCE_REPORT.md` for detailed
results and scope. The implementation remains a prototype for controlled
environments: it is not a secure-code sandbox and does not persist peer/task
state.

## Architecture

Independent nodes compose the peer registry, discovery protocol, heartbeat
manager, DHT, resource monitor/gossip, task queue, weighted scheduler and
executor under `src/meshweaver/runtime.py`. UDP carries discovery and network
control traffic; framed TCP carries task assignment/results when the peer
advertises a TCP endpoint, with UDP fallback otherwise. Resource and task state
are primarily in memory.

## Security

Serialized task messages support HMAC-SHA256, replay guards and explicit peer
authorization. TCP mutual TLS is optional; CA/hostname validation remains
enabled, and the authenticated certificate fingerprint must match the claimed
node ID. Cloudpickle deserialization is arbitrary-code capable and must only be
used with trusted peers. UDP control traffic is not encrypted.

## Validation

Reproduce the automated and live checks from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\ruff.exe format --check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\python.exe -m compileall -q src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\python.exe scripts\dev\verify_10_node_cluster.py --nodes 10 --timeout 90 --report-dir reports\cluster_verification
```

Latest observed automated result: **411 passed**. The live report records 10
independent processes, 20/20 remote task results, seven successful dashboard
submissions, and worker/bootstrap failure recovery. A separate live TCP check
confirmed concurrency-cap rejection before execution.

## Delivery entry points

- `LAUNCH_MESHWEAVER_10_NODES.cmd`: one-click ten-CMD-window launch.
- `OPEN_MESHWEAVER_DASHBOARD.cmd`: opens the same live dashboard launcher.
- `RUN_MESHWEAVER_DEMO.cmd`: starts the interactive demonstration cluster.
- `STOP_MESHWEAVER_10_NODES.cmd`: stops only the recorded launcher process tree.
- `HOW_TO_RUN_MESHWEAVER.md`: complete operating guide.
- `DEMO_GUIDE.md`: browser-based demonstration steps and verified scope.
- `TESTING.md`: repeatable test commands and latest observed results.

## Packaging

Build and inspect the wheel with:

```bat
.\.venv\Scripts\python.exe -m pip wheel --no-deps --wheel-dir dist .
```

Do not package `.venv`, `certs`, private keys, peer-key JSON, caches or local build
artifacts.

## Limitations

- In-memory peer and task state.
- No process sandbox for cloudpickle.
- UDP control traffic is not encrypted; optional TLS protects TCP only.
- Running-task cancellation is unsupported; only pending undispatched tasks can be cancelled.
- Capacity rejection is reported as failure and is not automatically retried.
- Interactive terminal-dashboard refresh is **NOT TESTED**.
- Ten-machine and NAT deployment require explicit network, firewall and key setup.
- Linux and physical Raspberry Pi deployment have not been verified.
