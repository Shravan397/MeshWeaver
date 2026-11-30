"""Unit tests for the Kademlia DHT routing and lookup foundation."""

from __future__ import annotations

import pytest

from meshweaver.network.dht import (
    DEFAULT_K,
    ID_BITS,
    MAX_NODE_ID,
    BucketFullError,
    DuplicatePeerError,
    InvalidNodeIDError,
    KBucket,
    MalformedPeerError,
    RoutingTable,
    SelfNodeError,
    node_id_to_int,
    xor_distance,
)
from meshweaver.network.peer_registry import PeerRecord


def make_peer(
    node_id: str | int,
    host: str = "127.0.0.1",
    port: int = 9001,
    cpu_percent: float | None = None,
) -> PeerRecord:
    """Build a deterministic PeerRecord for testing."""
    return PeerRecord(
        node_id=node_id,  # type: ignore[arg-type]
        host=host,
        port=port,
        cpu_percent=cpu_percent,
        last_seen=1000.0,
    )


# ---------------------------------------------------------------------------
# Node ID and XOR distance (Cases 1 - 6)
# ---------------------------------------------------------------------------


def test_xor_distance_identical_ids() -> None:
    """1. Identical IDs produce distance zero."""
    assert xor_distance(10, 10) == 0
    assert xor_distance("node-alpha", "node-alpha") == 0


def test_xor_distance_different_ids() -> None:
    """2. Different IDs produce the expected XOR distance."""
    assert xor_distance(10, 12) == 6
    assert xor_distance(12, 10) == 6


def test_xor_distance_smallest_valid_ids() -> None:
    """3. Smallest valid IDs (0) compute distance accurately."""
    assert xor_distance(0, 0) == 0
    assert xor_distance(0, 1) == 1


def test_xor_distance_largest_valid_ids() -> None:
    """4. Largest valid 160-bit IDs compute distance accurately."""
    assert xor_distance(MAX_NODE_ID, MAX_NODE_ID) == 0
    assert xor_distance(0, MAX_NODE_ID) == MAX_NODE_ID
    assert xor_distance(MAX_NODE_ID, MAX_NODE_ID - 1) == 1


@pytest.mark.parametrize(
    "bad_id",
    [
        "",
        "   ",
        None,
        True,
        False,
        -1,
        MAX_NODE_ID + 1,
        3.14,
        [],
    ],
)
def test_invalid_node_ids_rejected(bad_id: object) -> None:
    """5. Malformed, empty, boolean, and out-of-range IDs are rejected."""
    with pytest.raises(InvalidNodeIDError):
        node_id_to_int(bad_id)  # type: ignore[arg-type]

    with pytest.raises(InvalidNodeIDError):
        xor_distance(bad_id, 1)  # type: ignore[arg-type]


def test_deterministic_node_id_conversion() -> None:
    """6. Converting the same string or integer node ID is deterministic."""
    first = node_id_to_int("node-1234abcd")
    second = node_id_to_int("node-1234abcd")
    assert first == second
    assert 0 <= first <= MAX_NODE_ID
    assert node_id_to_int(42) == 42


# ---------------------------------------------------------------------------
# KBucket (Cases 7 - 14)
# ---------------------------------------------------------------------------


def test_kbucket_invalid_capacity() -> None:
    """Invalid bucket capacity is rejected."""
    with pytest.raises(ValueError):
        KBucket(k=0)
    with pytest.raises(ValueError):
        KBucket(k=-5)
    with pytest.raises(ValueError):
        KBucket(k=True)  # type: ignore[arg-type]


def test_kbucket_add_single_peer() -> None:
    """7. Add a single peer to a K-bucket."""
    bucket = KBucket(k=4)
    peer = make_peer("node-1", port=9001)
    added = bucket.add(peer)

    assert added.node_id == "node-1"
    assert len(bucket) == 1
    assert bucket.contains("node-1")


def test_kbucket_add_multiple_peers() -> None:
    """8. Add multiple distinct peers to a K-bucket."""
    bucket = KBucket(k=4)
    for idx in range(3):
        bucket.add(make_peer(f"node-{idx}", port=9000 + idx))

    assert len(bucket) == 3
    assert [p.node_id for p in bucket.get_peers()] == ["node-0", "node-1", "node-2"]


def test_kbucket_reject_duplicate_insertion() -> None:
    """9. Duplicate peer insertion raises DuplicatePeerError without duplicating."""
    bucket = KBucket(k=4)
    bucket.add(make_peer("node-1", port=9001))

    with pytest.raises(DuplicatePeerError):
        bucket.add(make_peer("node-1", port=9002))

    assert len(bucket) == 1
    assert bucket.get("node-1").port == 9001  # type: ignore[union-attr]


def test_kbucket_update_existing_peer() -> None:
    """10. Updating an existing peer modifies it without creating a duplicate."""
    bucket = KBucket(k=4)
    bucket.add(make_peer("node-1", port=9001, cpu_percent=20.0))

    updated = bucket.update(make_peer("node-1", port=9101, cpu_percent=55.0))
    assert len(bucket) == 1
    assert updated.port == 9101
    assert updated.cpu_percent == 55.0
    assert bucket.get("node-1").port == 9101  # type: ignore[union-attr]


def test_kbucket_remove_existing_peer() -> None:
    """11. Removing an existing peer returns True and deletes it."""
    bucket = KBucket(k=4)
    bucket.add(make_peer("node-1"))

    assert bucket.remove("node-1") is True
    assert not bucket.contains("node-1")
    assert len(bucket) == 0


def test_kbucket_remove_nonexistent_peer() -> None:
    """12. Removing a nonexistent peer returns False cleanly."""
    bucket = KBucket(k=4)
    assert bucket.remove("node-missing") is False


def test_kbucket_capacity_enforcement() -> None:
    """13. Full bucket rejects new peers without discarding existing entries."""
    bucket = KBucket(k=2)
    bucket.add(make_peer("node-1", port=9001))
    bucket.add(make_peer("node-2", port=9002))
    assert bucket.is_full()

    with pytest.raises(BucketFullError):
        bucket.add(make_peer("node-3", port=9003))

    assert len(bucket) == 2
    assert [p.node_id for p in bucket.get_peers()] == ["node-1", "node-2"]


def test_kbucket_most_recently_seen_ordering() -> None:
    """14. Updating a peer moves it to the most-recently-seen tail position."""
    bucket = KBucket(k=3)
    bucket.add(make_peer("node-1", port=9001))
    bucket.add(make_peer("node-2", port=9002))
    bucket.add(make_peer("node-3", port=9003))

    bucket.update(make_peer("node-1", port=9011))

    assert [p.node_id for p in bucket.get_peers()] == ["node-2", "node-3", "node-1"]


def test_kbucket_rejects_malformed_peer() -> None:
    """Malformed PeerRecord objects or invalid ports are rejected."""
    bucket = KBucket(k=4)
    with pytest.raises(MalformedPeerError):
        bucket.add("not-a-peer")  # type: ignore[arg-type]

    bad_port_peer = make_peer("node-1", port=70000)
    with pytest.raises(MalformedPeerError):
        bucket.add(bad_port_peer)


# ---------------------------------------------------------------------------
# RoutingTable (Cases 15 - 25)
# ---------------------------------------------------------------------------


def test_routing_table_initialization_and_bucket_count() -> None:
    """15 & 16. RoutingTable initializes with local ID and 160 buckets."""
    table = RoutingTable(local_node_id=0)
    assert table.local_node_id == 0
    assert table.k == DEFAULT_K
    assert len(table.buckets) == ID_BITS == 160
    assert table.peer_count() == 0


def test_routing_table_adds_peer_to_correct_bucket() -> None:
    """17. Peer is placed into the bucket matching floor(log2(xor_distance))."""
    table = RoutingTable(local_node_id=0)

    # Distance = 1 (2^0) -> bucket 0
    p0 = make_peer(1, port=9001)
    # Distance = 8 (2^3) -> bucket 3
    p3 = make_peer(8, port=9002)
    # Distance = 2^159 -> bucket 159
    p159 = make_peer(1 << 159, port=9003)

    table.add_peer(p0)
    table.add_peer(p3)
    table.add_peer(p159)

    assert table.get_bucket_index(1) == 0
    assert table.get_bucket_index(8) == 3
    assert table.get_bucket_index(1 << 159) == 159

    assert table.buckets[0].contains(1)
    assert table.buckets[3].contains(8)
    assert table.buckets[159].contains(1 << 159)


def test_routing_table_rejects_local_node_insertion() -> None:
    """18. Local node cannot be inserted as a remote peer."""
    table = RoutingTable(local_node_id="node-self")
    with pytest.raises(SelfNodeError):
        table.add_peer(make_peer("node-self"))

    assert table.peer_count() == 0


def test_routing_table_rejects_duplicate_peer_ids() -> None:
    """19. Duplicate peer IDs raise DuplicatePeerError."""
    table = RoutingTable(local_node_id=0)
    table.add_peer(make_peer(4, port=9001))

    with pytest.raises(DuplicatePeerError):
        table.add_peer(make_peer(4, port=9002))

    assert table.peer_count() == 1


def test_routing_table_update_existing_peer() -> None:
    """20. Updating an existing peer updates metadata without duplication."""
    table = RoutingTable(local_node_id=0)
    table.add_peer(make_peer(4, host="127.0.0.1", port=9001))

    updated = table.update_peer(make_peer(4, host="127.0.0.2", port=9050))
    assert updated.host == "127.0.0.2"
    assert updated.port == 9050
    assert table.peer_count() == 1


def test_routing_table_remove_peer() -> None:
    """21. Removing a peer removes it from its bucket."""
    table = RoutingTable(local_node_id=0)
    table.add_peer(make_peer(4))

    assert table.remove_peer(4) is True
    assert table.remove_peer(4) is False
    assert table.peer_count() == 0


def test_routing_table_find_peer_by_id() -> None:
    """22. Finding a peer by ID returns the peer or None."""
    table = RoutingTable(local_node_id=0)
    table.add_peer(make_peer(8, port=9008))

    found = table.find_peer(8)
    assert found is not None
    assert found.port == 9008
    assert table.find_peer(99) is None
    assert table.find_peer(0) is None


def test_routing_table_get_all_peers_and_count() -> None:
    """23 & 24. Return all known peers and accurate total peer count."""
    table = RoutingTable(local_node_id=0)
    table.add_peer(make_peer(1, port=9001))
    table.add_peer(make_peer(2, port=9002))
    table.add_peer(make_peer(16, port=9003))

    all_peers = table.get_all_peers()
    assert len(all_peers) == 3
    assert table.peer_count() == 3
    assert {p.node_id for p in all_peers} == {1, 2, 16}


def test_routing_table_handles_invalid_peer_ids() -> None:
    """25. Invalid IDs raise InvalidNodeIDError across routing table methods."""
    with pytest.raises(InvalidNodeIDError):
        RoutingTable(local_node_id="")

    table = RoutingTable(local_node_id=0)
    with pytest.raises(InvalidNodeIDError):
        table.get_bucket_index("")
    with pytest.raises(InvalidNodeIDError):
        table.find_peer(-1)
    with pytest.raises(InvalidNodeIDError):
        table.remove_peer(MAX_NODE_ID + 1)


# ---------------------------------------------------------------------------
# Closest-peer lookup (Cases 26 - 31)
# ---------------------------------------------------------------------------


def test_closest_peers_sorted_by_ascending_xor_distance() -> None:
    """26. Lookup returns peers ordered by ascending XOR distance to target."""
    table = RoutingTable(local_node_id=0)
    # Target = 10 (binary 1010)
    # Distances to 10:
    #   11 (1011) -> 10 ^ 11 = 1
    #   8  (1000) -> 10 ^ 8  = 2
    #   14 (1110) -> 10 ^ 14 = 4
    #   2  (0010) -> 10 ^ 2  = 8
    for pid in (2, 14, 8, 11):
        table.add_peer(make_peer(pid, port=9000 + pid))

    closest = table.get_closest_peers(target_id=10, count=4)
    assert [p.node_id for p in closest] == [11, 8, 14, 2]

    via_find = table.find_closest_nodes(target_id=10, count=4)
    assert [p.node_id for p in via_find] == [11, 8, 14, 2]


def test_closest_peers_respects_count_limit() -> None:
    """27. Lookup returns at most ``count`` peers."""
    table = RoutingTable(local_node_id=0)
    for pid in (1, 2, 4, 8, 16):
        table.add_peer(make_peer(pid))

    closest = table.get_closest_peers(target_id=1, count=2)
    assert len(closest) == 2
    assert [p.node_id for p in closest] == [1, 2]


def test_closest_peers_empty_table_returns_empty_list() -> None:
    """28. Lookup on an empty routing table returns an empty list."""
    table = RoutingTable(local_node_id=0)
    assert table.get_closest_peers(target_id=10) == []


def test_closest_peers_count_zero_returns_empty_list() -> None:
    """29. Lookup with count=0 returns an empty list."""
    table = RoutingTable(local_node_id=0)
    table.add_peer(make_peer(1))
    assert table.get_closest_peers(target_id=1, count=0) == []


def test_closest_peers_invalid_count_raises() -> None:
    """30. Negative or boolean count raises ValueError."""
    table = RoutingTable(local_node_id=0)
    table.add_peer(make_peer(1))

    with pytest.raises(ValueError):
        table.get_closest_peers(target_id=1, count=-1)
    with pytest.raises(ValueError):
        table.get_closest_peers(target_id=1, count=True)  # type: ignore[arg-type]


def test_closest_peers_never_returns_local_node() -> None:
    """31. Even when searching for local_node_id, local node is never returned."""
    table = RoutingTable(local_node_id=10)
    table.add_peer(make_peer(11))
    table.add_peer(make_peer(8))

    results = table.get_closest_peers(target_id=10, count=5)
    assert all(p.node_id != 10 for p in results)
    assert [p.node_id for p in results] == [11, 8]