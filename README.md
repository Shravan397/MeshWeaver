# MeshWeaver

**MeshWeaver** is a decentralized peer-to-peer asynchronous task broker built with Python and `asyncio` for distributed systems and edge computing. Multiple independent Python processes discover peers dynamically, maintain routing state via a Kademlia-style DHT, exchange CPU/RAM telemetry through bounded resource gossip, select remote workers using a weighted scheduler, execute workloads remotely over framed TCP (with optional mutual TLS), and recover orphaned tasks after worker failures—with **no central broker** such as Redis or RabbitMQ.

---

## Problem Statement

Traditional distributed task queues (e.g., Celery) depend on centralized brokers such as Redis or RabbitMQ. In edge environments—Raspberry Pis, remote industrial gateways, and distributed compute nodes—central infrastructure introduces single points of failure, deployment overhead, and network bottlenecks.

## Novel Idea

MeshWeaver embeds discovery, DHT routing, resource gossip, weighted scheduling, fault detection, and task execution inside every independent node runtime (`MeshWeaverRuntime`). Any node can submit work and any eligible peer can execute it, returning results directly to the originating node.

---

## Key Features

- **Zero-Broker P2P Mesh**: Asyncio UDP control plane (`PING`/`PONG`, DHT, resource gossip) + framed TCP data plane (`TASK_ASSIGN`, `TASK_RESULT`).
- **Kademlia-Style DHT (`network/dht.py`)**: 160-bit XOR distance, K-buckets, iterative `FIND_NODE` / `NODES` lookups, registry sync, and local KV metadata store.
- **Resource Monitoring & Gossip (`monitoring/resource_monitor.py`, `monitoring/gossip.py`)**: Cross-platform Windows/Linux CPU & RAM sampling with bounded TTL gossip, duplicate suppression, and stale-report rejection.
- **Resource-Aware Weighted Scheduler (`tasks/scheduler.py`)**: Transparent scoring combines CPU utilization, worker-reported active tasks, local outstanding assignments, RAM pressure and availability, telemetry freshness, and heartbeat RTT. Dispatch selects the lowest-scoring eligible worker; exact score ties are broken deterministically per task.
- **Fault Tolerance & Recovery (`network/heartbeat.py`, `tasks/executor.py`)**: PING/PONG failure detection, lease timeouts, bounded retries (`max_retries`), and late-result attempt validation.
- **Security Boundaries (`security/`, `network/tcp.py`)**: Optional mutual TLS with CA/hostname validation and per-peer certificate fingerprint identity pins, explicit serialized-peer allowlists, `HMAC-SHA256` message authentication, `ReplayGuard` anti-replay protection, and `SHA-256` payload integrity checks.
- **Three Integrated Interfaces** sharing one runtime:
  1. **Browser Control Center (`web_dashboard.py`, `dashboard/ui.py`)**: 14-section live SPA with WebSocket (`/ws`) streaming, interactive SVG topology, live charts, and validated **Submit Task** workflow.
  2. **Python Developer API (`MeshClient` in `client.py`)**: `async with MeshClient(config) as mesh:` context manager.
  3. **Subcommand CLI (`cli/commands.py`) & Live Terminal Dashboard (`cli/dashboard.py`)**.

---

## Technology Stack

- **Runtime**: Python 3.10+ (tested on 3.13.5), `asyncio`, standard-library sockets/ctypes/procfs
- **Serialization**: `cloudpickle>=3.0` (trusted peers only) + JSON protocol + Base64 framing
- **Cryptography**: Python `ssl` (mTLS), `hmac`/`hashlib` (HMAC-SHA256); the development extra installs `cryptography` for local test-certificate generation
- **Web Control Center**: Pure asyncio HTTP/1.1 + RFC 6455 WebSocket server + HTML5/CSS3/SVG/JS SPA
- **Quality & Testing**: `pytest`, `ruff`

---

## Installation

### Windows (PowerShell or CMD)
From the checked-out project directory:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### Linux / macOS
```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
```
The `dev` extra installs pytest, Ruff, and `cryptography` for development-certificate generation. Core runtime dependencies are declared separately. To run the mutual-TLS integration test in a fresh checkout, generate local test certificates with `python scripts/dev/generate_dev_certs.py`; the generated `certs/` directory is ignored by Git. The helper creates one local test identity and is not suitable for reusing across multiple TLS node identities.

---

## Quick Start

### 1. Launch the 10-Node Cluster + Browser Control Center (Recommended Demo)
```bat
OPEN_MESHWEAVER_DASHBOARD.cmd
```
Or run directly:
```bat
.\.venv\Scripts\python.exe scripts\dev\launch_10_node_dashboards.py --nodes 10 --web-dashboard
```
This opens 10 independent node CMD windows, prints the Control Center URL (default `http://127.0.0.1:8765`) and access token, and opens the Browser Control Center. The launcher submits one small arithmetic task per node by default; pass `--no-tasks` to the direct launcher to suppress these startup tasks. The terminal UI is enabled by default, but interactive refresh was **not tested** in the final acceptance run.

Stop the cluster cleanly:
```bat
STOP_MESHWEAVER_10_NODES.cmd
```

### 2. Single-Node & Multi-Node Execution
Start Node 1 (Coordinator with Browser Dashboard):
```bat
.venv\Scripts\python.exe -m meshweaver dashboard --host 127.0.0.1 --port 9000 --role coordinator --dashboard-port 8765
```
Start Node 2 (Worker joining Node 1):
```bat
.venv\Scripts\python.exe -m meshweaver start --host 127.0.0.1 --port 9001 --role worker --peer-host 127.0.0.1 --peer-port 9000 --ping
```

### 3. Submit a Task from the Browser Dashboard
1. Open `http://127.0.0.1:8765` and paste the dashboard token printed at startup.
2. Click **＋ Submit Task** in the sidebar.
3. Choose a workload (`Matrix multiplication`, `Prime sieve`, `Fibonacci computation`, `Data processing`, `CPU benchmark`, `Batch computation`, `Factorial`, `Arithmetic sum`).
4. Click **Submit to MeshWeaver** and watch live lifecycle stages (`CREATED → SUBMITTED → QUEUED → SCHEDULED → ASSIGNED → COMPLETED`) and the returned remote result.

### 4. CLI Usage
```bat
.venv\Scripts\python.exe -m meshweaver version
.venv\Scripts\python.exe -m meshweaver node status --token <TOKEN>
.venv\Scripts\python.exe -m meshweaver peers --token <TOKEN>
.venv\Scripts\python.exe -m meshweaver submit fibonacci --kwargs "{\"n\":25}" --token <TOKEN>
.venv\Scripts\python.exe -m meshweaver tasks --token <TOKEN>
.venv\Scripts\python.exe -m meshweaver health --token <TOKEN>
```
The `submit` command accepts only the validated dashboard workload catalog. The launcher prints a generated dashboard token unless a sufficiently long `MESHWEAVER_DASHBOARD_TOKEN` was supplied in the environment. The browser API is loopback-only and requires this token.

### 5. Configuration
Use the `development`, `cluster-demo`, `edge-small`, or `constrained` profile, then override supported values with CLI options or a JSON `NodeConfig` file. TLS is optional and applies to TCP; when enabled, configure a distinct certificate fingerprint for each remote node identity. See [Deployment](DEPLOYMENT.md) and [Security Setup](MESHWEAVER_SECURITY_SETUP.md) before enabling TLS or serialized Python tasks.

### 6. Python Developer API
```python
import asyncio
from meshweaver import MeshClient, NodeConfig

async def main() -> None:
    cfg = NodeConfig.from_profile(
        "development",
        listen_port=9100,
        bootstrap_peers=[("127.0.0.1", 9000)],
    )
    async with MeshClient(cfg) as mesh:
        task = await mesh.submit_task("matrix_multiply", {
            "left": [[1, 2], [3, 4]],
            "right": [[5, 6], [7, 8]],
        })
        result = await mesh.wait_for_result(task.task_id, timeout=15.0)
        print(result)

asyncio.run(main())
```

---

## Testing & Benchmarks

```bat
.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\ruff.exe format --check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\python.exe -m compileall -q src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\python.exe scripts\dev\verify_10_node_cluster.py --nodes 10 --timeout 90 --report-dir reports\cluster_verification
```
The latest recorded result is **411 tests passed**. The December 18, 2026 live 10-node acceptance run passed; see the [latest run report](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.md), its [JSON evidence](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.json), and [Final Acceptance Report](FINAL_ACCEPTANCE_REPORT.md). Re-running the verifier starts and stops its own test processes and writes timestamped reports and retained logs.

---

## Documentation Index

- [Architecture](ARCHITECTURE.md)
- [API Reference](API_REFERENCE.md)
- [Security](SECURITY.md)
- [Deployment Guide](DEPLOYMENT.md)
- [Testing](TESTING.md)
- [Benchmarks](BENCHMARKS.md)
- [Demo Guide](DEMO_GUIDE.md)
- [How to Run](HOW_TO_RUN_MESHWEAVER.md)
- [Final Acceptance Report](FINAL_ACCEPTANCE_REPORT.md)
- [Security Setup](MESHWEAVER_SECURITY_SETUP.md)
- [Weekly Progress](WEEKLY_PROGRESS.md)
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)

---

## Limitations & Future Improvements

- Peer and task state are stored in memory (not persisted across restarts).
- `cloudpickle` requires trusted peers; OS/container sandboxing is future work.
- UDP control traffic is unencrypted; TLS protects TCP only.
- An assigned/running remote task cannot currently be cancelled; cancellation is only available while a task is pending and undispatched.
- A worker at `max_concurrent_tasks` rejects the assignment before execution. The originating node records the rejection as failure and does not automatically retry it.
- The interactive terminal dashboard's live TTY refresh remains **NOT TESTED**; the browser dashboard and WebSocket task updates were verified.
- Retries provide at-least-once execution, not exactly-once; workloads should be idempotent.
- The 10-node acceptance run was performed on Windows loopback. Linux/Raspberry Pi deployment is documented but not verified on physical hardware.
