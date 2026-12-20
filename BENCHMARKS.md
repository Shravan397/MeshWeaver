# MeshWeaver Benchmarks

## 1. Methodology

Benchmarks are executed with the reproducible script `scripts/dev/benchmark_cluster.py`, which runs:
- **Single-node local baseline**: 20 sequential `bounded_compute` executions (`start=0, end=50000`) directly via the task handler.
- **Distributed cluster runs (2, 5, and 10 live `MeshWeaverRuntime` nodes)**: Concurrent burst submissions from the coordinator node over real UDP discovery/gossip/heartbeats and real framed TCP task dispatch/result delivery on `127.0.0.1` loopback.

Machine-readable and Markdown reports are saved to:
- `reports/benchmarks/latest_benchmark.json`
- `reports/benchmarks/latest_benchmark.md`

Re-run at any time:
```bash
.venv\Scripts\python.exe scripts/dev/benchmark_cluster.py
```

---

## 2. Measured Results (2026-12-18)

- **OS**: Windows-11-10.0.26300-SP0
- **Python**: 3.13.5
- **CPU cores**: 12
- **Workload**: `bounded_compute(start=0, end=50000)`

| Cluster Size | Tasks | Startup (s) | Discovery + Fresh Telemetry (s) | DHT Lookup (s) | Burst Wall Time (s) | Throughput (tasks/s) | Mean E2E Latency (s) | Mean Worker Exec (s) | Distinct Workers Used |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 (local baseline) | 20 | — | — | — | 0.2527 | 79.15 | — | 0.01263 | 1 |
| 2 | 12 | 0.1699 | 0.5424 | 0.0087 | 6.1940 | 1.94 | 3.3489 | 0.0115 | 1 |
| 5 | 20 | 0.0534 | 0.5408 | 0.0337 | 10.2904 | 1.94 | 5.4140 | 0.0082 | 4 |
| 10 | 30 | 0.0829 | 0.6394 | 0.2070 | 18.2232 | 1.65 | 9.3818 | 0.0283 | 8 |

### Observed Worker Distribution (10-Node Run, 30 Tasks)
- `bench-10-02`: 11 tasks
- `bench-10-03`: 7 tasks
- `bench-10-04`: 1 task
- `bench-10-05`: 2 tasks
- `bench-10-06`: 1 task
- `bench-10-08`: 3 tasks
- `bench-10-09`: 2 tasks
- `bench-10-10`: 3 tasks
- **Total**: 30/30 completed across **8 distinct remote workers**, mean heartbeat RTT `139.198 ms`, 9 DHT peers discovered.

---

## 3. Analysis & Limitations

1. **Dispatch Cadence**: `dispatch_tasks_loop` dispatches one queued task per `0.5s` tick by design (`interval=0.5`), which caps burst dispatch throughput at ~2 tasks/second regardless of cluster size. That is why 2-, 5-, and 10-node burst throughput is ~1.65–1.94 tasks/s even though worker execution time is only 8–28 ms.
2. **Loopback Contention**: All 10 nodes share a single host CPU/NIC (`127.0.0.1`), which increases heartbeat RTT from `11.56 ms` (2 nodes) to `139.20 ms` (10 nodes).
3. **E2E vs Execution Time**: End-to-end latency (`3.35s`–`9.38s`) is dominated by queue wait behind the `0.5s` dispatch loop interval rather than remote computation (`0.008s`–`0.028s`).
