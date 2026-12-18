"""Reproducible MeshWeaver performance benchmark across 1, 2, 5, and 10 nodes."""

from __future__ import annotations

import asyncio
import json
import os
import platform
import socket
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from meshweaver.config import NodeConfig  # noqa: E402
from meshweaver.node import Node  # noqa: E402
from meshweaver.runtime import MeshWeaverRuntime  # noqa: E402
from meshweaver.tasks.executor import default_task_handlers  # noqa: E402


def _reserve_udp_ports(count: int) -> list[int]:
    sockets: list[socket.socket] = []
    ports: list[int] = []
    try:
        for _ in range(count):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind(("127.0.0.1", 0))
            sockets.append(s)
            ports.append(int(s.getsockname()[1]))
    finally:
        for s in sockets:
            s.close()
    return ports


async def benchmark_single_node_baseline(task_count: int = 20) -> dict[str, Any]:
    """Measure local handler baseline without network distribution."""
    handler = default_task_handlers()["bounded_compute"]
    latencies: list[float] = []
    started = time.perf_counter()
    for _ in range(task_count):
        t0 = time.perf_counter()
        handler({"start": 0, "end": 50000})
        latencies.append(time.perf_counter() - t0)
    total = time.perf_counter() - started
    return {
        "nodes": 1,
        "task_count": task_count,
        "total_wall_seconds": round(total, 4),
        "throughput_tasks_per_sec": round(task_count / total, 2),
        "mean_execution_seconds": round(statistics.mean(latencies), 6),
        "p95_execution_seconds": round(
            sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)], 6
        ),
    }


async def benchmark_cluster_size(
    node_count: int,
    task_count: int,
) -> dict[str, Any]:
    """Measure real startup, discovery, dispatch, execution, and result latency."""
    ports = _reserve_udp_ports(node_count)
    runtimes: list[MeshWeaverRuntime] = []

    t_start = time.perf_counter()
    bootstrap = MeshWeaverRuntime(
        NodeConfig.from_profile(
            "cluster-demo",
            listen_host="127.0.0.1",
            listen_port=ports[0],
            heartbeat_interval_seconds=0.5,
            heartbeat_timeout_seconds=8.0,
            gossip_interval_seconds=0.5,
            role="coordinator",
        ),
        node=Node(node_id=f"bench-{node_count}-01"),
    )
    await bootstrap.start()
    runtimes.append(bootstrap)

    for idx in range(1, node_count):
        rt = MeshWeaverRuntime(
            NodeConfig.from_profile(
                "cluster-demo",
                listen_host="127.0.0.1",
                listen_port=ports[idx],
                bootstrap_peers=[("127.0.0.1", ports[0])],
                heartbeat_interval_seconds=0.5,
                heartbeat_timeout_seconds=8.0,
                gossip_interval_seconds=0.5,
                role="worker",
            ),
            node=Node(node_id=f"bench-{node_count}-{idx + 1:02d}"),
            send_ping=True,
        )
        await rt.start()
        runtimes.append(rt)

    startup_seconds = time.perf_counter() - t_start

    # Wait until bootstrap sees all N-1 workers with fresh resource telemetry
    discovery_start = time.perf_counter()
    deadline = asyncio.get_running_loop().time() + 25.0
    while asyncio.get_running_loop().time() < deadline:
        peers = bootstrap.peer_registry.get_all_peers()
        fresh = [
            p
            for p in peers
            if p.status.value == "active"
            and p.cpu_percent is not None
            and p.resource_timestamp is not None
        ]
        if len(fresh) >= node_count - 1:
            break
        await asyncio.sleep(0.1)
    discovery_seconds = time.perf_counter() - discovery_start

    try:
        # Measure heartbeat RTTs and DHT lookup latency
        rtts = (
            list(bootstrap.heartbeat_manager.response_times.values())
            if bootstrap.heartbeat_manager
            else []
        )
        dht_t0 = time.perf_counter()
        dht_res = (
            await bootstrap.dht.lookup_peers(bootstrap.node.node_id)
            if bootstrap.dht
            else None
        )
        dht_lookup_seconds = time.perf_counter() - dht_t0

        # Submit concurrent burst of tasks
        assert bootstrap.task_executor is not None
        submit_t0 = time.perf_counter()
        tasks = []
        submit_times: dict[str, float] = {}
        for i in range(task_count):
            t_sub = time.perf_counter()
            task = await bootstrap.submit_task(
                "bounded_compute",
                {"start": 0, "end": 50000},
                name=f"bench-{node_count}-{i}",
            )
            submit_times[task.task_id] = t_sub
            tasks.append(task)
        submission_seconds = time.perf_counter() - submit_t0

        await asyncio.gather(
            *(
                bootstrap.task_executor.wait_for_result(t.task_id, timeout=30.0)
                for t in tasks
            )
        )
        burst_wall_seconds = time.perf_counter() - submit_t0

        e2e_latencies = []
        worker_exec_latencies = []
        worker_dist: Counter[str] = Counter()
        for t in tasks:
            res = bootstrap.task_executor.get_result(t.task_id) or {}
            worker_id = res.get("worker_id")
            if worker_id:
                worker_dist[worker_id] += 1
            if isinstance(res.get("execution_duration_seconds"), (int, float)):
                worker_exec_latencies.append(float(res["execution_duration_seconds"]))
            if t.completed_at is not None and t.created_at is not None:
                e2e_latencies.append(
                    max(0.0, (t.completed_at - t.created_at).total_seconds())
                )

        return {
            "nodes": node_count,
            "task_count": task_count,
            "startup_seconds": round(startup_seconds, 4),
            "discovery_and_telemetry_seconds": round(discovery_seconds, 4),
            "dht_lookup_seconds": round(dht_lookup_seconds, 4),
            "dht_peers_found": len(dht_res.peers) if dht_res else 0,
            "mean_heartbeat_rtt_ms": (
                round(statistics.mean(rtts) * 1000.0, 3) if rtts else None
            ),
            "submission_seconds": round(submission_seconds, 4),
            "burst_wall_seconds": round(burst_wall_seconds, 4),
            "throughput_tasks_per_sec": round(task_count / burst_wall_seconds, 2),
            "mean_e2e_latency_seconds": (
                round(statistics.mean(e2e_latencies), 4) if e2e_latencies else None
            ),
            "mean_worker_exec_seconds": (
                round(statistics.mean(worker_exec_latencies), 4)
                if worker_exec_latencies
                else None
            ),
            "distinct_workers_used": len(worker_dist),
            "worker_distribution": dict(sorted(worker_dist.items())),
        }
    finally:
        for rt in reversed(runtimes):
            await rt.stop()


def render_markdown(report: dict[str, Any]) -> str:
    env = report["environment"]
    lines = [
        "# MeshWeaver Benchmark Report",
        "",
        f"Generated: {report['generated_at']}",
        "",
        "## Environment",
        f"- OS: {env['platform']}",
        f"- Python: {env['python_version']}",
        f"- CPU cores: {env['cpu_count']}",
        "- Host: 127.0.0.1 loopback multi-runtime",
        "",
        "## Results",
        "",
        "| Cluster Size | Tasks | Startup (s) | Discovery (s) | DHT Lookup (s) | "
        "Wall Time (s) | Throughput (tasks/s) | Mean E2E Latency (s) | "
        "Mean Worker Exec (s) | Distinct Workers |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    b1 = report["single_node_baseline"]
    lines.append(
        f"| 1 (local baseline) | {b1['task_count']} | — | — | — | "
        f"{b1['total_wall_seconds']} | {b1['throughput_tasks_per_sec']} | — | "
        f"{b1['mean_execution_seconds']} | 1 |"
    )
    for row in report["cluster_runs"]:
        lines.append(
            f"| {row['nodes']} | {row['task_count']} | {row['startup_seconds']} | "
            f"{row['discovery_and_telemetry_seconds']} | {row['dht_lookup_seconds']} | "
            f"{row['burst_wall_seconds']} | {row['throughput_tasks_per_sec']} | "
            f"{row['mean_e2e_latency_seconds']} | {row['mean_worker_exec_seconds']} | "
            f"{row['distinct_workers_used']} |"
        )
    lines.extend(
        [
            "",
            "## Methodology & Limitations",
            "- All nodes ran concurrently on one machine over 127.0.0.1 loopback.",
            "- Dispatch loop interval is 0.5s in the runtime configuration.",
            "- End-to-end latency includes queueing, scheduling wait, TCP framing, "
            "worker execution, and result return.",
        ]
    )
    return "\n".join(lines) + "\n"


async def main() -> int:
    out_dir = PROJECT_ROOT / "reports" / "benchmarks"
    out_dir.mkdir(parents=True, exist_ok=True)

    baseline = await benchmark_single_node_baseline(20)
    runs = []
    for size, tasks in ((2, 12), (5, 20), (10, 30)):
        print(f"Benchmarking {size}-node cluster with {tasks} tasks...", flush=True)
        runs.append(await benchmark_cluster_size(size, tasks))

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "platform": platform.platform(),
            "python_version": platform.python_version(),
            "cpu_count": os.cpu_count(),
        },
        "single_node_baseline": baseline,
        "cluster_runs": runs,
    }
    json_path = out_dir / "latest_benchmark.json"
    md_path = out_dir / "latest_benchmark.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    print(f"JSON benchmark: {json_path}")
    print(f"Markdown benchmark: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
