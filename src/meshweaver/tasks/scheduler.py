"""Select the best peer for executing a task with transparent resource scoring."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from math import isfinite
from typing import Any


@dataclass(frozen=True)
class SchedulerPolicy:
    """Configurable weights for transparent worker scoring (lower is better)."""

    cpu_weight: float = 1.0
    queue_load_weight: float = 10.0
    memory_pressure_weight: float = 0.15
    memory_availability_weight: float = 0.15
    freshness_penalty_per_second: float = 0.5
    network_health_penalty_per_ms: float = 0.02


@dataclass(frozen=True)
class WorkerScore:
    """Transparent breakdown of one candidate worker's scheduling score."""

    node_id: str
    eligible: bool
    total_score: float | None
    cpu_percent: float | None
    ram_percent: float | None
    ram_total_mb: float | None
    ram_available_mb: float | None
    active_tasks: int
    local_assigned_tasks: int
    freshness_age_seconds: float | None
    rtt_ms: float | None
    cpu_load_component: float
    memory_pressure_component: float
    memory_availability_component: float
    queue_load_component: float
    freshness_penalty_component: float
    network_health_penalty_component: float
    rejection_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SchedulerDecision:
    """Recorded explanation for one task scheduling decision."""

    timestamp: str
    task_id: str
    selected_worker_id: str | None
    reason: str
    selected_score: float | None
    candidate_count: int
    eligible_count: int
    worker_scores: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_workers(
    peers: Iterable[Mapping[str, Any]],
    *,
    local_node_id: str | None = None,
    heartbeat_timeout_seconds: float = 15.0,
    assignment_loads: Mapping[str, int] | None = None,
    response_times_seconds: Mapping[str, float] | None = None,
    policy: SchedulerPolicy | None = None,
) -> list[WorkerScore]:
    """Evaluate all known peers and return transparent score breakdowns."""
    active_policy = policy if policy is not None else SchedulerPolicy()
    local_loads = assignment_loads if assignment_loads is not None else {}
    rtts = response_times_seconds if response_times_seconds is not None else {}
    now = time.time()
    now_utc = datetime.now(timezone.utc)
    results: list[WorkerScore] = []

    for peer in peers:
        node_id = peer.get("node_id")
        if not isinstance(node_id, str) or not node_id.strip():
            continue
        if node_id == local_node_id:
            continue

        status = peer.get("status")
        cpu = peer.get("cpu_percent")
        ram_pct = peer.get("ram_percent")
        ram_total = peer.get("ram_total_mb")
        ram_avail = peer.get("ram_available_mb")
        last_seen = peer.get("last_seen")
        active_tasks = peer.get("active_tasks", 0)
        local_active = local_loads.get(node_id, 0)
        raw_rtt = rtts.get(node_id)
        rtt_ms = round(float(raw_rtt) * 1000.0, 2) if raw_rtt is not None else None

        def _reject(reason: str, age: float | None = None) -> WorkerScore:
            return WorkerScore(
                node_id=node_id,
                eligible=False,
                total_score=None,
                cpu_percent=cpu if isinstance(cpu, (int, float)) else None,
                ram_percent=ram_pct if isinstance(ram_pct, (int, float)) else None,
                ram_total_mb=(
                    ram_total if isinstance(ram_total, (int, float)) else None
                ),
                ram_available_mb=(
                    ram_avail if isinstance(ram_avail, (int, float)) else None
                ),
                active_tasks=active_tasks if isinstance(active_tasks, int) else 0,
                local_assigned_tasks=(
                    local_active if isinstance(local_active, int) else 0
                ),
                freshness_age_seconds=age,
                rtt_ms=rtt_ms,
                cpu_load_component=0.0,
                memory_pressure_component=0.0,
                memory_availability_component=0.0,
                queue_load_component=0.0,
                freshness_penalty_component=0.0,
                network_health_penalty_component=0.0,
                rejection_reason=reason,
            )

        if status != "active":
            results.append(_reject(f"peer status is {status!r}"))
            continue
        if (
            isinstance(last_seen, bool)
            or not isinstance(last_seen, (int, float))
            or not isfinite(last_seen)
        ):
            results.append(_reject("missing or invalid heartbeat timestamp"))
            continue
        peer_age = now - float(last_seen)
        if peer_age < 0 or peer_age > heartbeat_timeout_seconds:
            results.append(_reject("stale heartbeat", round(peer_age, 2)))
            continue

        res_age: float | None = peer_age
        resource_ts = peer.get("resource_timestamp")
        if resource_ts is not None:
            if not isinstance(resource_ts, str) or not resource_ts.strip():
                results.append(
                    _reject("invalid resource_timestamp", round(peer_age, 2))
                )
                continue
            try:
                parsed_res_ts = datetime.fromisoformat(
                    resource_ts.replace("Z", "+00:00").replace("z", "+00:00")
                )
            except ValueError:
                results.append(_reject("unparseable resource_timestamp"))
                continue
            if parsed_res_ts.tzinfo is None or parsed_res_ts.utcoffset() is None:
                results.append(_reject("resource_timestamp missing timezone"))
                continue
            res_age = (now_utc - parsed_res_ts.astimezone(timezone.utc)).total_seconds()
            if res_age < -5.0 or res_age > heartbeat_timeout_seconds:
                results.append(_reject("stale resource report", round(res_age, 2)))
                continue

        if (
            isinstance(cpu, bool)
            or not isinstance(cpu, (int, float))
            or not isfinite(cpu)
            or not 0 <= cpu <= 100
        ):
            results.append(_reject("missing or invalid CPU metric", res_age))
            continue

        if (
            isinstance(active_tasks, bool)
            or not isinstance(active_tasks, int)
            or active_tasks < 0
            or isinstance(local_active, bool)
            or not isinstance(local_active, int)
            or local_active < 0
        ):
            results.append(_reject("invalid active task count", res_age))
            continue

        if ram_avail is not None and (
            isinstance(ram_avail, bool)
            or not isinstance(ram_avail, (int, float))
            or not isfinite(ram_avail)
            or ram_avail < 0
        ):
            results.append(_reject("invalid available RAM metric", res_age))
            continue
        if ram_total is not None and (
            isinstance(ram_total, bool)
            or not isinstance(ram_total, (int, float))
            or not isfinite(ram_total)
            or ram_total <= 0
        ):
            results.append(_reject("invalid total RAM metric", res_age))
            continue
        if ram_total is not None and ram_avail is not None and ram_avail > ram_total:
            results.append(_reject("available RAM exceeds total RAM", res_age))
            continue

        total_load = active_tasks + local_active
        cpu_comp = round(float(cpu) * active_policy.cpu_weight, 3)
        queue_comp = round(total_load * active_policy.queue_load_weight, 3)
        mem_pct_val = (
            float(ram_pct)
            if isinstance(ram_pct, (int, float))
            and not isinstance(ram_pct, bool)
            and isfinite(ram_pct)
            else 0.0
        )
        mem_comp = round(mem_pct_val * active_policy.memory_pressure_weight, 3)
        availability_pct = (
            100.0 * (1.0 - float(ram_avail) / float(ram_total))
            if ram_avail is not None and ram_total is not None
            else 0.0
        )
        availability_comp = round(
            availability_pct * active_policy.memory_availability_weight,
            3,
        )
        freshness_comp = round(
            max(0.0, float(res_age or 0.0))
            * active_policy.freshness_penalty_per_second,
            3,
        )
        net_comp = round(
            (rtt_ms or 0.0) * active_policy.network_health_penalty_per_ms,
            3,
        )
        total = round(
            cpu_comp
            + queue_comp
            + mem_comp
            + availability_comp
            + freshness_comp
            + net_comp,
            3,
        )

        results.append(
            WorkerScore(
                node_id=node_id,
                eligible=True,
                total_score=total,
                cpu_percent=float(cpu),
                ram_percent=mem_pct_val if ram_pct is not None else None,
                ram_total_mb=float(ram_total) if ram_total is not None else None,
                ram_available_mb=float(ram_avail) if ram_avail is not None else None,
                active_tasks=active_tasks,
                local_assigned_tasks=local_active,
                freshness_age_seconds=round(max(0.0, float(res_age or 0.0)), 2),
                rtt_ms=rtt_ms,
                cpu_load_component=cpu_comp,
                memory_pressure_component=mem_comp,
                memory_availability_component=availability_comp,
                queue_load_component=queue_comp,
                freshness_penalty_component=freshness_comp,
                network_health_penalty_component=net_comp,
            )
        )

    results.sort(
        key=lambda item: (
            not item.eligible,
            item.total_score if item.total_score is not None else float("inf"),
            item.node_id,
        )
    )
    return results


def select_best_peer(
    peers: Iterable[Mapping[str, Any]],
    local_node_id: str | None = None,
    heartbeat_timeout_seconds: float = 15.0,
    assignment_loads: Mapping[str, int] | None = None,
) -> Mapping[str, Any] | None:
    """Return the best active peer, preserving the original selector API."""
    return _select_best_peer(
        peers,
        local_node_id=local_node_id,
        heartbeat_timeout_seconds=heartbeat_timeout_seconds,
        assignment_loads=assignment_loads,
    )


def select_best_peer_for_task(
    peers: Iterable[Mapping[str, Any]],
    task_id: str,
    local_node_id: str | None = None,
    heartbeat_timeout_seconds: float = 15.0,
    assignment_loads: Mapping[str, int] | None = None,
) -> Mapping[str, Any] | None:
    """Select a suitable worker with stable task-specific burst distribution."""
    return _select_best_peer(
        peers,
        local_node_id=local_node_id,
        heartbeat_timeout_seconds=heartbeat_timeout_seconds,
        assignment_loads=assignment_loads,
        task_id=task_id,
    )


def _select_best_peer(
    peers: Iterable[Mapping[str, Any]],
    local_node_id: str | None = None,
    heartbeat_timeout_seconds: float = 15.0,
    assignment_loads: Mapping[str, int] | None = None,
    task_id: str | None = None,
) -> Mapping[str, Any] | None:
    """Return the best active, recently seen peer using CPU, load, and RAM.

    Peers are rejected when their heartbeat timestamp is missing, invalid,
    in the future, or older than the configured heartbeat timeout.

    Missing RAM metrics are tolerated because tasks currently have
    no declared memory requirement.

    Active assignments add ten percentage points to the reported CPU score.
    This keeps CPU as the primary signal while avoiding repeated selection of
    the same peer when telemetry is unchanged during a dispatch burst.
    Local assignment counts supplement the worker-reported active task count.
    When task_id is supplied, current load and a stable task-specific hash
    spread assignments across the three lowest effective CPU scores. This
    bounded choice set prevents independent origins from pinning a burst to
    one peer before worker telemetry can reflect new assignments.
    Without task_id, exact ties are rotated by the origin ID.

    The local node is excluded when local_node_id is provided.
    Returns None when no suitable peer is available.
    """
    if (
        isinstance(heartbeat_timeout_seconds, bool)
        or not isinstance(heartbeat_timeout_seconds, (int, float))
        or not isfinite(heartbeat_timeout_seconds)
        or heartbeat_timeout_seconds <= 0
    ):
        raise ValueError("heartbeat_timeout_seconds must be a positive finite number")

    now = time.time()
    local_loads = assignment_loads if assignment_loads is not None else {}
    eligible_peers: list[tuple[float, int, float, float, str, Mapping[str, Any]]] = []

    for peer in peers:
        node_id = peer.get("node_id")
        status = peer.get("status")
        cpu = peer.get("cpu_percent")
        ram = peer.get("ram_available_mb")
        last_seen = peer.get("last_seen")
        active_tasks = peer.get("active_tasks", 0)
        local_active_tasks = local_loads.get(node_id, 0)

        if not isinstance(node_id, str) or not node_id.strip():
            continue

        if (
            isinstance(active_tasks, bool)
            or not isinstance(active_tasks, int)
            or active_tasks < 0
            or isinstance(local_active_tasks, bool)
            or not isinstance(local_active_tasks, int)
            or local_active_tasks < 0
        ):
            continue

        if node_id == local_node_id:
            continue

        if status != "active":
            continue

        # Reject peers with missing or invalid heartbeat timestamps.
        if (
            isinstance(last_seen, bool)
            or not isinstance(last_seen, (int, float))
            or not isfinite(last_seen)
        ):
            continue

        peer_age = now - last_seen

        # Reject future timestamps and peers older than the heartbeat timeout.
        if peer_age < 0 or peer_age > heartbeat_timeout_seconds:
            continue

        resource_ts = peer.get("resource_timestamp")
        if resource_ts is not None:
            if not isinstance(resource_ts, str) or not resource_ts.strip():
                continue
            try:
                parsed_res_ts = datetime.fromisoformat(
                    resource_ts.replace("Z", "+00:00").replace("z", "+00:00")
                )
            except ValueError:
                continue
            if parsed_res_ts.tzinfo is None or parsed_res_ts.utcoffset() is None:
                continue
            res_age = (
                datetime.now(timezone.utc) - parsed_res_ts.astimezone(timezone.utc)
            ).total_seconds()
            if res_age < -5.0 or res_age > heartbeat_timeout_seconds:
                continue

        if isinstance(cpu, bool) or not isinstance(cpu, (int, float)):
            continue

        if not isfinite(cpu) or not 0 <= cpu <= 100:
            continue

        if ram is not None:
            if isinstance(ram, bool) or not isinstance(ram, (int, float)):
                continue

            if not isfinite(ram) or ram < 0:
                continue

            available_ram = float(ram)
        else:
            available_ram = 0.0

        total_load = active_tasks + local_active_tasks
        effective_cpu = float(cpu) + (10.0 * total_load)
        eligible_peers.append(
            (effective_cpu, total_load, -available_ram, float(cpu), node_id, peer)
        )

    if not eligible_peers:
        return None

    if task_id is not None:
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string when provided")

        burst_candidates = sorted(
            eligible_peers,
            key=lambda item: (*item[:4], item[4]),
        )[:3]
        if len(burst_candidates) <= 2:
            return burst_candidates[0][-1]
        burst_candidates.sort(
            key=lambda item: (
                item[1],
                item[2],
                hashlib.sha256(f"{task_id}:{item[4]}".encode()).digest(),
            )
        )
        return burst_candidates[0][-1]

    sorted_ids = sorted(item[4] for item in eligible_peers)
    lexical_rank = {node_id: index for index, node_id in enumerate(sorted_ids)}
    origin_offset = (
        int.from_bytes(
            hashlib.sha256(local_node_id.encode("utf-8")).digest()[:8],
            byteorder="big",
        )
        % len(sorted_ids)
        if local_node_id is not None
        else 0
    )
    eligible_peers.sort(
        key=lambda item: (
            *item[:4],
            (lexical_rank[item[4]] - origin_offset) % len(sorted_ids),
        )
    )

    return eligible_peers[0][-1]
