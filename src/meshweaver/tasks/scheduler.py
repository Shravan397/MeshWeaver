"""Select the best peer for executing a task."""

import hashlib
import time
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from math import isfinite
from typing import Any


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
