# MeshWeaver API Reference

This document describes MeshWeaver's public Python Developer API, Configuration API, and Control Center HTTP/WebSocket API.

---

## 1. Python Developer API (`meshweaver.MeshClient`)

Import from the top-level package:

```python
from meshweaver import MeshClient, NodeConfig
```

### `MeshClient(config=None, *, node=None, send_ping=None, web_dashboard_token=None, web_dashboard_port=8765)`

High-level async context manager wrapping a real `MeshWeaverRuntime` node.

| Method | Signature | Description |
|---|---|---|
| `start()` | `async def start() -> MeshClient` | Starts UDP/TCP listeners, DHT, heartbeat, resource monitor, gossip, and dispatcher. |
| `close()` | `async def close() -> None` | Broadcasts `NODE_LEAVE` and stops all runtime services gracefully. |
| `submit()` | `async def submit(function, *args, timeout=30.0, **kwargs) -> Any` | Serializes and dispatches a Python callable to an authenticated remote worker and returns its output. Raises `RuntimeError` if failed. |
| `submit_task()` | `async def submit_task(task_type, payload, *, preferred_worker_id=None, name=None, timeout_seconds=None) -> Task` | Enqueues a built-in validated workload (`sum`, `matrix_multiply`, `primes_up_to`, `fibonacci`, `data_processing`, `batch_compute`, `bounded_compute`, `factorial`, `prime`, `transform`, `sha256`, `echo`, `delay`). |
| `wait_for_result()` | `async def wait_for_result(task_id, timeout=30.0) -> dict[str, Any]` | Awaits terminal state (`COMPLETED`, `FAILED`, `CANCELLED`, `EXPIRED`) and returns result metadata. |
| `get_task_status()` | `def get_task_status(task_id) -> str | None` | Returns current task status string or `None`. |
| `get_result()` | `def get_result(task_id) -> dict[str, Any] | None` | Returns stored result dict if completed. |
| `cancel_task()` | `def cancel_task(task_id, reason=...) -> bool` | Cancels a `PENDING`, undispatched task. Returns `False` for assigned/running work; remote execution cannot currently be interrupted. |
| `list_peers()` | `def list_peers() -> list[dict[str, Any]]` | Returns detached peer dictionaries from `PeerRegistry`. |
| `get_metrics()` | `def get_metrics() -> dict[str, Any]` | Returns CPU/RAM telemetry, gossip counters, and latest `MetricsCollector` sample. |
| `get_scheduler_decisions()` | `def get_scheduler_decisions() -> list[dict[str, Any]]` | Returns recorded scheduler decision explanations (newest first). |
| `get_events()` | `def get_events(*, category=None, limit=100) -> list[dict[str, Any]]` | Returns structured runtime events from `EventLog`. |

### Example

```python
import asyncio
from meshweaver import MeshClient, NodeConfig


def compute_square_sum(n: int) -> int:
    return sum(i * i for i in range(n))


async def main() -> None:
    config = NodeConfig.from_profile(
        "development",
        listen_port=9100,
        bootstrap_peers=[("127.0.0.1", 9000)],
        trusted_serialized_peers=[("worker-node-id", "127.0.0.1", 9000)],
        peer_signing_keys={"worker-node-id": "replace-with-32-plus-byte-shared-secret"},
    )
    async with MeshClient(config) as mesh:
        # Built-in safe workload (no HMAC key required):
        task = await mesh.submit_task("fibonacci", {"n": 25}, name="fib-demo")
        result = await mesh.wait_for_result(task.task_id, timeout=15.0)
        print("Worker:", result["worker_id"], "Output:", result["output"])


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 2. Configuration API (`meshweaver.NodeConfig`)

`NodeConfig` validates all runtime parameters on construction:

- `NodeConfig.from_profile(profile_name, **overrides)` — loads one of `development`, `cluster-demo`, `edge-small`, `constrained`.
- `NodeConfig.from_json_file(path)` — loads and validates JSON configuration.
- `config.to_safe_dict()` — returns configuration with shared secrets and private key paths redacted.
- `tls_peer_fingerprints` — maps each remote node ID to that node certificate's lowercase or uppercase 64-character SHA-256 DER fingerprint. TLS TCP messages are rejected unless the authenticated peer certificate matches the claimed `sender_id`; use a unique certificate per node.
- `max_concurrent_tasks` — hard worker-side execution limit. An assignment received at capacity is rejected before execution with `error_code="WORKER_AT_CAPACITY"`; it is not queued or automatically retried, so the origin records that assignment as failed.

---

## 3. Scheduler Scoring API (`meshweaver.tasks.scheduler`)

- `evaluate_workers(peers, *, local_node_id=None, heartbeat_timeout_seconds=15.0, assignment_loads=None, response_times_seconds=None, policy=None) -> list[WorkerScore]`
- `select_best_peer_for_task(peers, task_id, ...)`
- `SchedulerPolicy(cpu_weight=1.0, queue_load_weight=10.0, memory_pressure_weight=0.15, memory_availability_weight=0.15, freshness_penalty_per_second=0.5, network_health_penalty_per_ms=0.02)`

`TaskExecutor.dispatch_next()` selects from the eligible `WorkerScore` values. Scoring includes reported CPU, RAM pressure, available-to-total RAM ratio, worker-reported active tasks, local outstanding assignments, resource freshness, and RTT. Exact score ties are distributed deterministically by task ID.

---

## 4. Browser Dashboard HTTP & WebSocket API

All `/api/*` endpoints require `Authorization: Bearer <MESHWEAVER_DASHBOARD_TOKEN>`.

| Method & Path | Description |
|---|---|
| `GET /` | Serves the single-page Control Center HTML/CSS/JS application. |
| `GET /tasks/{uuid}` | Serves the SPA routed directly to the task details view. |
| `GET /ws?token=<token>` | Authenticated RFC 6455 WebSocket streaming live state JSON every 1s. |
| `GET /api/state` | Full cluster snapshot (nodes, topology, tasks, scheduler, metrics, events, fault tolerance, security, config, system). |
| `GET /api/nodes` | List of local and discovered peers with resource and endpoint telemetry. |
| `POST /api/tasks` | Submit a validated workload (`workload`, `args`, `kwargs`, optional `worker_id`, `name`, `timeout_seconds`). Returns `201 Created`. |
| `GET /api/tasks/{uuid}` | Detailed task state, lifecycle history, arguments, execution duration, and result/error. |
| `POST /api/tasks/{uuid}/cancel` | Cancel a `PENDING`, undispatched task. Returns `422` for assigned/running work because remote cancellation is not supported. |
| `GET /api/scheduler` | Live worker score breakdowns and recent scheduler decision history. |
| `GET /api/events` | Categorized runtime event stream. |
| `GET /api/metrics` | Time-series history of CPU, RAM, peer count, latency, and throughput. |
| `GET /api/security` | Non-secret TLS status, signature verification counters, and security rejections. |
| `GET /api/config` | Secret-redacted active `NodeConfig`. |
| `GET /api/system` | Host platform, Python version, MeshWeaver version, uptime, and endpoints. |
