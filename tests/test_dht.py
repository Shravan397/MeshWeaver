"""Unit tests for the Kademlia DHT routing, registry sync, and lookup."""

from __future__ import annotations

import asyncio

import pytest

from meshweaver.network.dht import (
    DEFAULT_K,
    ID_BITS,
    MAX_NODE_ID,
    BucketFullError,
    DuplicatePeerError,
    InvalidNodeIDError,
    KademliaDHT,
    KBucket,
    MalformedPeerError,
    RoutingTable,
    SelfNodeError,
    _PendingRequest,
    node_id_to_int,
    xor_distance,
)
from meshweaver.network.peer_registry import PeerRecord, PeerRegistry, PeerStatus
from meshweaver.network.protocol import (
    Message,
    MessageType,
    ProtocolValidationError,
    create_find_node_message,
    create_nodes_message,
    decode_message,
    encode_message,
)
from meshweaver.network.udp import start_udp_listener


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
    """Converting the same string or integer node ID is deterministic."""
    first = node_id_to_int("node-1234abcd")
    second = node_id_to_int("node-1234abcd")
    assert first == second
    assert 0 <= first <= MAX_NODE_ID
    assert node_id_to_int(42) == 42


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
    assert [p.node_id for p in bucket.get_peers()] == [
        "node-0",
        "node-1",
        "node-2",
    ]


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

    assert [p.node_id for p in bucket.get_peers()] == [
        "node-2",
        "node-3",
        "node-1",
    ]


def test_kbucket_rejects_malformed_peer() -> None:
    """Malformed PeerRecord objects or invalid ports are rejected."""
    bucket = KBucket(k=4)
    with pytest.raises(MalformedPeerError):
        bucket.add("not-a-peer")  # type: ignore[arg-type]

    bad_port_peer = make_peer("node-1", port=70000)
    with pytest.raises(MalformedPeerError):
        bucket.add(bad_port_peer)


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

    p0 = make_peer(1, port=9001)
    p3 = make_peer(8, port=9002)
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


def test_closest_peers_sorted_by_ascending_xor_distance() -> None:
    """26. Lookup returns peers ordered by ascending XOR distance to target."""
    table = RoutingTable(local_node_id=0)
    for pid in (2, 14, 8, 11):
        table.add_peer(make_peer(pid, port=9000 + pid))

    closest = table.get_closest_peers(target_id=10, count=4)
    assert [p.node_id for p in closest] == [11, 8, 14, 2]

    via_find = table.find_closest_nodes(target_id=10, count=4)
    assert [p.node_id for p in via_find] == [11, 8, 14, 2]


def test_closest_peers_respects_count_limit() -> None:
    """27. Lookup returns at most count peers."""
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


def test_kademlia_dht_initialization_and_registry_sync() -> None:
    """32. KademliaDHT initializes with valid ID and syncs active registry peers."""
    registry = PeerRegistry()
    registry.register_peer("peer-1", "127.0.0.1", 9001, status=PeerStatus.ACTIVE)
    registry.register_peer("peer-2", "127.0.0.1", 9002, status=PeerStatus.INACTIVE)

    dht = KademliaDHT(local_node_id="node-local", registry=registry)
    assert dht.local_node_id == "node-local"
    assert dht.routing_table.find_peer("peer-1") is not None
    assert dht.routing_table.find_peer("peer-2") is None


def test_kademlia_dht_handles_full_bucket_without_losing_existing_peers() -> None:
    """33. Full bucket preserves existing peers when a new peer arrives."""
    dht = KademliaDHT(local_node_id=0, k=2)
    assert dht.register_or_update_peer(make_peer(4, port=9004)) is True
    assert dht.register_or_update_peer(make_peer(5, port=9005)) is True
    assert dht.register_or_update_peer(make_peer(6, port=9006)) is False
    assert dht.routing_table.find_peer(4) is not None
    assert dht.routing_table.find_peer(5) is not None
    assert dht.routing_table.find_peer(6) is None


def test_kademlia_dht_remove_inactive_peer() -> None:
    """34. Removing an inactive peer removes it from routing table and registry."""
    registry = PeerRegistry()
    dht = KademliaDHT(local_node_id=0, registry=registry)
    dht.register_or_update_peer(make_peer("peer-x", port=9010))

    assert dht.remove_peer("peer-x", remove_from_registry=True) is True
    assert dht.routing_table.find_peer("peer-x") is None
    assert registry.get_peer("peer-x") is None


def test_distributed_lookup_empty_routing_table() -> None:
    """35. Distributed lookup on an empty routing table returns empty safely."""
    dht = KademliaDHT(local_node_id=0)
    result = asyncio.run(dht.lookup_peers(target_id=42))
    assert result.peers == []
    assert result.network_queried is False


def test_distributed_lookup_discovers_and_stores_closer_peers() -> None:
    """36. Iterative lookup discovers remote peers and orders by distance."""
    registry = PeerRegistry()
    dht = KademliaDHT(local_node_id=0, registry=registry, k=4, alpha=2)
    dht.register_or_update_peer(make_peer(8, port=9008))

    remote_graph: dict[int, list[PeerRecord]] = {
        8: [make_peer(11, port=9011), make_peer(14, port=9014)],
        11: [make_peer(10, port=9010)],
        14: [],
        10: [],
    }

    async def mock_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
        return remote_graph.get(peer.node_id, [])  # type: ignore[arg-type]

    result = asyncio.run(dht.lookup_peers(target_id=10, query_fn=mock_query))

    assert result.network_queried is True
    assert [p.node_id for p in result.peers] == [10, 11, 8, 14]
    assert result.discovered_count == 3
    assert dht.routing_table.find_peer(10) is not None
    assert dht.routing_table.find_peer(11) is not None


def test_distributed_lookup_handles_unavailable_peer_and_continues() -> None:
    """37. Unavailable peer fails gracefully without aborting healthy peers."""
    dht = KademliaDHT(local_node_id=0, k=4, alpha=2)
    dht.register_or_update_peer(make_peer(8, port=9008))
    dht.register_or_update_peer(make_peer(9, port=9009))

    async def mock_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
        if peer.node_id == 8:
            raise ConnectionRefusedError("peer 8 unreachable")
        if peer.node_id == 9:
            return [make_peer(10, port=9010)]
        return []

    result = asyncio.run(dht.lookup_peers(target_id=10, query_fn=mock_query))

    assert 8 in result.failed_peer_ids
    assert [p.node_id for p in result.peers] == [10, 8, 9]


def test_distributed_lookup_handles_timeouts() -> None:
    """38. Connection timeouts on slow peers do not crash lookup."""
    dht = KademliaDHT(local_node_id=0, k=4, alpha=2, lookup_timeout=0.02)
    dht.register_or_update_peer(make_peer(8, port=9008))
    dht.register_or_update_peer(make_peer(9, port=9009))

    async def mock_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
        if peer.node_id == 8:
            await asyncio.sleep(0.2)
            return [make_peer(15, port=9015)]
        return [make_peer(10, port=9010)]

    result = asyncio.run(dht.lookup_peers(target_id=10, query_fn=mock_query))

    assert 8 in result.failed_peer_ids
    assert [p.node_id for p in result.peers] == [10, 8, 9]


def test_distributed_lookup_ignores_malformed_responses() -> None:
    """39. Malformed peer entries or non-iterable payloads are safely ignored."""
    dht = KademliaDHT(local_node_id=0, k=4, alpha=2)
    dht.register_or_update_peer(make_peer(8, port=9008))
    dht.register_or_update_peer(make_peer(9, port=9009))

    async def mock_query(peer: PeerRecord, target_id: object) -> object:
        if peer.node_id == 8:
            return "not-a-valid-peer-list"
        return [
            {"node_id": "", "host": "127.0.0.1", "port": 9099},
            make_peer(10, port=9010),
        ]

    result = asyncio.run(
        dht.lookup_peers(target_id=10, query_fn=mock_query)  # type: ignore[arg-type]
    )

    assert 8 in result.failed_peer_ids
    assert [p.node_id for p in result.peers] == [10, 8, 9]
    assert dht.routing_table.find_peer(10) is not None


def test_distributed_lookup_prevents_duplicate_peer_queries() -> None:
    """40. Each peer is queried at most once even if returned repeatedly."""
    dht = KademliaDHT(local_node_id=0, k=4, alpha=2)
    dht.register_or_update_peer(make_peer(8, port=9008))

    queried_calls: list[object] = []

    async def mock_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
        queried_calls.append(peer.node_id)
        return [make_peer(8, port=9008), make_peer(9, port=9009)]

    result = asyncio.run(dht.lookup_peers(target_id=10, query_fn=mock_query))

    assert queried_calls == [8, 9]
    assert len(result.queried_peer_ids) == 2


def test_distributed_lookup_stops_when_no_closer_peers_found() -> None:
    """41. Lookup queries all closest K candidates before terminating."""
    dht = KademliaDHT(local_node_id=0, k=2, alpha=1)
    dht.register_or_update_peer(make_peer(10, port=9010))
    dht.register_or_update_peer(make_peer(11, port=9011))
    dht.register_or_update_peer(make_peer(15, port=9015))

    queried_calls: list[object] = []

    async def mock_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
        queried_calls.append(peer.node_id)
        return [make_peer(14, port=9014)]

    result = asyncio.run(dht.lookup_peers(target_id=10, count=2, query_fn=mock_query))

    assert queried_calls == [10, 11]
    assert result.iterations == 2
    assert [p.node_id for p in result.peers] == [10, 11]


def test_distributed_lookup_queries_all_k_candidates_with_k4_alpha3() -> None:
    """Lookup with K=4 and alpha=3 queries all 4 closest peers."""
    dht = KademliaDHT(local_node_id=0, k=4, alpha=3)
    for nid in (16, 17, 18, 19, 24):
        dht.register_or_update_peer(make_peer(nid, port=9000 + nid))

    queried_calls: list[object] = []

    async def mock_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
        queried_calls.append(peer.node_id)
        return []

    result = asyncio.run(dht.lookup_peers(target_id=16, count=4, query_fn=mock_query))

    assert queried_calls == [16, 17, 18, 19]
    assert result.iterations == 2
    assert [p.node_id for p in result.peers] == [16, 17, 18, 19]


def test_distributed_lookup_respects_max_iterations_guard() -> None:
    """42. Lookup stops at max_iterations and never loops infinitely."""
    dht = KademliaDHT(local_node_id=0, k=20, alpha=1, max_iterations=3)
    dht.register_or_update_peer(make_peer(100, port=9100))

    counter = 100

    async def mock_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
        nonlocal counter
        counter -= 1
        return [make_peer(counter, port=9000 + counter)]

    result = asyncio.run(dht.lookup_peers(target_id=1, query_fn=mock_query))

    assert result.iterations == 3
    assert len(result.queried_peer_ids) == 3


def test_find_node_message_encode_decode_and_validation() -> None:
    msg = create_find_node_message(
        sender_id="node-alpha",
        target_id="node-target-123",
        request_id="req-001",
    )
    decoded = decode_message(encode_message(msg))
    assert decoded.type == MessageType.FIND_NODE
    assert decoded.sender_id == "node-alpha"
    assert decoded.payload == {
        "target_id": "node-target-123",
        "sender_id": "node-alpha",
        "request_id": "req-001",
    }

    with pytest.raises(ProtocolValidationError):
        Message(
            type=MessageType.FIND_NODE,
            sender_id="node-alpha",
            payload={"target_id": "node-target-123", "sender_id": "node-alpha"},
        )

    with pytest.raises(ProtocolValidationError):
        Message(
            type=MessageType.FIND_NODE,
            sender_id="node-alpha",
            payload={
                "target_id": "   ",
                "sender_id": "node-alpha",
                "request_id": "req-002",
            },
        )


def test_nodes_message_encode_decode_and_validation() -> None:
    msg = create_nodes_message(
        sender_id="node-beta",
        request_id="req-001",
        nodes=[
            {"node_id": "node-gamma", "host": "127.0.0.1", "port": 9003},
            {"node_id": "node-delta", "host": "127.0.0.1", "port": 9004},
        ],
    )
    decoded = decode_message(encode_message(msg))
    assert decoded.type == MessageType.NODES
    assert decoded.payload["request_id"] == "req-001"
    assert len(decoded.payload["nodes"]) == 2

    with pytest.raises(ProtocolValidationError):
        create_nodes_message(
            sender_id="node-beta",
            request_id="req-001",
            nodes=[{"node_id": "node-bad", "host": "127.0.0.1", "port": 70000}],
        )

    with pytest.raises(ProtocolValidationError):
        create_nodes_message(
            sender_id="node-beta",
            request_id="req-001",
            nodes=[{"node_id": "node-bad", "port": 9005}],
        )

    with pytest.raises(ProtocolValidationError):
        create_nodes_message(
            sender_id="node-beta",
            request_id="req-001",
            nodes=["not-a-peer-dict"],  # type: ignore[list-item]
        )


def test_find_node_rejects_mismatched_sender_identity() -> None:
    """Reject a FIND_NODE payload identity that differs from its outer sender."""
    dht = KademliaDHT(local_node_id="node-local")

    message = Message(
        type=MessageType.FIND_NODE,
        sender_id="node-outer",
        payload={
            "target_id": "node-target",
            "sender_id": "node-payload",
            "request_id": "req-mismatch",
        },
    )

    with pytest.raises(
        ProtocolValidationError,
        match="does not match",
    ):
        dht.handle_find_node(
            message,
            ("127.0.0.1", 9001),
        )


def test_nodes_response_rejects_unexpected_peer_and_endpoint() -> None:
    """Reject NODES responses from an unexpected peer or UDP endpoint."""

    async def scenario() -> None:
        dht = KademliaDHT(local_node_id="node-local")
        loop = asyncio.get_running_loop()
        future: asyncio.Future[list[dict]] = loop.create_future()

        request_id = "req-auth-check"

        dht._pending_requests[request_id] = _PendingRequest(
            future=future,
            expected_peer_id="node-expected",
            expected_endpoints=frozenset(
                {
                    ("127.0.0.1", 9001),
                }
            ),
        )

        wrong_peer = create_nodes_message(
            sender_id="node-impostor",
            request_id=request_id,
            nodes=[],
        )

        assert (
            dht.handle_nodes_response(
                wrong_peer,
                ("127.0.0.1", 9001),
            )
            is False
        )
        assert not future.done()
        assert dht.routing_table.find_peer("node-impostor") is None

        wrong_endpoint = create_nodes_message(
            sender_id="node-expected",
            request_id=request_id,
            nodes=[],
        )

        assert (
            dht.handle_nodes_response(
                wrong_endpoint,
                ("127.0.0.1", 9002),
            )
            is False
        )
        assert not future.done()

        assert (
            dht.handle_nodes_response(
                wrong_endpoint,
                None,
            )
            is False
        )
        assert not future.done()

        assert (
            dht.handle_nodes_response(
                wrong_endpoint,
                ("127.0.0.1", 9001),
            )
            is True
        )

        assert future.done()
        assert await future == []

        dht._pending_requests.pop(request_id, None)

    asyncio.run(scenario())


async def _spawn_dht_node(
    node_id: str,
    lookup_timeout: float = 0.25,
) -> tuple[KademliaDHT, asyncio.DatagramTransport, int]:
    dht = KademliaDHT(local_node_id=node_id, lookup_timeout=lookup_timeout)
    transport, _ = await start_udp_listener(
        host="127.0.0.1",
        port=0,
        decoder=decode_message,
        message_handler=lambda msg, addr, tr: dht.handle_message(msg, addr, tr),
    )
    dht.attach_transport(transport)
    port = transport.get_extra_info("sockname")[1]
    return dht, transport, port


def test_udp_two_node_and_multihop_peer_lookup() -> None:
    async def scenario() -> None:
        dht_a, tr_a, _ = await _spawn_dht_node("node-a")
        dht_b, tr_b, port_b = await _spawn_dht_node("node-b")
        dht_c, tr_c, port_c = await _spawn_dht_node("node-c")
        dht_d, tr_d, port_d = await _spawn_dht_node("node-d")

        try:
            dht_a.register_or_update_peer(
                PeerRecord(node_id="node-b", host="127.0.0.1", port=port_b)
            )
            dht_b.register_or_update_peer(
                PeerRecord(node_id="node-c", host="127.0.0.1", port=port_c)
            )
            dht_c.register_or_update_peer(
                PeerRecord(node_id="node-d", host="127.0.0.1", port=port_d)
            )

            result = await dht_a.lookup_peers(target_id="node-d")

            assert result.network_queried is True
            assert result.failed_peer_ids == []
            found_ids = [p.node_id for p in result.peers]
            assert found_ids == sorted(
                found_ids,
                key=lambda nid: xor_distance("node-d", nid),
            )
            assert "node-b" in found_ids
            assert "node-c" in found_ids
            assert "node-d" in found_ids
            assert result.discovered_count >= 2

            assert dht_a.routing_table.find_peer("node-d") is not None
            reg_d = dht_a.registry.get_peer("node-d")
            assert reg_d is not None
            assert reg_d.port == port_d
        finally:
            for tr in (tr_a, tr_b, tr_c, tr_d):
                tr.close()

    asyncio.run(scenario())


def test_udp_lookup_handles_timeout_and_continues_with_healthy_peers() -> None:
    async def scenario() -> None:
        dht_a, tr_a, _ = await _spawn_dht_node("node-a", lookup_timeout=0.08)
        dht_b, tr_b, port_b = await _spawn_dht_node("node-b", lookup_timeout=0.08)
        dht_c, tr_c, port_c = await _spawn_dht_node("node-c", lookup_timeout=0.08)

        dead_tr, _ = await start_udp_listener(host="127.0.0.1", port=0)
        dead_port = dead_tr.get_extra_info("sockname")[1]
        dead_tr.close()

        try:
            dht_a.register_or_update_peer(
                PeerRecord(node_id="node-dead", host="127.0.0.1", port=dead_port)
            )
            dht_a.register_or_update_peer(
                PeerRecord(node_id="node-b", host="127.0.0.1", port=port_b)
            )
            dht_b.register_or_update_peer(
                PeerRecord(node_id="node-c", host="127.0.0.1", port=port_c)
            )
            dht_b.register_or_update_peer(
                PeerRecord(node_id="node-ghost", host="127.0.0.1", port=59999)
            )

            result = await dht_a.lookup_peers(target_id="node-c")

            assert result.network_queried is True
            assert "node-dead" in result.failed_peer_ids
            assert "node-ghost" in result.failed_peer_ids
            assert any(p.node_id == "node-c" for p in result.peers)

            ghost_record = dht_a.registry.get_peer("node-ghost")
            assert ghost_record is not None
            assert ghost_record.status == PeerStatus.INACTIVE
        finally:
            for tr in (tr_a, tr_b, tr_c):
                tr.close()

    asyncio.run(scenario())


def test_udp_lookup_deduplicates_and_respects_max_iterations() -> None:
    async def scenario() -> None:
        dht_a, tr_a, _ = await _spawn_dht_node("node-a", lookup_timeout=0.15)
        dht_b, tr_b, port_b = await _spawn_dht_node("node-b", lookup_timeout=0.15)
        dht_c, tr_c, port_c = await _spawn_dht_node("node-c", lookup_timeout=0.15)

        try:
            dht_a.register_or_update_peer(
                PeerRecord(node_id="node-b", host="127.0.0.1", port=port_b)
            )
            dht_b.register_or_update_peer(
                PeerRecord(node_id="node-c", host="127.0.0.1", port=port_c)
            )

            bounded = await dht_a.lookup_peers(
                target_id="node-c",
                max_iterations=1,
            )
            assert bounded.iterations == 1
            assert bounded.queried_peer_ids == ["node-b"]
            assert dht_a.routing_table.peer_count() == 2

            converged = await dht_a.lookup_peers(target_id="node-c")
            assert converged.network_queried is True
            assert dht_a.routing_table.peer_count() == 2
        finally:
            for tr in (tr_a, tr_b, tr_c):
                tr.close()

    asyncio.run(scenario())


def test_sync_from_registry_prunes_inactive_and_removed_peers() -> None:
    """Inactive or removed registry peers are pruned from routing table and NODES."""
    registry = PeerRegistry()
    registry.register_peer("peer-active", "127.0.0.1", 9001, status=PeerStatus.ACTIVE)
    registry.register_peer("peer-stale", "127.0.0.1", 9002, status=PeerStatus.ACTIVE)
    registry.register_peer("peer-deleted", "127.0.0.1", 9003, status=PeerStatus.ACTIVE)

    dht = KademliaDHT(local_node_id="node-local", registry=registry)
    assert dht.routing_table.peer_count() == 3

    registry.update_peer("peer-stale", status=PeerStatus.INACTIVE)
    registry.remove_peer("peer-deleted")

    synced = dht.sync_from_registry()
    assert synced == 1
    assert dht.routing_table.find_peer("peer-active") is not None
    assert dht.routing_table.find_peer("peer-stale") is None
    assert dht.routing_table.find_peer("peer-deleted") is None

    req = create_find_node_message(
        sender_id="node-requester",
        target_id="peer-stale",
        request_id="req-prune-check",
    )
    resp = dht.handle_find_node(req, ("127.0.0.1", 9010))
    returned_ids = [node["node_id"] for node in resp.payload["nodes"]]
    assert returned_ids == ["peer-active"]


def test_discovery_and_dht_endpoint_deduplication_on_peer_restart() -> None:
    """Restarting a peer on the same endpoint with a new ID evicts the old ID."""
    from meshweaver.network.discovery import PeerDiscovery

    registry = PeerRegistry()
    dht = KademliaDHT(local_node_id="node-local", registry=registry)
    discovery = PeerDiscovery(registry, dht=dht)

    pong_old = Message(
        type=MessageType.PONG,
        sender_id="node-worker-old",
        timestamp=1000.0,
    )
    discovery.handle_discovery_message(pong_old, ("127.0.0.1", 9200))
    assert dht.routing_table.find_peer("node-worker-old") is not None

    pong_new = Message(
        type=MessageType.PONG,
        sender_id="node-worker-new",
        timestamp=1010.0,
    )
    discovery.handle_discovery_message(pong_new, ("127.0.0.1", 9200))

    assert registry.get_peer("node-worker-old") is None
    assert dht.routing_table.find_peer("node-worker-old") is None
    assert registry.get_peer("node-worker-new") is not None
    assert dht.routing_table.find_peer("node-worker-new") is not None
    assert dht.routing_table.peer_count() == 1


def test_unverified_dht_gossip_does_not_overwrite_active_peer_endpoint() -> None:
    """Indirect NODES gossip cannot clobber a verified ACTIVE peer's endpoint."""
    registry = PeerRegistry()
    registry.register_peer(
        "peer-verified",
        "127.0.0.1",
        9301,
        status=PeerStatus.ACTIVE,
        cpu_percent=42.0,
        last_seen=2000.0,
    )
    dht = KademliaDHT(local_node_id="node-local", registry=registry)

    accepted = dht.register_or_update_peer(
        {"node_id": "peer-verified", "host": "10.99.99.99", "port": 9999},
        sync_registry=True,
        allow_unverified=True,
    )
    assert accepted is True

    reg_peer = registry.get_peer("peer-verified")
    rt_peer = dht.routing_table.find_peer("peer-verified")
    assert reg_peer is not None
    assert rt_peer is not None
    assert (reg_peer.host, reg_peer.port) == ("127.0.0.1", 9301)
    assert (rt_peer.host, rt_peer.port) == ("127.0.0.1", 9301)
    assert reg_peer.cpu_percent == 42.0
    assert rt_peer.cpu_percent == 42.0


def test_network_failure_and_unsolicited_nodes_edge_cases() -> None:
    """Lookup isolates closed transports, bad hosts, and unsolicited NODES."""

    async def scenario() -> None:
        dht = KademliaDHT(local_node_id="node-local", lookup_timeout=0.05)

        unsolicited = create_nodes_message(
            sender_id="node-random",
            request_id="unknown-req-id",
            nodes=[{"node_id": "node-x", "host": "127.0.0.1", "port": 9401}],
        )
        assert dht.handle_nodes_response(unsolicited, ("127.0.0.1", 9400)) is False

        dht.register_or_update_peer(
            PeerRecord(node_id="node-no-transport", host="127.0.0.1", port=9402)
        )
        with pytest.raises(ConnectionError):
            await dht.query_peer_over_network(
                PeerRecord(node_id="node-no-transport", host="127.0.0.1", port=9402),
                target_id="node-target",
            )

        tr, _ = await start_udp_listener(host="127.0.0.1", port=0)
        try:
            dht.attach_transport(tr)
            dht.register_or_update_peer(
                PeerRecord(
                    node_id="node-bad-host",
                    host="nonexistent.invalid.meshweaver.local",
                    port=9403,
                )
            )
            result = await dht.lookup_peers(target_id="node-target")
            assert result.network_queried is True
            assert "node-bad-host" in result.failed_peer_ids
        finally:
            dht.attach_transport(None)
            tr.close()

    asyncio.run(scenario())

def test_sync_from_registry_deduplicates_active_endpoint_records() -> None:
    """Keep the newest ACTIVE peer when multiple IDs share one endpoint."""
    registry = PeerRegistry()
    registry.register_peer(
        "peer-older",
        "127.0.0.1",
        9500,
        status=PeerStatus.ACTIVE,
        last_seen=1000.0,
    )
    registry.register_peer(
        "peer-newer",
        "127.0.0.1",
        9500,
        status=PeerStatus.ACTIVE,
        last_seen=2000.0,
    )

    dht = KademliaDHT(local_node_id="node-local", registry=registry)

    # Run explicitly as well as through initialization to check repeatability.
    dht.sync_from_registry()

    active_registry_peers = [
        peer
        for peer in registry.get_all_peers()
        if peer.status == PeerStatus.ACTIVE
    ]
    routing_peers = dht.routing_table.get_all_peers()

    assert [peer.node_id for peer in active_registry_peers] == ["peer-newer"]
    assert [peer.node_id for peer in routing_peers] == ["peer-newer"]

    # A second synchronization must not reintroduce the duplicate.
    dht.sync_from_registry()

    active_registry_peers = [
        peer
        for peer in registry.get_all_peers()
        if peer.status == PeerStatus.ACTIVE
    ]
    routing_peers = dht.routing_table.get_all_peers()

    assert [peer.node_id for peer in active_registry_peers] == ["peer-newer"]
    assert [peer.node_id for peer in routing_peers] == ["peer-newer"]



def test_register_or_update_peer_preserves_tcp_port_in_registry() -> None:
    """DHT registration must retain the peer TCP endpoint for task dispatch."""
    registry = PeerRegistry()
    dht = KademliaDHT(local_node_id="node-local", registry=registry)

    peer = PeerRecord(
        node_id="peer-tcp",
        host="127.0.0.1",
        port=9600,
        status=PeerStatus.ACTIVE,
        tcp_port=19600,
    )
    assert dht.register_or_update_peer(peer) is True

    registered = registry.get_peer("peer-tcp")
    assert registered is not None
    assert registered.tcp_port == 19600

    updated_peer = PeerRecord(
        node_id="peer-tcp",
        host="127.0.0.1",
        port=9600,
        status=PeerStatus.ACTIVE,
        last_seen=peer.last_seen + 1,
        tcp_port=19601,
    )
    assert dht.register_or_update_peer(updated_peer) is True

    updated = registry.get_peer("peer-tcp")
    assert updated is not None
    assert updated.tcp_port == 19601


def test_hash_node_id_and_calculate_distance_aliases() -> None:
    """hash_node_id and calculate_distance match deterministic XOR semantics."""
    from meshweaver.network.dht import calculate_distance, hash_node_id

    assert hash_node_id("node-alpha") == node_id_to_int("node-alpha")
    assert calculate_distance("node-alpha", "node-alpha") == 0
    assert calculate_distance("node-alpha", "node-beta") == calculate_distance(
        "node-beta", "node-alpha"
    )


def test_nodes_response_deduplicates_and_filters_self_and_malformed() -> None:
    """NODES response validation drops local node, duplicates, and bad entries."""

    async def scenario() -> None:
        dht = KademliaDHT(local_node_id="node-local")
        loop = asyncio.get_running_loop()
        future: asyncio.Future[list[dict]] = loop.create_future()
        request_id = "req-dedup-filter"

        dht._pending_requests[request_id] = _PendingRequest(
            future=future,
            expected_peer_id="node-peer-1",
            expected_endpoints=frozenset({("127.0.0.1", 9501)}),
        )

        msg = Message(
            type=MessageType.NODES,
            sender_id="node-peer-1",
            payload={
                "request_id": request_id,
                "nodes": [
                    {"node_id": "node-cand-1", "host": "127.0.0.1", "port": 9502},
                ],
            },
        )
        msg.payload["nodes"] = [
            {"node_id": "node-local", "host": "127.0.0.1", "port": 9500},
            {"node_id": "node-cand-1", "host": "127.0.0.1", "port": 9502},
            {"node_id": "node-cand-1", "host": "127.0.0.1", "port": 9502},
        ]

        assert dht.handle_nodes_response(msg, ("127.0.0.1", 9501)) is True
        resolved = await future
        assert resolved == [
            {"node_id": "node-cand-1", "host": "127.0.0.1", "port": 9502}
        ]

        bad_msg = Message(
            type=MessageType.NODES,
            sender_id="node-peer-1",
            payload={
                "request_id": "req-bad-entry",
                "nodes": [
                    {"node_id": "node-cand-1", "host": "127.0.0.1", "port": 9502},
                ],
            },
        )
        bad_msg.payload["nodes"] = [
            {"node_id": "", "host": "127.0.0.1", "port": 9503},
        ]
        with pytest.raises(ProtocolValidationError):
            dht.handle_message(bad_msg, ("127.0.0.1", 9501))

    asyncio.run(scenario())


def test_five_independent_dht_nodes_iterative_convergence() -> None:
    """Five independent UDP DHT nodes converge without preloaded full topology."""

    async def scenario() -> None:
        nodes = []
        for idx in range(5):
            dht, tr, port = await _spawn_dht_node(f"node-{idx}", lookup_timeout=0.35)
            nodes.append((dht, tr, port))

        try:
            # Chain topology: 0 -> 1 -> 2 -> 3 -> 4 (no node knows all peers)
            for idx in range(4):
                dht_curr, _, _ = nodes[idx]
                _, _, next_port = nodes[idx + 1]
                dht_curr.register_or_update_peer(
                    PeerRecord(
                        node_id=f"node-{idx + 1}",
                        host="127.0.0.1",
                        port=next_port,
                        status=PeerStatus.ACTIVE,
                    )
                )

            dht_0 = nodes[0][0]
            result = await dht_0.lookup_peers(target_id="node-4")

            assert result.network_queried is True
            assert result.failed_peer_ids == []
            discovered_ids = [p.node_id for p in result.peers]
            assert len(discovered_ids) == len(set(discovered_ids))
            assert {"node-1", "node-2", "node-3", "node-4"}.issubset(
                set(discovered_ids)
            )
            assert discovered_ids == sorted(
                discovered_ids,
                key=lambda nid: xor_distance("node-4", nid),
            )
            assert dht_0._pending_requests == {}

            # Indirectly discovered candidate on node-4 remains INACTIVE until verified
            nodes[4][0].register_or_update_peer(
                PeerRecord(
                    node_id="node-5-unverified",
                    host="127.0.0.1",
                    port=9999,
                    status=PeerStatus.ACTIVE,
                )
            )
            await dht_0.lookup_peers(target_id="node-5-unverified", max_iterations=1)
            rt_cand = dht_0.routing_table.find_peer("node-5-unverified")
            assert rt_cand is not None
            assert rt_cand.status == PeerStatus.INACTIVE
        finally:
            for _, tr, _ in nodes:
                tr.close()

    asyncio.run(scenario())


def test_peer_recovery_and_concurrent_or_cancelled_lookups() -> None:
    """Verify peer recovery after inactive state, cancellation, and concurrency."""

    async def scenario() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "peer-flaky", "127.0.0.1", 9601, status=PeerStatus.ACTIVE
        )
        dht = KademliaDHT(local_node_id="node-local", registry=registry)
        assert dht.routing_table.find_peer("peer-flaky") is not None

        # Mark inactive -> pruned from routing table
        registry.update_peer("peer-flaky", status=PeerStatus.INACTIVE)
        dht.sync_from_registry()
        assert dht.routing_table.find_peer("peer-flaky") is None

        # Recover back to active -> restored into routing table
        registry.update_peer("peer-flaky", status=PeerStatus.ACTIVE)
        dht.sync_from_registry()
        assert dht.routing_table.find_peer("peer-flaky") is not None

        # Cancelled lookup cleans up cleanly
        started = asyncio.Event()

        async def slow_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
            started.set()
            await asyncio.sleep(5.0)
            return []

        task = asyncio.create_task(
            dht.lookup_peers(target_id="target-cancel", query_fn=slow_query)
        )
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert dht._pending_requests == {}

        # Simultaneous lookups complete independently without interference
        async def fast_query(peer: PeerRecord, target_id: object) -> list[PeerRecord]:
            await asyncio.sleep(0.01)
            return [make_peer(f"disc-for-{target_id}", port=9699)]

        res_a, res_b = await asyncio.gather(
            dht.lookup_peers(target_id="alpha", query_fn=fast_query),
            dht.lookup_peers(target_id="beta", query_fn=fast_query),
        )
        assert any(p.node_id == "disc-for-alpha" for p in res_a.peers)
        assert any(p.node_id == "disc-for-beta" for p in res_b.peers)
        assert dht._pending_requests == {}

    asyncio.run(scenario())
