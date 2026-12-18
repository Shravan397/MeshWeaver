# MeshWeaver Benchmark Report

Generated: 2026-12-18T15:41:56.037924+00:00

## Environment
- OS: Windows-11-10.0.26300-SP0
- Python: 3.13.5
- CPU cores: 12
- Host: 127.0.0.1 loopback multi-runtime

## Results

| Cluster Size | Tasks | Startup (s) | Discovery (s) | DHT Lookup (s) | Wall Time (s) | Throughput (tasks/s) | Mean E2E Latency (s) | Mean Worker Exec (s) | Distinct Workers |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 (local baseline) | 20 | — | — | — | 0.2527 | 79.15 | — | 0.01263 | 1 |
| 2 | 12 | 0.1699 | 0.5424 | 0.0087 | 6.194 | 1.94 | 3.3489 | 0.0115 | 1 |
| 5 | 20 | 0.0534 | 0.5408 | 0.0337 | 10.2904 | 1.94 | 5.414 | 0.0082 | 4 |
| 10 | 30 | 0.0829 | 0.6394 | 0.207 | 18.2232 | 1.65 | 9.3818 | 0.0283 | 8 |

## Methodology & Limitations
- All nodes ran concurrently on one machine over 127.0.0.1 loopback.
- Dispatch loop interval is 0.5s in the runtime configuration.
- End-to-end latency includes queueing, scheduling wait, TCP framing, worker execution, and result return.
