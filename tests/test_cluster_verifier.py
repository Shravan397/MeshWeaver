from __future__ import annotations

from scripts.dev.verify_10_node_cluster import _has_full_peer_convergence


def test_peer_discovery_requires_complete_views_from_every_node() -> None:
    full_views = [{"discovered_peer_count": 2} for _ in range(3)]
    partial_view = [
        {"discovered_peer_count": 2},
        {"discovered_peer_count": 1},
        {"discovered_peer_count": 2},
    ]

    assert _has_full_peer_convergence(full_views, expected_nodes=3)
    assert not _has_full_peer_convergence(partial_view, expected_nodes=3)
    assert not _has_full_peer_convergence(full_views[:2], expected_nodes=3)
