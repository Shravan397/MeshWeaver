import math
import time

from meshweaver.tasks.scheduler import select_best_peer, select_best_peer_for_task


def with_fresh_last_seen(peers):
    """Give active test peers a recent heartbeat timestamp."""
    now = time.time()
    return [
        {
            **peer,
            "last_seen": now,
        }
        if peer.get("status") == "active"
        else peer.copy()
        for peer in peers
    ]


def test_selects_peer_with_lowest_cpu():
    peers = with_fresh_last_seen(
        [
            {"node_id": "node-1", "status": "active", "cpu_percent": 70},
            {"node_id": "node-2", "status": "active", "cpu_percent": 20},
            {"node_id": "node-3", "status": "active", "cpu_percent": 45},
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-2"


def test_ignores_inactive_peers():
    peers = with_fresh_last_seen(
        [
            {"node_id": "node-1", "status": "inactive", "cpu_percent": 5},
            {"node_id": "node-2", "status": "active", "cpu_percent": 30},
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-2"


def test_excludes_local_node():
    peers = with_fresh_last_seen(
        [
            {"node_id": "local", "status": "active", "cpu_percent": 5},
            {"node_id": "remote", "status": "active", "cpu_percent": 30},
        ]
    )

    result = select_best_peer(peers, local_node_id="local")

    assert result["node_id"] == "remote"


def test_returns_none_when_no_valid_peer_exists():
    peers = with_fresh_last_seen(
        [
            {"node_id": "node-1", "status": "inactive", "cpu_percent": 10},
            {"node_id": "node-2", "status": "active", "cpu_percent": None},
        ]
    )

    assert select_best_peer(peers) is None


def test_rejects_invalid_cpu_values():
    peers = with_fresh_last_seen(
        [
            {"node_id": "node-1", "status": "active", "cpu_percent": -5},
            {"node_id": "node-2", "status": "active", "cpu_percent": 101},
            {"node_id": "node-3", "status": "active", "cpu_percent": math.nan},
            {"node_id": "node-4", "status": "active", "cpu_percent": True},
            {"node_id": "node-5", "status": "active", "cpu_percent": 25},
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-5"


def test_returns_none_for_empty_peer_list():
    assert select_best_peer([]) is None


def test_prefers_more_available_ram_when_cpu_is_equal():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 500,
            },
            {
                "node_id": "node-2",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 2000,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-2"


def test_assignment_load_prevents_repeated_selection_of_the_lowest_cpu_peer():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-a",
                "status": "active",
                "cpu_percent": 5,
                "active_tasks": 1,
                "ram_available_mb": 1000,
            },
            {
                "node_id": "node-b",
                "status": "active",
                "cpu_percent": 10,
                "active_tasks": 0,
                "ram_available_mb": 1000,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-b"


def test_local_assignment_load_is_included_in_peer_selection():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-a",
                "status": "active",
                "cpu_percent": 5,
                "ram_available_mb": 1000,
            },
            {
                "node_id": "node-b",
                "status": "active",
                "cpu_percent": 10,
                "ram_available_mb": 1000,
            },
        ]
    )

    result = select_best_peer(peers, assignment_loads={"node-a": 1})

    assert result["node_id"] == "node-b"


def test_independent_origins_rotate_exact_scheduler_ties():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": f"node-{suffix}",
                "status": "active",
                "cpu_percent": 10,
                "ram_available_mb": 1000,
            }
            for suffix in "abcde"
        ]
    )

    selected_for_origin_a = select_best_peer(peers, local_node_id="origin-a")
    selected_for_origin_b = select_best_peer(peers, local_node_id="origin-b")

    assert selected_for_origin_a["node_id"] != selected_for_origin_b["node_id"]


def test_task_ids_spread_burst_assignments_across_near_equal_cpu_peers():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": f"worker-{suffix}",
                "status": "active",
                "cpu_percent": cpu,
                "ram_available_mb": 1000,
            }
            for suffix, cpu in (("a", 10), ("b", 20), ("c", 30), ("d", 80))
        ]
    )

    workers = {
        select_best_peer_for_task(peers, task_id=f"task-{index}")["node_id"]
        for index in range(12)
    }

    assert workers == {"worker-a", "worker-b", "worker-c"}


def test_task_id_does_not_override_meaningful_cpu_difference():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "worker-a",
                "status": "active",
                "cpu_percent": 1,
                "ram_available_mb": 1000,
            },
            {
                "node_id": "worker-b",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 1000,
            },
        ]
    )

    for index in range(12):
        result = select_best_peer_for_task(peers, task_id=f"task-{index}")
        assert result["node_id"] == "worker-a"


def test_rejects_negative_ram():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": 10,
                "ram_available_mb": -100,
            },
            {
                "node_id": "node-2",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 500,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-2"


def test_handles_missing_ram():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": 10,
            },
            {
                "node_id": "node-2",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 1000,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-1"


def test_rejects_invalid_ram_values():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": 10,
                "ram_available_mb": math.nan,
            },
            {
                "node_id": "node-2",
                "status": "active",
                "cpu_percent": 15,
                "ram_available_mb": True,
            },
            {
                "node_id": "node-3",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 500,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-3"


def test_returns_none_when_all_peers_are_invalid():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": 101,
                "ram_available_mb": 1000,
            },
            {
                "node_id": "node-2",
                "status": "inactive",
                "cpu_percent": 10,
                "ram_available_mb": 1000,
            },
        ]
    )

    assert select_best_peer(peers) is None


def test_selection_does_not_modify_peer_data():
    peers = [
        {
            "node_id": "node-1",
            "status": "active",
            "cpu_percent": 20,
            "ram_available_mb": 500,
            "last_seen": time.time(),
        },
        {
            "node_id": "node-2",
            "status": "active",
            "cpu_percent": 20,
            "ram_available_mb": 1000,
            "last_seen": time.time(),
        },
    ]

    original = [peer.copy() for peer in peers]

    select_best_peer(peers)

    assert peers == original


def test_selection_is_deterministic():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-2",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 1000,
            },
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 1000,
            },
        ]
    )

    first = select_best_peer(peers)
    second = select_best_peer(peers)

    assert first["node_id"] == second["node_id"]


def test_rejects_infinite_cpu():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": math.inf,
                "ram_available_mb": 1000,
            },
            {
                "node_id": "node-2",
                "status": "active",
                "cpu_percent": 30,
                "ram_available_mb": 500,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-2"


def test_rejects_infinite_ram():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-1",
                "status": "active",
                "cpu_percent": 10,
                "ram_available_mb": math.inf,
            },
            {
                "node_id": "node-2",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 500,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-2"


def test_deterministic_tie_uses_node_id():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "node-z",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 1000,
            },
            {
                "node_id": "node-a",
                "status": "active",
                "cpu_percent": 20,
                "ram_available_mb": 1000,
            },
        ]
    )

    result = select_best_peer(peers)

    assert result["node_id"] == "node-a"


def test_rejects_stale_active_peer():
    peers = [
        {
            "node_id": "stale-node",
            "status": "active",
            "cpu_percent": 5,
            "last_seen": time.time() - 20,
        },
        {
            "node_id": "fresh-node",
            "status": "active",
            "cpu_percent": 30,
            "last_seen": time.time(),
        },
    ]

    result = select_best_peer(
        peers,
        heartbeat_timeout_seconds=15,
    )

    assert result["node_id"] == "fresh-node"


def test_rejects_peer_with_missing_last_seen():
    peers = [
        {
            "node_id": "node-1",
            "status": "active",
            "cpu_percent": 10,
        }
    ]

    assert select_best_peer(peers) is None


def test_returns_none_when_all_active_peers_are_stale():
    peers = [
        {
            "node_id": "node-1",
            "status": "active",
            "cpu_percent": 10,
            "last_seen": time.time() - 30,
        },
        {
            "node_id": "node-2",
            "status": "active",
            "cpu_percent": 20,
            "last_seen": time.time() - 25,
        },
    ]

    assert (
        select_best_peer(
            peers,
            heartbeat_timeout_seconds=15,
        )
        is None
    )


def test_uses_custom_heartbeat_timeout():
    peers = [
        {
            "node_id": "node-1",
            "status": "active",
            "cpu_percent": 20,
            "last_seen": time.time() - 20,
        }
    ]

    result = select_best_peer(
        peers,
        heartbeat_timeout_seconds=30,
    )

    assert result["node_id"] == "node-1"


def test_rejects_invalid_last_seen_values():
    invalid_values = [None, "invalid", True, math.nan, math.inf, -math.inf]

    peers = [
        {
            "node_id": f"node-{index}",
            "status": "active",
            "cpu_percent": 10,
            "last_seen": value,
        }
        for index, value in enumerate(invalid_values)
    ]

    assert select_best_peer(peers) is None


def test_rejects_stale_resource_timestamp():
    from datetime import datetime, timedelta, timezone

    stale_ts = (datetime.now(timezone.utc) - timedelta(seconds=25)).isoformat()
    fresh_ts = datetime.now(timezone.utc).isoformat()
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "stale-metrics-node",
                "status": "active",
                "cpu_percent": 5,
                "resource_timestamp": stale_ts,
            },
            {
                "node_id": "fresh-metrics-node",
                "status": "active",
                "cpu_percent": 30,
                "resource_timestamp": fresh_ts,
            },
        ]
    )

    result = select_best_peer(peers, heartbeat_timeout_seconds=15)

    assert result["node_id"] == "fresh-metrics-node"


def test_rejects_invalid_resource_timestamp():
    peers = with_fresh_last_seen(
        [
            {
                "node_id": "bad-ts-node",
                "status": "active",
                "cpu_percent": 5,
                "resource_timestamp": "not-a-timestamp",
            },
            {
                "node_id": "valid-node",
                "status": "active",
                "cpu_percent": 40,
            },
        ]
    )

    result = select_best_peer(peers, heartbeat_timeout_seconds=15)

    assert result["node_id"] == "valid-node"
