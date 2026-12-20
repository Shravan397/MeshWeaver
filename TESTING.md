# MeshWeaver Testing Guide

This guide contains reproducible commands and the latest observed verification
results. It distinguishes automated tests, live multi-process acceptance, and
checks that have not been performed interactively.

## Environment and optional TLS test certificates

The latest recorded acceptance checks ran on Windows with Python 3.13.5, on
branch `shravan-work` at commit `daccb8b328ee4482793f7e93160687fb5cfa52fb`.
Development dependencies are installed with:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

The `dev` extra includes pytest, Ruff, and `cryptography`. To execute the real
mutual-TLS integration test in a clean checkout, generate the ignored local test
certificates before running pytest:

```powershell
.\.venv\Scripts\python.exe scripts\dev\generate_dev_certs.py
```

The integration test skips itself if these files are absent. The development
generator creates one test identity only; production nodes need distinct
certificates and configured peer fingerprint pins.

## Complete automated suite and quality checks

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\ruff.exe format --check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\python.exe -m compileall -q src tests scripts launch_10_node_dashboards.py
```

### Latest observed results

Executed on **December 18, 2026**:

| Check | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **411 passed** (26.39s) |
| Ruff lint | **PASS** (`All checks passed!`) |
| Ruff format check | **PASS** (80 files already formatted) |
| `compileall` | **PASS** (exit code 0) |

There were no test failures or warnings in this project-virtual-environment run.

## Targeted test commands

```powershell
# Browser dashboard API, WebSocket, and remote task execution
.\.venv\Scripts\python.exe -m pytest tests\test_web_dashboard.py -v

# High-level Python API, gossip, and CLI
.\.venv\Scripts\python.exe -m pytest tests\test_client_gossip_cli.py -v

# Worker failure and heartbeat-based reassignments
.\.venv\Scripts\python.exe -m pytest tests\test_automatic_heartbeat_failover_multiprocess.py -v

# TLS identity binding and authenticated remote execution
.\.venv\Scripts\python.exe -m pytest tests\test_authenticated_tcp_tls_integration.py -v
```

The full suite also covers scheduler scoring, worker concurrency rejection,
configuration validation, authorization, protocol handling, peer recovery,
late joiners, and DHT/gossip behavior. Running-task cancellation is not
implemented: tests verify that cancellation is limited to pending,
undispatched tasks.

## Live ten-node cluster acceptance

Run the verifier from the project root:

```powershell
.\.venv\Scripts\python.exe scripts\dev\verify_10_node_cluster.py --nodes 10 --timeout 90 --report-dir reports\cluster_verification
```

The verifier starts ten independent node processes, runs network, task,
dashboard, failure-recovery, and bootstrap-loss checks, stops only its own
processes, and retains per-process logs. Reports are timestamped in
`reports/cluster_verification/`.

The latest December 18, 2026 report is:

- [Markdown results](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.md)
- [JSON evidence](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.json)

It records 10/10 independent processes, complete peer discovery, 30/30
heartbeat probes, fresh CPU/RAM/available-memory/active-task reports on 10/10
nodes, 20/20 remote task results, worker reassignment, bootstrap-loss survival,
and 7/7 Browser Control Center tasks. Recorded weighted scheduling scores and
resource inputs are included for those seven dashboard tasks; WebSocket state
showed all seven as completed.

A separate live loopback-TCP probe with `max_concurrent_tasks=1` confirmed that
an in-flight task occupied the only worker slot and an overlapping assignment
was rejected before execution with `WORKER_AT_CAPACITY`. Capacity rejection is
not automatically retried.

## Other checks

```powershell
.\.venv\Scripts\python.exe scripts\dev\run_release_readiness_audit.py
.\.venv\Scripts\python.exe scripts\dev\benchmark_cluster.py
```

Those commands are available for release and performance checks; their results
are not part of the latest 411-test run unless separately reported.

## Not tested and operational limitations

- The interactive terminal dashboard's live TTY refresh is **NOT TESTED**. The
  ten-node verifier captures redirected startup output only.
- An assigned/running remote task cannot be cancelled. Only a pending,
  undispatched task can be cancelled.
- A worker at its concurrency limit rejects the assignment; the origin records
  failure and does not automatically retry that capacity rejection.
- The latest live cluster verification was a Windows loopback run. Linux and
  physical Raspberry Pi deployments have not been verified.

See the [Final Acceptance Report](FINAL_ACCEPTANCE_REPORT.md) for the full
acceptance matrix and remaining limitations.
