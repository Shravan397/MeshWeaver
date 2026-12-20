"""Tests for MeshClient Python API, ResourceGossipEngine, Scheduler, and CLI."""

from __future__ import annotations

import asyncio
import json
import socket
import struct
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from meshweaver.cli.commands import run_subcommand
from meshweaver.client import MeshClient
from meshweaver.config import NodeConfig
from meshweaver.monitoring.gossip import ResourceGossipEngine
from meshweaver.monitoring.resource_monitor import ResourceSnapshot
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType
from meshweaver.node import Node
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.scheduler import evaluate_workers
from meshweaver.web_dashboard import WebDashboard

TOKEN = "meshweaver-cli-integration-token-32-bytes-minimum"


def _reserve_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _multiply_values(a: int, b: int) -> int:
    return a * b


def test_config_profiles_and_safe_dict_redact_secrets() -> None:
    cfg = NodeConfig.from_profile(
        "constrained",
        peer_signing_keys={"peer-1": "super-secret-signing-key-32-bytes-min"},
    )
    assert cfg.profile == "constrained"
    assert cfg.max_concurrent_tasks == 2
    assert cfg.gossip_interval_seconds == 10.0
    safe = cfg.to_safe_dict()
    assert "super-secret" not in json.dumps(safe)
    assert safe["configured_signing_peer_ids"] == ["peer-1"]


def test_gossip_engine_deduplicates_rejects_stale_and_forwards() -> None:
    registry = PeerRegistry()
    registry.register_peer("node-origin", "127.0.0.1", 9101, status=PeerStatus.ACTIVE)
    registry.register_peer("node-relay", "127.0.0.1", 9102, status=PeerStatus.ACTIVE)
    registry.register_peer("node-other", "127.0.0.1", 9103, status=PeerStatus.ACTIVE)
    gossip = ResourceGossipEngine("node-local", registry, fanout=2, max_ttl=2)
    transport = Mock()
    transport.sendto = Mock()

    fresh_ts = datetime.now(timezone.utc).isoformat()
    msg = Message(
        type=MessageType.RESOURCE_UPDATE,
        sender_id="node-relay",
        payload={
            "origin_id": "node-origin",
            "cpu_percent": 18.5,
            "ram_percent": 42.0,
            "ram_total_mb": 8192.0,
            "ram_available_mb": 4750.0,
            "timestamp": fresh_ts,
            "active_tasks": 1,
            "version": 1,
            "ttl": 1,
        },
    )
    res1 = gossip.handle_resource_update(msg, ("127.0.0.1", 9102), transport=transport)
    assert res1["accepted"] is True
    assert res1["forwarded"] == 1
    updated = registry.get_peer("node-origin")
    assert updated is not None
    assert updated.cpu_percent == 18.5
    assert updated.active_tasks == 1

    # Duplicate suppressed
    res2 = gossip.handle_resource_update(msg, ("127.0.0.1", 9102), transport=transport)
    assert res2["accepted"] is False
    assert res2["reason"] == "duplicate_suppressed"

    # Stale update rejected
    stale_ts = (datetime.now(timezone.utc) - timedelta(seconds=40)).isoformat()
    stale_msg = Message(
        type=MessageType.RESOURCE_UPDATE,
        sender_id="node-origin",
        payload={
            "origin_id": "node-origin",
            "cpu_percent": 5.0,
            "ram_percent": 20.0,
            "ram_total_mb": 8192.0,
            "ram_available_mb": 6500.0,
            "timestamp": stale_ts,
            "version": 2,
            "ttl": 0,
        },
    )
    res3 = gossip.handle_resource_update(stale_msg, ("127.0.0.1", 9101))
    assert res3["accepted"] is False
    assert res3["reason"] == "stale_or_skewed"

    # Local snapshot broadcast
    sent = gossip.broadcast_local_snapshot(
        ResourceSnapshot(10.0, 25.0, 8192.0, 6144.0, fresh_ts),
        transport,
        active_tasks=0,
    )
    assert sent == 2


def test_evaluate_workers_produces_transparent_scores() -> None:
    now = datetime.now(timezone.utc).isoformat()
    peers = [
        {
            "node_id": "w-low",
            "status": "active",
            "cpu_percent": 12.0,
            "ram_percent": 30.0,
            "ram_available_mb": 4096.0,
            "last_seen": datetime.now(timezone.utc).timestamp(),
            "resource_timestamp": now,
            "active_tasks": 0,
        },
        {
            "node_id": "w-busy",
            "status": "active",
            "cpu_percent": 65.0,
            "ram_percent": 80.0,
            "ram_available_mb": 512.0,
            "last_seen": datetime.now(timezone.utc).timestamp(),
            "resource_timestamp": now,
            "active_tasks": 2,
        },
        {
            "node_id": "w-offline",
            "status": "inactive",
            "cpu_percent": 1.0,
            "last_seen": datetime.now(timezone.utc).timestamp(),
        },
    ]
    scores = evaluate_workers(peers, response_times_seconds={"w-low": 0.005})
    assert [s.node_id for s in scores] == ["w-low", "w-busy", "w-offline"]
    assert scores[0].eligible is True
    assert scores[0].total_score < scores[1].total_score
    assert scores[2].eligible is False
    assert "inactive" in (scores[2].rejection_reason or "")


def test_mesh_client_executes_built_in_and_serialized_tasks_remotely() -> None:
    async def run() -> None:
        worker_port = _reserve_udp_port()
        origin_port = _reserve_udp_port()
        key = "meshweaver-meshclient-shared-key-32-bytes-min"

        worker_cfg = NodeConfig(
            listen_host="127.0.0.1",
            listen_port=worker_port,
            heartbeat_interval_seconds=0.4,
            heartbeat_timeout_seconds=10.0,
            gossip_interval_seconds=0.4,
            trusted_serialized_peers=[("origin-client", "127.0.0.1", origin_port)],
            peer_signing_keys={"origin-client": key},
        )
        origin_cfg = NodeConfig(
            listen_host="127.0.0.1",
            listen_port=origin_port,
            bootstrap_peers=[("127.0.0.1", worker_port)],
            heartbeat_interval_seconds=0.4,
            heartbeat_timeout_seconds=10.0,
            gossip_interval_seconds=0.4,
            trusted_serialized_peers=[("worker-client", "127.0.0.1", worker_port)],
            peer_signing_keys={"worker-client": key},
        )

        async with (
            MeshClient(worker_cfg, node=Node(node_id="worker-client")) as worker,
            MeshClient(origin_cfg, node=Node(node_id="origin-client")) as origin,
        ):
            # Wait for peer discovery and fresh resource telemetry
            deadline = asyncio.get_running_loop().time() + 10.0
            while asyncio.get_running_loop().time() < deadline:
                peers = origin.list_peers()
                if (
                    peers
                    and peers[0]["status"] == "active"
                    and peers[0]["cpu_percent"] is not None
                    and peers[0]["resource_timestamp"] is not None
                ):
                    break
                await asyncio.sleep(0.15)

            task = await origin.submit_task("fibonacci", {"n": 12}, name="fib-12-test")
            res = await origin.wait_for_result(task.task_id, timeout=10.0)
            assert res["status"] == "COMPLETED"
            assert res["output"]["fibonacci"] == 144
            assert res["worker_id"] == worker.node_id

            product = await origin.submit(_multiply_values, 7, 9, timeout=10.0)
            assert product == 63
            assert origin.get_metrics()["node_id"] == "origin-client"
            assert len(origin.get_scheduler_decisions()) >= 2
            assert len(origin.get_events()) >= 1

    asyncio.run(run())


def test_cli_subcommands_against_live_dashboard(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert run_subcommand(["version"]) == 0
    assert "MeshWeaver" in capsys.readouterr().out

    async def run() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "worker-cli",
            "127.0.0.1",
            9401,
            status=PeerStatus.ACTIVE,
            cpu_percent=5.0,
            ram_available_mb=2048.0,
            resource_timestamp=datetime.now(timezone.utc).isoformat(),
        )
        executor = TaskExecutor("node-cli", Mock(), registry)
        dashboard = WebDashboard("node-cli", executor, registry, TOKEN, port=0)
        await dashboard.start()
        try:
            assert dashboard.address is not None
            api_url = f"http://{dashboard.address[0]}:{dashboard.address[1]}"

            def call(argv: list[str]) -> tuple[int, str]:
                capsys.readouterr()
                rc = run_subcommand([*argv, "--api-url", api_url, "--token", TOKEN])
                return rc, capsys.readouterr().out

            rc, out = await asyncio.to_thread(call, ["node", "status", "--json"])
            assert rc == 0 and json.loads(out)["node_id"] == "node-cli"

            rc, out = await asyncio.to_thread(call, ["peers", "--json"])
            assert rc == 0 and any(
                n["node_id"] == "worker-cli" for n in json.loads(out)["nodes"]
            )

            rc, out = await asyncio.to_thread(
                call,
                [
                    "submit",
                    "fibonacci",
                    "--kwargs",
                    '{"n":10}',
                    "--name",
                    "cli-fib",
                    "--json",
                ],
            )
            assert rc == 0
            created = json.loads(out)
            assert created["status"] == "PENDING"

            rc, out = await asyncio.to_thread(call, ["tasks", "--json"])
            assert rc == 0 and json.loads(out)[0]["task_id"] == created["task_id"]

            rc, out = await asyncio.to_thread(call, ["health"])
            assert rc == 0 and "Status: OK" in out
        finally:
            await dashboard.close()

    asyncio.run(run())


def test_websocket_endpoint_streams_live_state_and_rejects_bad_token() -> None:
    async def run() -> None:
        registry = PeerRegistry()
        executor = TaskExecutor("node-ws", Mock(), registry)
        dashboard = WebDashboard("node-ws", executor, registry, TOKEN, port=0)
        await dashboard.start()
        try:
            assert dashboard.address is not None
            host, port = dashboard.address

            # Bad token rejected with 401
            r_bad, w_bad = await asyncio.open_connection(host, port)
            w_bad.write(
                f"GET /ws?token=wrong HTTP/1.1\r\nHost: {host}:{port}\r\n"
                "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n".encode("ascii")
            )
            await w_bad.drain()
            status_line = await r_bad.readline()
            assert b"401" in status_line
            w_bad.close()

            # Valid token receives live JSON state frame
            r, w = await asyncio.open_connection(host, port)
            w.write(
                f"GET /ws?token={TOKEN} HTTP/1.1\r\nHost: {host}:{port}\r\n"
                "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n".encode("ascii")
            )
            await w.drain()
            handshake = await r.readuntil(b"\r\n\r\n")
            assert b"101 Switching Protocols" in handshake

            hdr = await r.readexactly(2)
            assert (hdr[0] & 0x0F) == 0x1
            length = hdr[1] & 0x7F
            if length == 126:
                length = struct.unpack("!H", await r.readexactly(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", await r.readexactly(8))[0]
            frame_payload = json.loads((await r.readexactly(length)).decode("utf-8"))
            assert frame_payload["type"] == "state"
            assert frame_payload["data"]["node_id"] == "node-ws"
            w.close()
        finally:
            await dashboard.close()

    asyncio.run(run())
