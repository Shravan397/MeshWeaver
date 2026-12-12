
"""Select the best peer for executing a task."""

import time
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from math import isfinite
from typing import Any


def select_best_peer(
    peers: Iterable[Mapping[str, Any]],
    local_node_id: str | None = None,
    heartbeat_timeout_seconds: float = 15.0,
) -> Mapping[str, Any] | None:
    """Return the best active, recently seen peer using CPU and available RAM.

    Peers are rejected when their heartbeat timestamp is missing, invalid,
    in the future, or older than the configured heartbeat timeout.

    Missing RAM metrics are tolerated because tasks currently have
    no declared memory requirement.

    Ranking:
        1. Lowest CPU usage.
        2. Highest available RAM when CPU usage is equal.
        3. Lexicographically smallest node ID for deterministic ties.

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
    eligible_peers: list[tuple[float, float, str, Mapping[str, Any]]] = []

    for peer in peers:
        node_id = peer.get("node_id")
        status = peer.get("status")
        cpu = peer.get("cpu_percent")
        ram = peer.get("ram_available_mb")
        last_seen = peer.get("last_seen")

        if not isinstance(node_id, str) or not node_id.strip():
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

        eligible_peers.append(
            (float(cpu), -available_ram, node_id, peer)
        )

    if not eligible_peers:
        return None

    eligible_peers.sort(key=lambda item: (item[0], item[1], item[2]))

    return eligible_peers[0][3]
