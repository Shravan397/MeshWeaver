"""Integration tests for DHT, gossip ordering, scheduler, and recovery."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta, timezone

from meshweaver.config import NodeConfig
from meshweaver.network.dht import KademliaDHT
from meshweaver.network.discovery import PeerDiscovery
from meshweaver.network.heartbeat import HeartbeatManager
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.scheduler import select_best_peer


class FakeTransport:
    """In-memory UDP transport stand-in."""

    def __init__(self) -> None:
        self.sent_packets: list[tuple[bytes, tuple[str, int]]] = []

    def sendto(self, message: bytes, address: tuple[str, int]) -> int:
        self.sent_packets.append((message, address))
        return len(message)


class FakeClock:
    """Deterministic clock for timeout and recovery testing."""

    def __init__(self, start: float) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_discovery_preserves_tcp_port_and_avoids_duplicate_records() -> None:
    registry = PeerRegistry()
    dht = KademliaDHT(local_node_id="node-local", registry=registry)
    discovery = PeerDiscovery(registry, dht=dht)

    initial_ping = Message(
        type=MessageType.PING,
        sender_id="node-worker-1",
        payload={"tcp_port": 9501},
    )
    record = discovery.handle_discovery_message(initial_ping, ("127.0.0.1", 9101))
    assert record.tcp_port == 9501
    assert len(registry) == 1
    assert dht.routing_table.peer_count() == 1

    # Subsequent PING without tcp_port must not wipe tcp_port or duplicate record
    refresh_ping = Message(
        type=MessageType.PING,
        sender_id="node-worker-1",
        payload={"target": "127.0.0.1:9100"},
    )
    refreshed = discovery.handle_discovery_message(refresh_ping, ("127.0.0.1", 9101))
    assert refreshed.tcp_port == 9501
    assert len(registry) == 1
    assert dht.routing_table.peer_count() == 1


def test_gossip_ordering_and_scheduler_rejects_stale_metrics() -> None:
    registry = PeerRegistry()
    now_epoch = time.time()
    now_utc = datetime.now(timezone.utc)

    # Worker A has fresh low CPU (15%)
    ts_a_new = now_utc.isoformat()
    registry.register_peer(
        "worker-a",
        "127.0.0.1",
        9101,
        status=PeerStatus.ACTIVE,
        cpu_percent=15.0,
        ram_percent=40.0,
        ram_total_mb=8192.0,
        ram_available_mb=4915.2,
        resource_timestamp=ts_a_new,
        last_seen=now_epoch,
    )

    # Worker B has stale metric timestamp (older than 15s) despite 5% CPU
    ts_b_stale = (now_utc - timedelta(seconds=25)).isoformat()
    registry.register_peer(
        "worker-b",
        "127.0.0.1",
        9102,
        status=PeerStatus.ACTIVE,
        cpu_percent=5.0,
        ram_percent=20.0,
        ram_total_mb=8192.0,
        ram_available_mb=6553.6,
        resource_timestamp=ts_b_stale,
        last_seen=now_epoch,
    )

    # Worker C has fresh 15% CPU but less available RAM than Worker A
    registry.register_peer(
        "worker-c",
        "127.0.0.1",
        9103,
        status=PeerStatus.ACTIVE,
        cpu_percent=15.0,
        ram_percent=75.0,
        ram_total_mb=8192.0,
        ram_available_mb=2048.0,
        resource_timestamp=ts_a_new,
        last_seen=now_epoch,
    )

    selected = select_best_peer(
        registry.get_all_peers(as_dicts=True),
        local_node_id="coordinator",
        heartbeat_timeout_seconds=15.0,
    )
    assert selected is not None
    assert selected["node_id"] == "worker-a"


def test_failure_detection_scheduler_exclusion_and_recovery_flow() -> None:
    transport = FakeTransport()
    registry = PeerRegistry()
    clock = FakeClock(time.time() - 10.0)
    discovery = PeerDiscovery(registry)

    now_utc = datetime.now(timezone.utc)
    fresh_iso = now_utc.isoformat()

    registry.register_peer(
        "worker-primary",
        "127.0.0.1",
        9201,
        status=PeerStatus.ACTIVE,
        cpu_percent=10.0,
        ram_available_mb=4000.0,
        resource_timestamp=fresh_iso,
        last_seen=clock(),
    )
    registry.register_peer(
        "worker-backup",
        "127.0.0.1",
        9202,
        status=PeerStatus.ACTIVE,
        cpu_percent=35.0,
        ram_available_mb=2000.0,
        resource_timestamp=fresh_iso,
        last_seen=clock(),
    )

    hb = HeartbeatManager(
        node_id="coordinator",
        transport=transport,
        peer_registry=registry,
        interval=5.0,
        timeout=5.0,
        clock=clock,
    )

    # Initial selection picks lower-CPU primary worker
    first_pick = select_best_peer(
        registry.get_all_peers(as_dicts=True),
        local_node_id="coordinator",
        heartbeat_timeout_seconds=15.0,
    )
    assert first_pick is not None
    assert first_pick["node_id"] == "worker-primary"

    # Send heartbeat, advance past 15s timeout without PONG -> primary marked INACTIVE
    hb.send_heartbeat("worker-primary")
    clock.advance(10.0)
    registry.update_peer("worker-backup", last_seen=clock(), refresh_last_seen=False)
    timed_out = hb.check_timeouts()
    assert "worker-primary" in timed_out

    primary_record = registry.get_peer("worker-primary")
    assert primary_record is not None
    assert primary_record.status == PeerStatus.INACTIVE

    # Scheduler now excludes primary and selects replacement worker-backup
    replacement_pick = select_best_peer(
        registry.get_all_peers(as_dicts=True),
        local_node_id="coordinator",
        heartbeat_timeout_seconds=15.0,
    )
    assert replacement_pick is not None
    assert replacement_pick["node_id"] == "worker-backup"

    # Primary recovers via discovery PING + fresh RESOURCE_UPDATE
    rejoin_ping = Message(
        type=MessageType.PING,
        sender_id="worker-primary",
        payload={"tcp_port": 9601},
    )
    discovery.handle_discovery_message(rejoin_ping, ("127.0.0.1", 9201))
    recovered_ts = datetime.now(timezone.utc).isoformat()
    registry.update_peer(
        "worker-primary",
        cpu_percent=8.0,
        ram_available_mb=4500.0,
        resource_timestamp=recovered_ts,
        refresh_last_seen=False,
    )

    recovered_pick = select_best_peer(
        registry.get_all_peers(as_dicts=True),
        local_node_id="coordinator",
        heartbeat_timeout_seconds=15.0,
    )
    assert recovered_pick is not None
    assert recovered_pick["node_id"] == "worker-primary"
    assert recovered_pick["tcp_port"] == 9601


def test_task_executor_requeues_orphaned_task_and_ignores_late_attempt() -> None:
    async def _run() -> None:
        transport = FakeTransport()
        registry = PeerRegistry()
        now_epoch = time.time()
        fresh_iso = datetime.now(timezone.utc).isoformat()

        registry.register_peer(
            "worker-1",
            "127.0.0.1",
            9301,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
            resource_timestamp=fresh_iso,
            last_seen=now_epoch,
        )
        registry.register_peer(
            "worker-2",
            "127.0.0.1",
            9302,
            status=PeerStatus.ACTIVE,
            cpu_percent=30.0,
            resource_timestamp=fresh_iso,
            last_seen=now_epoch,
        )

        executor = TaskExecutor(
            node_id="coordinator",
            transport=transport,
            peer_registry=registry,
            config=NodeConfig(heartbeat_timeout_seconds=15.0),
        )

        task = await executor.submit_task("sum", {"numbers": [4, 6, 10]})
        dispatched_1 = await executor.dispatch_next()
        assert dispatched_1 is not None
        assert dispatched_1[1] == "worker-1"

        # Simulate worker-1 going INACTIVE before returning result
        registry.update_peer(
            "worker-1",
            status=PeerStatus.INACTIVE,
            refresh_last_seen=False,
        )
        requeued = await executor.requeue_orphaned_tasks()
        assert task.task_id in requeued

        # Dispatch attempt 2 to worker-2
        dispatched_2 = await executor.dispatch_next()
        assert dispatched_2 is not None
        assert dispatched_2[1] == "worker-2"

        # Late result from worker-1 (attempt 1) must be rejected
        late_msg = Message(
            type=MessageType.TASK_RESULT,
            sender_id="worker-1",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 1,
                "status": "COMPLETED",
                "output": {"sum": 999},
            },
        )
        assert executor.handle_result_message(late_msg) is False

        # Valid result from worker-2 (attempt 2) is accepted
        valid_msg = Message(
            type=MessageType.TASK_RESULT,
            sender_id="worker-2",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 2,
                "status": "COMPLETED",
                "output": {"sum": 20},
            },
        )
        assert executor.handle_result_message(valid_msg) is True
        stored = executor.get_result(task.task_id)
        assert stored is not None
        assert stored["output"] == {"sum": 20}

    asyncio.run(_run())
