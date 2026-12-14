"""Unit tests for HeartbeatManager using PeerRegistry and protocol messages."""

from __future__ import annotations

import threading
import time

import pytest

from meshweaver.network.heartbeat import HeartbeatManager
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType, decode_message


class FakeTransport:
    """In-memory UDP transport stand-in that records sent packets."""

    def __init__(self) -> None:
        self.sent_packets: list[tuple[bytes, tuple[str, int]]] = []

    def send(self, message: bytes, address: tuple[str, int]) -> int:
        self.sent_packets.append((message, address))
        return len(message)


class FakeClock:
    """Deterministic clock for testing timestamps and timeouts."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_send_heartbeat_records_pending_and_encodes_protocol_ping() -> None:
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(1000.0)

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
        last_seen=1000.0,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        timeout=5.0,
        clock=clock,
    )

    msg_id = manager.send_heartbeat("node-b")

    assert msg_id in manager.pending_requests
    assert manager.pending_requests[msg_id].peer_id == "node-b"
    assert manager.pending_requests[msg_id].sent_at == 1000.0
    assert len(transport.sent_packets) == 1

    raw_bytes, target_addr = transport.sent_packets[0]
    decoded = decode_message(raw_bytes)

    assert decoded.type == MessageType.PING
    assert decoded.sender_id == "node-a"
    assert decoded.message_id == msg_id
    assert target_addr == ("127.0.0.1", 5001)


def test_receive_pong_updates_last_seen_and_clears_pending() -> None:
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(1000.0)

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
        status=PeerStatus.INACTIVE,
        last_seen=990.0,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        timeout=5.0,
        clock=clock,
    )

    msg_id = manager.send_heartbeat("node-b")
    clock.advance(0.4)

    pong = Message(
        type=MessageType.PONG,
        sender_id="node-b",
        message_id=msg_id,
        timestamp=clock(),
        payload={"active_tasks": 2},
    )

    rtt = manager.handle_message(pong)

    assert rtt == pytest.approx(0.4)
    assert msg_id not in manager.pending_requests
    assert manager.response_times["node-b"] == pytest.approx(0.4)

    peer = registry.get_peer("node-b")

    assert peer is not None
    assert peer.status == PeerStatus.ACTIVE
    assert peer.last_seen == 1000.4
    assert peer.active_tasks == 2


def test_build_pong_advertises_actual_worker_load_and_tcp_endpoint() -> None:
    manager = HeartbeatManager(
        node_id="node-b",
        transport=FakeTransport(),
        peer_registry=PeerRegistry(),
        tcp_port=9100,
        active_tasks_provider=lambda: 3,
    )
    ping = Message(type=MessageType.PING, sender_id="node-a")

    pong = manager.build_pong(ping)

    assert pong.payload["tcp_port"] == 9100
    assert pong.payload["active_tasks"] == 3


def test_unmatched_and_duplicate_pong_ignored() -> None:
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(1000.0)

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
        last_seen=1000.0,
    )

    registry.register_peer(
        "node-c",
        "127.0.0.1",
        5002,
        last_seen=1000.0,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        timeout=5.0,
        clock=clock,
    )

    msg_id = manager.send_heartbeat("node-b")

    assert (
        manager.receive_pong(
            "node-b",
            "unknown-message-id",
        )
        is None
    )

    assert manager.receive_pong("node-c", msg_id) is None
    assert msg_id in manager.pending_requests

    assert manager.receive_pong("node-b", msg_id) is not None
    assert manager.receive_pong("node-b", msg_id) is None


def test_check_timeouts_marks_peer_inactive_and_cleans_up() -> None:
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(1000.0)

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
        last_seen=1000.0,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        timeout=5.0,
        clock=clock,
    )

    msg_id = manager.send_heartbeat("node-b")

    clock.advance(4.0)

    assert manager.check_timeouts() == []
    assert msg_id in manager.pending_requests

    clock.advance(2.0)

    expired_peers = manager.check_timeouts()

    assert expired_peers == ["node-b"]
    assert msg_id not in manager.pending_requests

    peer = registry.get_peer("node-b")

    assert peer is not None
    assert peer.status == PeerStatus.INACTIVE


def test_newer_successful_pong_prevents_older_timeout() -> None:
    """An old expired PING must not override a newer successful PONG."""
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(1000.0)

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
        last_seen=1000.0,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        timeout=5.0,
        clock=clock,
    )

    old_ping = manager.send_heartbeat("node-b")

    clock.advance(4.0)

    new_ping = manager.send_heartbeat("node-b")

    clock.advance(0.1)

    pong = Message(
        type=MessageType.PONG,
        sender_id="node-b",
        message_id=new_ping,
        timestamp=clock(),
    )

    assert manager.handle_message(pong) == pytest.approx(0.1)

    clock.advance(2.0)

    expired = manager.check_timeouts()

    assert "node-b" not in expired
    assert old_ping not in manager.pending_requests
    assert new_ping not in manager.pending_requests

    peer = registry.get_peer("node-b")

    assert peer is not None
    assert peer.status == PeerStatus.ACTIVE
    assert peer.last_seen == pytest.approx(1004.1)


def test_older_timeout_does_not_override_newer_pending_heartbeat() -> None:
    """An old timeout must wait for a newer outstanding heartbeat."""
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(1000.0)

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
        last_seen=1000.0,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        timeout=5.0,
        clock=clock,
    )

    old_ping = manager.send_heartbeat("node-b")

    clock.advance(4.0)

    new_ping = manager.send_heartbeat("node-b")

    clock.advance(2.0)

    # The older PING has expired, but the newer PING is still pending.
    assert manager.check_timeouts() == []

    peer = registry.get_peer("node-b")

    assert peer is not None
    assert peer.status == PeerStatus.ACTIVE
    assert old_ping not in manager.pending_requests
    assert new_ping in manager.pending_requests

    # The newer PING now expires as well.
    clock.advance(4.0)

    expired = manager.check_timeouts()

    assert expired == ["node-b"]

    peer = registry.get_peer("node-b")

    assert peer is not None
    assert peer.status == PeerStatus.INACTIVE
    assert new_ping not in manager.pending_requests


def test_run_cycle_does_not_duplicate_pending_heartbeat() -> None:
    """Repeated heartbeat cycles must not create duplicate pending PINGs."""
    transport = FakeTransport()
    registry = PeerRegistry()

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        interval=1.0,
        timeout=5.0,
    )

    manager.run_cycle()

    assert len(transport.sent_packets) == 1
    assert len(manager.pending_requests) == 1

    manager.run_cycle()

    assert len(transport.sent_packets) == 1
    assert len(manager.pending_requests) == 1


def test_run_cycle_reprobes_inactive_peer() -> None:
    """Inactive peers remain eligible for recovery probes."""
    transport = FakeTransport()
    registry = PeerRegistry()

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
        status=PeerStatus.INACTIVE,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        probe_inactive=True,
    )

    manager.run_cycle()

    assert len(transport.sent_packets) == 1
    assert len(manager.pending_requests) == 1


def test_background_loop_survives_unexpected_cycle_exception() -> None:
    """One failed heartbeat cycle must not terminate the background thread."""
    transport = FakeTransport()
    registry = PeerRegistry()

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        interval=0.02,
        timeout=1.0,
    )

    successful_cycle = threading.Event()
    attempts = 0

    def unreliable_cycle() -> None:
        nonlocal attempts

        attempts += 1

        if attempts == 1:
            raise RuntimeError("Simulated transient heartbeat failure")

        successful_cycle.set()

    manager.run_cycle = unreliable_cycle  # type: ignore[method-assign]

    manager.start()

    try:
        assert successful_cycle.wait(timeout=1.0)
        assert manager.is_running

    finally:
        manager.stop()

    assert attempts >= 2
    assert manager.is_running is False


def test_start_and_stop_background_loop() -> None:
    transport = FakeTransport()
    registry = PeerRegistry()

    registry.register_peer(
        "node-b",
        "127.0.0.1",
        5001,
    )

    manager = HeartbeatManager(
        node_id="node-a",
        transport=transport,
        peer_registry=registry,
        interval=0.05,
        timeout=1.0,
    )

    manager.start()

    assert manager.is_running is True

    deadline = time.time() + 1.0

    while len(transport.sent_packets) == 0 and time.time() < deadline:
        time.sleep(0.01)

    manager.stop()

    assert manager.is_running is False
    assert len(transport.sent_packets) >= 1
