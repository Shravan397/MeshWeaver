"""Tests for authenticated and replay-protected serialized task ingress."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from meshweaver import __main__ as app
from meshweaver.config import NodeConfig
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, decode_message
from meshweaver.security.replay import ReplayGuard
from meshweaver.security.signatures import sign_message, verify_message_signature
from meshweaver.tasks.executor import SERIALIZED_TASK_TYPE, TaskExecutor

KEY = "meshweaver-test-shared-secret-32-bytes-minimum"


class DummyTransport:
    def __init__(self) -> None:
        self.sent: list[tuple[bytes, tuple[str, int]]] = []

    def sendto(self, data: bytes, addr: tuple[str, int]) -> None:
        self.sent.append((data, addr))


def test_node_config_rejects_short_peer_signing_keys() -> None:
    with pytest.raises(ValueError, match="at least 32"):
        NodeConfig(peer_signing_keys={"peer-a": "short"})


def test_hmac_detects_message_tampering() -> None:
    message = Message(
        type="TASK_ASSIGN",
        sender_id="coordinator",
        payload={
            "task_id": "task-1",
            "task_type": SERIALIZED_TASK_TYPE,
            "payload": {"serialized_data": "abc"},
            "assignment_attempt": 1,
        },
    )
    sign_message(message, KEY)
    assert verify_message_signature(message, KEY)
    message.payload["task_id"] = "tampered"
    assert not verify_message_signature(message, KEY)


def test_replay_guard_rejects_duplicate_and_expired_messages() -> None:
    now = [1_000.0]
    guard = ReplayGuard(ttl_seconds=10, clock=lambda: now[0])
    fresh = Message(type="TASK_ASSIGN", sender_id="peer", payload={}, timestamp=now[0])
    assert guard.accept(fresh)
    assert not guard.accept(fresh)
    old = Message(
        type="TASK_ASSIGN",
        sender_id="peer",
        payload={},
        timestamp=now[0] - 11,
    )
    assert not guard.accept(old)


def _config() -> NodeConfig:
    return NodeConfig(
        trusted_serialized_peers=[("remote-node", "127.0.0.1", 9001)],
        peer_signing_keys={"remote-node": KEY},
    )


def _registry() -> PeerRegistry:
    registry = PeerRegistry()
    registry.register_peer("remote-node", "127.0.0.1", 9001, status=PeerStatus.ACTIVE)
    return registry


def _assignment() -> Message:
    message = Message(
        type="TASK_ASSIGN",
        sender_id="remote-node",
        payload={
            "task_id": "task-auth-1",
            "task_type": SERIALIZED_TASK_TYPE,
            "payload": {"serialized_data": "not-run-here", "task_hash": "hash"},
            "assignment_attempt": 1,
        },
    )
    sign_message(message, KEY)
    return message


def test_udp_requires_hmac_and_rejects_replayed_assignment() -> None:
    message = _assignment()
    coroutines = []

    def capture(coro):
        coroutines.append(coro)
        return Mock()

    guard = ReplayGuard()
    with patch.object(app.asyncio, "create_task", side_effect=capture) as create:
        for _ in range(2):
            app.handle_message(
                message,
                ("127.0.0.1", 9001),
                Mock(),
                SimpleNamespace(node_id="local-node"),
                Mock(),
                Mock(),
                _registry(),
                task_executor=Mock(),
                config=_config(),
                replay_guard=guard,
            )
    assert create.call_count == 1
    for coroutine in coroutines:
        coroutine.close()


def test_udp_rejects_unsigned_serialized_assignment() -> None:
    message = _assignment()
    message.payload.pop("_meshweaver_signature")
    scheduled = []
    with patch.object(
        app.asyncio,
        "create_task",
        side_effect=lambda coro: scheduled.append(coro),
    ):
        app.handle_message(
            message,
            ("127.0.0.1", 9001),
            Mock(),
            SimpleNamespace(node_id="local-node"),
            Mock(),
            Mock(),
            _registry(),
            task_executor=Mock(),
            config=_config(),
            replay_guard=ReplayGuard(),
        )
    assert not scheduled


def test_dispatch_signs_serialized_assignment_and_fails_closed_without_key() -> None:
    async def run() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "worker-a", "127.0.0.1", 9011, status=PeerStatus.ACTIVE, cpu_percent=1.0
        )
        transport = DummyTransport()
        executor = TaskExecutor(
            "coordinator",
            transport,
            registry,
            config=NodeConfig(peer_signing_keys={"worker-a": KEY}),
        )

        def add(a: int, b: int) -> int:
            return a + b

        task = await executor.submit_serialized_task(add, 2, 3)
        assert await executor.dispatch_next() is not None
        message = decode_message(transport.sent[0][0])
        assert verify_message_signature(message, KEY)
        assert task.status.value == "RUNNING"

        registry2 = PeerRegistry()
        registry2.register_peer(
            "worker-b", "127.0.0.1", 9012, status=PeerStatus.ACTIVE, cpu_percent=1.0
        )
        executor2 = TaskExecutor(
            "coordinator",
            DummyTransport(),
            registry2,
            config=NodeConfig(peer_signing_keys={"different-peer": KEY}),
        )
        blocked = await executor2.submit_serialized_task(add, 4, 5)
        assert await executor2.dispatch_next() is None
        assert blocked.status.value == "PENDING"
        assert executor2.task_queue.size() == 1

    asyncio.run(run())
