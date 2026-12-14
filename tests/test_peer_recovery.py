"""Tests for peer recovery, endpoint deduplication, heartbeat, and UDP errors."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from meshweaver.__main__ import (
    dht_lookup_loop,
    dispatch_tasks_loop,
    handle_message,
    monitor_resource_usage,
    probe_bootstrap_peers_loop,
)
from meshweaver.monitoring import ResourceSnapshot
from meshweaver.network.discovery import PeerDiscovery
from meshweaver.network.heartbeat import HeartbeatManager
from meshweaver.network.peer_registry import PeerRecord, PeerRegistry, PeerStatus
from meshweaver.network.protocol import (
    Message,
    MessageType,
    decode_message,
    encode_message,
)
from meshweaver.network.udp import MeshWeaverUDPProtocol, start_udp_listener
from meshweaver.node import Node
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.task import TaskStatus


class FakeTransport:
    """In-memory UDP transport stand-in."""

    def __init__(self, fail_with: OSError | None = None) -> None:
        self.sent_packets: list[tuple[bytes, tuple[str, int]]] = []
        self.fail_with = fail_with

    def send(self, data: bytes, address: tuple[str, int]) -> int:
        if self.fail_with is not None:
            raise self.fail_with
        self.sent_packets.append((data, address))
        return len(data)


class CaptureDatagramTransport:
    """Capture resource datagrams sent by the gossip loop."""

    def __init__(self) -> None:
        self.sent_packets: list[tuple[bytes, tuple[str, int]]] = []
        self.sent_event = asyncio.Event()

    def sendto(self, data: bytes, address: tuple[str, int]) -> None:
        self.sent_packets.append((data, address))
        self.sent_event.set()


class FakeClock:
    """Deterministic clock for testing heartbeat timing."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeLookupDHT:
    def __init__(self, peer: PeerRecord) -> None:
        self.peer = peer
        self.lookup_started = asyncio.Event()
        self.routing_table = SimpleNamespace(peer_count=lambda: 1)

    def sync_from_registry(self) -> None:
        pass

    async def lookup_peers(self, target_id: str) -> SimpleNamespace:
        self.lookup_started.set()
        return SimpleNamespace(
            peers=[self.peer],
            queried_peer_ids=[self.peer.node_id],
            failed_peer_ids=[],
            discovered_count=0,
            iterations=1,
        )


def test_heartbeat_send_failure_cleans_up_pending_requests() -> None:
    """Verify failed heartbeat sends do not leave dangling pending requests."""
    win_err = OSError("An existing connection was forcibly closed by the remote host")
    win_err.winerror = 10054  # type: ignore[attr-defined]
    transport = FakeTransport(fail_with=win_err)
    registry = PeerRegistry()
    clock = FakeClock(1500.0)

    registry.register_peer("node-worker", "127.0.0.1", 9000, last_seen=1500.0)
    hb = HeartbeatManager(
        node_id="node-submitter",
        transport=transport,
        peer_registry=registry,
        clock=clock,
    )

    msg_id = hb.send_heartbeat("node-worker")
    assert msg_id not in hb.pending_requests
    assert len(hb.pending_requests) == 0


def test_ping_pong_round_trip_communication() -> None:
    """Verify PING generation, PONG reply construction, and RTT matching."""
    transport_a = FakeTransport()
    transport_b = FakeTransport()
    registry_a = PeerRegistry()
    registry_b = PeerRegistry()
    clock = FakeClock(2000.0)

    registry_a.register_peer("node-b", "127.0.0.1", 9001, last_seen=2000.0)

    hb_a = HeartbeatManager(
        node_id="node-a",
        transport=transport_a,
        peer_registry=registry_a,
        clock=clock,
    )
    hb_b = HeartbeatManager(
        node_id="node-b",
        transport=transport_b,
        peer_registry=registry_b,
        clock=clock,
        cpu_provider=lambda: 12.5,
    )

    ping_id = hb_a.send_heartbeat("node-b")
    raw_ping, addr = transport_a.sent_packets[0]
    assert addr == ("127.0.0.1", 9001)

    ping_msg = decode_message(raw_ping)
    assert ping_msg.type == MessageType.PING
    assert ping_msg.message_id == ping_id

    clock.advance(0.05)
    pong_msg = hb_b.build_pong(ping_msg)
    assert pong_msg.type == MessageType.PONG
    assert pong_msg.payload["ref_id"] == ping_id
    assert pong_msg.payload["cpu_percent"] == 12.5

    rtt = hb_a.handle_message(pong_msg)
    assert rtt == pytest.approx(0.05)
    updated_b = registry_a.get_peer("node-b")
    assert updated_b is not None
    assert updated_b.status == PeerStatus.ACTIVE
    assert updated_b.cpu_percent == 12.5


def test_peer_recovery_with_same_and_different_node_id_after_restart() -> None:
    """Verify recovery works when a restarted node keeps or changes its node_id."""
    transport = FakeTransport()
    registry = PeerRegistry()
    discovery = PeerDiscovery(registry)
    clock = FakeClock(3000.0)

    # Case A: Peer stops, times out, and restarts with the SAME node_id.
    registry.register_peer("node-worker-1", "127.0.0.1", 9000, last_seen=3000.0)
    hb = HeartbeatManager(
        node_id="node-submitter",
        transport=transport,
        peer_registry=registry,
        interval=2.0,
        timeout=5.0,
        clock=clock,
    )

    hb.run_cycle()
    clock.advance(6.0)
    assert hb.check_timeouts() == ["node-worker-1"]
    assert registry.get_peer("node-worker-1").status == PeerStatus.INACTIVE  # type: ignore[union-attr]

    hb.run_cycle()
    probe_same = decode_message(transport.sent_packets[-1][0])
    clock.advance(0.05)
    pong_same = Message(
        type=MessageType.PONG,
        sender_id="node-worker-1",
        message_id=probe_same.message_id,
        timestamp=clock(),
        payload={"ref_id": probe_same.message_id},
    )
    discovery.handle_discovery_message(pong_same, ("127.0.0.1", 9000))
    assert hb.handle_message(pong_same) == pytest.approx(0.05)
    assert registry.get_peer("node-worker-1").status == PeerStatus.ACTIVE  # type: ignore[union-attr]

    # Case B: Peer stops again, times out, and restarts with a NEW node_id.
    hb.run_cycle()
    clock.advance(6.0)
    assert hb.check_timeouts() == ["node-worker-1"]
    assert registry.get_peer("node-worker-1").status == PeerStatus.INACTIVE  # type: ignore[union-attr]

    hb.run_cycle()
    probe_diff = decode_message(transport.sent_packets[-1][0])
    clock.advance(0.03)
    pong_diff = Message(
        type=MessageType.PONG,
        sender_id="node-worker-2",
        message_id=probe_diff.message_id,
        timestamp=clock(),
        payload={"ref_id": probe_diff.message_id},
    )
    discovery.handle_discovery_message(pong_diff, ("127.0.0.1", 9000))
    assert hb.handle_message(pong_diff) == pytest.approx(0.03)
    assert registry.get_peer("node-worker-1") is None
    recovered_new = registry.get_peer("node-worker-2")
    assert recovered_new is not None
    assert recovered_new.status == PeerStatus.ACTIVE
    assert len(registry) == 1


def test_endpoint_deduplication_preserves_unrelated_peers() -> None:
    """Verify deduplicating one endpoint does not remove peers at other endpoints."""
    registry = PeerRegistry()
    discovery = PeerDiscovery(registry)

    registry.register_peer(
        "peer-target-old", "127.0.0.1", 9000, status=PeerStatus.INACTIVE
    )
    registry.register_peer(
        "peer-other-port", "127.0.0.1", 9001, status=PeerStatus.ACTIVE
    )
    registry.register_peer(
        "peer-other-host", "10.0.0.5", 9000, status=PeerStatus.ACTIVE
    )

    msg = Message(
        type=MessageType.PONG,
        sender_id="peer-target-new",
        timestamp=4000.0,
    )
    discovery.handle_discovery_message(msg, ("127.0.0.1", 9000))

    assert registry.get_peer("peer-target-old") is None
    assert registry.get_peer("peer-target-new") is not None
    assert registry.get_peer("peer-other-port") is not None
    assert registry.get_peer("peer-other-host") is not None
    assert len(registry) == 3


def test_bootstrap_peer_recovery_when_unavailable_at_startup() -> None:
    """Verify bootstrap probe discovers a peer that starts after the local node."""

    async def run_test() -> None:
        sub_node = Node(node_id="node-submitter")
        sub_reg = PeerRegistry()
        sub_disc = PeerDiscovery(sub_reg)
        sub_hb: HeartbeatManager | None = None

        worker_node = Node(node_id="node-worker-late")
        worker_reg = PeerRegistry()
        worker_disc = PeerDiscovery(worker_reg)
        worker_hb: HeartbeatManager | None = None

        sub_transport, _ = await start_udp_listener(
            "127.0.0.1",
            0,
            decoder=decode_message,
            message_handler=lambda msg, addr, tr: (
                handle_message(msg, addr, tr, sub_node, sub_disc, sub_hb, sub_reg)
                if sub_hb is not None
                else None
            ),
        )
        # Reserve an ephemeral port, then close it before the worker starts.
        temp_transport, _ = await start_udp_listener("127.0.0.1", 0)
        worker_port = temp_transport.get_extra_info("sockname")[1]
        temp_transport.close()
        await asyncio.sleep(0)

        worker_transport = None
        probe_task = None
        try:
            sub_hb = HeartbeatManager(
                node_id=sub_node.node_id,
                transport=sub_transport,
                peer_registry=sub_reg,
            )
            probe_task = asyncio.create_task(
                probe_bootstrap_peers_loop(
                    sub_node,
                    sub_transport,
                    sub_reg,
                    [("127.0.0.1", worker_port)],
                    interval=0.05,
                )
            )

            # Let at least one bootstrap probe fire while worker is still offline.
            await asyncio.sleep(0.12)
            assert sub_reg.get_peer("node-worker-late") is None

            # Now start the worker node on that bootstrap port.
            worker_transport, _ = await start_udp_listener(
                "127.0.0.1",
                worker_port,
                decoder=decode_message,
                message_handler=lambda msg, addr, tr: (
                    handle_message(
                        msg, addr, tr, worker_node, worker_disc, worker_hb, worker_reg
                    )
                    if worker_hb is not None
                    else None
                ),
            )
            worker_hb = HeartbeatManager(
                node_id=worker_node.node_id,
                transport=worker_transport,
                peer_registry=worker_reg,
            )

            deadline = asyncio.get_running_loop().time() + 2.0
            while asyncio.get_running_loop().time() < deadline:
                discovered = sub_reg.get_peer("node-worker-late")
                if discovered is not None and discovered.status == PeerStatus.ACTIVE:
                    break
                await asyncio.sleep(0.03)

            recovered = sub_reg.get_peer("node-worker-late")
            assert recovered is not None
            assert recovered.status == PeerStatus.ACTIVE
            assert recovered.port == worker_port
        finally:
            if probe_task is not None:
                probe_task.cancel()
                try:
                    await probe_task
                except asyncio.CancelledError:
                    pass
            if worker_transport is not None:
                worker_transport.close()
            sub_transport.close()
            await asyncio.sleep(0)

    asyncio.run(run_test())


def test_initial_task_dispatch_waits_for_fresh_dht_peer_resources() -> None:
    async def run_test() -> None:
        peer = PeerRecord(
            node_id="node-worker",
            host="127.0.0.1",
            port=9001,
            status=PeerStatus.INACTIVE,
        )
        registry = PeerRegistry()
        registry.register_peer(
            node_id=peer.node_id,
            host=peer.host,
            port=peer.port,
            status=PeerStatus.INACTIVE,
        )
        transport = FakeTransport()
        executor = TaskExecutor(
            node_id="node-origin",
            transport=transport,
            peer_registry=registry,
        )
        task = await executor.submit_task("sum", {"numbers": [1, 2]})
        dht = FakeLookupDHT(peer)
        startup_ready = asyncio.Event()
        dispatch = asyncio.create_task(
            dispatch_tasks_loop(
                executor,
                interval=0.01,
                startup_ready=startup_ready,
            )
        )
        lookup = asyncio.create_task(
            dht_lookup_loop(
                dht,  # type: ignore[arg-type]
                "node-origin",
                interval=0.01,
                peer_registry=registry,
                startup_ready=startup_ready,
                startup_timeout=1.0,
            )
        )

        try:
            await asyncio.wait_for(dht.lookup_started.wait(), timeout=0.5)
            await asyncio.sleep(0.05)
            assert not startup_ready.is_set()
            assert task.status == TaskStatus.PENDING
            assert not transport.sent_packets

            registry.update_peer(
                peer.node_id,
                status=PeerStatus.ACTIVE,
                cpu_percent=12.0,
                ram_percent=25.0,
                ram_total_mb=4096.0,
                ram_available_mb=3072.0,
                resource_timestamp=datetime.now(timezone.utc).isoformat(),
            )

            await asyncio.wait_for(startup_ready.wait(), timeout=0.5)
            deadline = asyncio.get_running_loop().time() + 0.5
            while task.status == TaskStatus.PENDING:
                if asyncio.get_running_loop().time() >= deadline:
                    raise AssertionError("task did not dispatch after peer convergence")
                await asyncio.sleep(0.01)

            assert task.status == TaskStatus.RUNNING
            assert len(transport.sent_packets) == 1
            assignment = decode_message(transport.sent_packets[0][0])
            assert assignment.type == MessageType.TASK_ASSIGN
            assert assignment.payload["task_id"] == task.task_id
        finally:
            dispatch.cancel()
            lookup.cancel()
            await asyncio.gather(dispatch, lookup, return_exceptions=True)

    asyncio.run(run_test())


def test_resource_gossip_reaches_active_peers_outside_dht_neighbour_set() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        peer_a = registry.register_peer(
            "peer-a", "127.0.0.1", 9001, status=PeerStatus.ACTIVE
        )
        registry.register_peer("peer-b", "127.0.0.1", 9002, status=PeerStatus.ACTIVE)
        transport = CaptureDatagramTransport()
        snapshot = ResourceSnapshot(
            cpu_percent=10.0,
            ram_percent=20.0,
            ram_total_mb=4096.0,
            ram_available_mb=3276.8,
            timestamp="2026-11-21T12:00:00+00:00",
        )

        class PartialDHT:
            def get_closest_local_peers(self, target_id):
                assert target_id == "origin"
                return [peer_a]

        gossip = asyncio.create_task(
            monitor_resource_usage(
                "origin",
                registry,
                transport,
                {"snapshot": snapshot},
                interval=1.0,
                dht=PartialDHT(),
            )
        )
        try:
            await asyncio.wait_for(transport.sent_event.wait(), timeout=1.0)
        finally:
            gossip.cancel()
            with pytest.raises(asyncio.CancelledError):
                await gossip

        destinations = {address[1] for _, address in transport.sent_packets}
        assert destinations == {9001, 9002}

    asyncio.run(run_test())


def test_heartbeat_matching_and_timeout_isolation() -> None:
    """Verify PONGs match strictly by request ID and endpoint/peer."""
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(5000.0)

    registry.register_peer("node-1", "127.0.0.1", 9001, last_seen=5000.0)
    registry.register_peer("node-2", "127.0.0.1", 9002, last_seen=5000.0)

    hb = HeartbeatManager(
        node_id="node-main",
        transport=transport,
        peer_registry=registry,
        timeout=5.0,
        clock=clock,
    )

    ping_1 = hb.send_heartbeat("node-1")
    ping_2 = hb.send_heartbeat("node-2")

    wrong_sender_pong = Message(
        type=MessageType.PONG,
        sender_id="node-2",
        message_id=ping_1,
        timestamp=clock(),
        payload={"ref_id": ping_1},
    )
    assert hb.handle_message(wrong_sender_pong) is None
    assert ping_1 in hb.pending_requests

    clock.advance(6.0)
    valid_pong_2 = Message(
        type=MessageType.PONG,
        sender_id="node-2",
        message_id=ping_2,
        timestamp=clock(),
        payload={"ref_id": ping_2},
    )
    assert hb.handle_message(valid_pong_2) is not None
    expired = hb.check_timeouts()

    assert expired == ["node-1"]
    assert registry.get_peer("node-1").status == PeerStatus.INACTIVE  # type: ignore[union-attr]
    assert registry.get_peer("node-2").status == PeerStatus.ACTIVE  # type: ignore[union-attr]


def test_udp_error_received_ignores_winerror_10054(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify WinError 10054 does not drop the UDP listener."""
    protocol = MeshWeaverUDPProtocol()
    transport = Mock()
    transport.get_extra_info.return_value = ("127.0.0.1", 9001)
    protocol.connection_made(transport)

    win_err = OSError("An existing connection was forcibly closed by the remote host")
    win_err.winerror = 10054  # type: ignore[attr-defined]

    with caplog.at_level(logging.DEBUG):
        protocol.error_received(win_err)
        protocol.error_received(ConnectionResetError(10054, "Connection reset"))

    assert protocol.transport is transport
    assert protocol.recoverable_errors == 2
    assert "Ignored recoverable UDP socket error" in caplog.text


def test_resource_update_received_over_udp() -> None:
    """Verify RESOURCE_UPDATE reaches the peer registry over real UDP."""

    async def run_test() -> None:
        node_a = Node(node_id="node-a")
        node_b = Node(node_id="node-b")

        registry_b = PeerRegistry()
        discovery_b = PeerDiscovery(registry_b)
        heartbeat_b: HeartbeatManager | None = None

        transport_a, _ = await start_udp_listener("127.0.0.1", 0)
        transport_b = None

        try:
            address_a = transport_a.get_extra_info("sockname")

            registry_b.register_peer(
                "node-a",
                address_a[0],
                address_a[1],
                status=PeerStatus.ACTIVE,
                last_seen=123.0,
            )

            transport_b, _ = await start_udp_listener(
                "127.0.0.1",
                0,
                decoder=decode_message,
                message_handler=lambda msg, addr, tr: (
                    handle_message(
                        msg,
                        addr,
                        tr,
                        node_b,
                        discovery_b,
                        heartbeat_b,
                        registry_b,
                    )
                    if heartbeat_b is not None
                    else None
                ),
            )

            heartbeat_b = HeartbeatManager(
                node_id=node_b.node_id,
                transport=transport_b,
                peer_registry=registry_b,
            )

            payload = {
                "cpu_percent": 25.0,
                "ram_percent": 60.0,
                "ram_total_mb": 8192.0,
                "ram_available_mb": 3276.8,
                "timestamp": "2026-12-04T06:00:00+00:00",
            }

            message = Message(
                type=MessageType.RESOURCE_UPDATE,
                sender_id=node_a.node_id,
                payload=payload,
            )

            address_b = transport_b.get_extra_info("sockname")
            transport_a.sendto(encode_message(message), address_b)

            deadline = asyncio.get_running_loop().time() + 2.0
            updated_peer = None

            while asyncio.get_running_loop().time() < deadline:
                updated_peer = registry_b.get_peer("node-a")
                if updated_peer is not None and updated_peer.cpu_percent == 25.0:
                    break
                await asyncio.sleep(0.02)

            updated_peer = registry_b.get_peer("node-a")

            assert updated_peer is not None
            assert updated_peer.cpu_percent == 25.0
            assert updated_peer.ram_percent == 60.0
            assert updated_peer.ram_total_mb == 8192.0
            assert updated_peer.ram_available_mb == 3276.8
            assert updated_peer.resource_timestamp == payload["timestamp"]
            assert updated_peer.last_seen == 123.0
            assert updated_peer.status == PeerStatus.ACTIVE

        finally:
            if transport_b is not None:
                transport_b.close()
            transport_a.close()
            await asyncio.sleep(0)


def test_resource_update_from_unknown_peer_is_rejected() -> None:
    """Verify unknown peers cannot create registry entries through resource updates."""

    node = Node(node_id="node-receiver")
    registry = PeerRegistry()
    discovery = PeerDiscovery(registry)
    transport = Mock()

    heartbeat = HeartbeatManager(
        node_id=node.node_id,
        transport=transport,
        peer_registry=registry,
    )

    message = Message(
        type=MessageType.RESOURCE_UPDATE,
        sender_id="unknown-node",
        payload={
            "cpu_percent": 20.0,
            "ram_percent": 50.0,
            "ram_total_mb": 8192.0,
            "ram_available_mb": 4096.0,
            "timestamp": "2026-12-04T06:00:00+00:00",
        },
    )

    handle_message(
        message,
        ("127.0.0.1", 9001),
        transport,
        node,
        discovery,
        heartbeat,
        registry,
    )

    assert registry.get_peer("unknown-node") is None
    assert len(registry) == 0


def test_resource_update_from_unexpected_address_is_rejected() -> None:
    """Verify registered peers cannot update resources from another endpoint."""

    node = Node(node_id="node-receiver")
    registry = PeerRegistry()
    discovery = PeerDiscovery(registry)
    transport = Mock()

    heartbeat = HeartbeatManager(
        node_id=node.node_id,
        transport=transport,
        peer_registry=registry,
    )

    registry.register_peer(
        "known-node",
        "127.0.0.1",
        9001,
        status=PeerStatus.ACTIVE,
        last_seen=123.0,
        cpu_percent=10.0,
    )

    message = Message(
        type=MessageType.RESOURCE_UPDATE,
        sender_id="known-node",
        payload={
            "cpu_percent": 80.0,
            "ram_percent": 70.0,
            "ram_total_mb": 8192.0,
            "ram_available_mb": 2457.6,
            "timestamp": "2026-12-04T06:00:00+00:00",
        },
    )

    handle_message(
        message,
        ("127.0.0.1", 9002),
        transport,
        node,
        discovery,
        heartbeat,
        registry,
    )

    peer = registry.get_peer("known-node")

    assert peer is not None
    assert peer.cpu_percent == 10.0
    assert peer.last_seen == 123.0
