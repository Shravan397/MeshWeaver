"""Select the best peer for executing a task."""

import time
from collections.abc import Iterable, Mapping
from math import isfinite
from typing import Any

from meshweaver.config import NodeConfig


def select_best_peer(
    peers: Iterable[Mapping[str, Any]],
    local_node_id: str | None = None,
    config: NodeConfig | None = None,
) -> Mapping[str, Any] | None:
    """Return the best fresh, active peer using CPU and available RAM.

    Peers with missing, invalid, or stale timestamps are rejected.
    Missing RAM metrics are tolerated because tasks currently have
    no declared memory requirement.

    Ranking:
        1. Lowest CPU usage.
        2. Highest available RAM when CPU usage is equal.
        3. Lexicographically smallest node ID for deterministic ties.

    The local node is excluded when local_node_id is provided.
    The heartbeat timeout comes from NodeConfig.
    Returns None when no suitable peer is available.
    """
    node_config = config if config is not None else NodeConfig()
    now = time.time()
    timeout = node_config.heartbeat_timeout_seconds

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

        if (
            isinstance(last_seen, bool)
            or not isinstance(last_seen, (int, float))
            or not isfinite(last_seen)
        ):
            continue

        age = now - last_seen
        if age < 0 or age > timeout:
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

        eligible_peers.append((float(cpu), -available_ram, node_id, peer))

    if not eligible_peers:
        return None

    eligible_peers.sort(key=lambda item: (item[0], item[1], item[2]))

    return eligible_peers[0][3]
