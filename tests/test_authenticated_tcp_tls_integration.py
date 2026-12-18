"""End-to-end authenticated serialized-task exchange over mutual-TLS TCP."""

from __future__ import annotations

import asyncio
import hashlib
import ssl
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from meshweaver import __main__ as app
from meshweaver.config import NodeConfig
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType
from meshweaver.network.tcp import (
    MeshWeaverTCPClient,
    MeshWeaverTCPConnection,
    MeshWeaverTCPServer,
    build_client_ssl_context,
    build_server_ssl_context,
)
from meshweaver.security.replay import ReplayGuard
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.task import TaskStatus

SHARED_KEY = "meshweaver-real-tcp-integration-shared-key-32-bytes"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CERT_DIR = PROJECT_ROOT / "certs"
CERT_FILE = CERT_DIR / "node.crt"
KEY_FILE = CERT_DIR / "node.key"
CA_FILE = CERT_DIR / "ca.crt"


def _multiply(left: int, right: int) -> int:
    return left * right


def _certificate_fingerprint() -> str:
    certificate_der = ssl.PEM_cert_to_DER_cert(CERT_FILE.read_text(encoding="ascii"))
    return hashlib.sha256(certificate_der).hexdigest()


@pytest.mark.skipif(
    not (CERT_FILE.is_file() and KEY_FILE.is_file() and CA_FILE.is_file()),
    reason=(
        "Local mutual-TLS certificates are missing; run "
        "python scripts/dev/generate_dev_certs.py first"
    ),
)
def test_two_real_tcp_nodes_execute_authenticated_task_over_mutual_tls() -> None:
    async def run() -> None:
        coordinator_node = SimpleNamespace(node_id="coordinator")
        worker_node = SimpleNamespace(node_id="worker")

        coordinator_registry = PeerRegistry()
        worker_registry = PeerRegistry()

        coordinator_done = asyncio.Event()
        identity_probe_result_received = asyncio.Event()
        task_ref: dict[str, object] = {}
        fingerprint = _certificate_fingerprint()

        coordinator_tls_server = build_server_ssl_context(
            str(CERT_FILE), str(KEY_FILE), str(CA_FILE)
        )
        worker_tls_server = build_server_ssl_context(
            str(CERT_FILE), str(KEY_FILE), str(CA_FILE)
        )
        coordinator_tls_client = build_client_ssl_context(
            str(CERT_FILE), str(KEY_FILE), str(CA_FILE)
        )
        worker_tls_client = build_client_ssl_context(
            str(CERT_FILE), str(KEY_FILE), str(CA_FILE)
        )

        coordinator_tcp_client = MeshWeaverTCPClient(ssl_context=coordinator_tls_client)
        worker_tcp_client = MeshWeaverTCPClient(ssl_context=worker_tls_client)

        coordinator_config = NodeConfig(
            trusted_serialized_peers=[("worker", "127.0.0.1", 9301)],
            peer_signing_keys={"worker": SHARED_KEY},
            tls_certfile=str(CERT_FILE),
            tls_keyfile=str(KEY_FILE),
            tls_ca_file=str(CA_FILE),
            tls_peer_fingerprints={"worker": fingerprint},
        )
        worker_config = NodeConfig(
            trusted_serialized_peers=[("coordinator", "127.0.0.1", 9300)],
            peer_signing_keys={"coordinator": SHARED_KEY},
            tls_certfile=str(CERT_FILE),
            tls_keyfile=str(KEY_FILE),
            tls_ca_file=str(CA_FILE),
            tls_peer_fingerprints={"coordinator": fingerprint},
        )

        # UDP is not used by this test; TCP is the only task transport.
        coordinator_executor = TaskExecutor(
            "coordinator",
            Mock(),
            coordinator_registry,
            config=coordinator_config,
            tcp_client=coordinator_tcp_client,
        )
        worker_executor = TaskExecutor(
            "worker",
            Mock(),
            worker_registry,
            config=worker_config,
            tcp_client=worker_tcp_client,
        )

        coordinator_guard = ReplayGuard()
        worker_guard = ReplayGuard()

        async def coordinator_handler(
            message, connection: MeshWeaverTCPConnection
        ) -> None:
            await app.handle_tcp_message(
                message,
                connection,
                coordinator_node,
                coordinator_registry,
                coordinator_executor,
                coordinator_tcp_client,
                Mock(),
                coordinator_config,
                coordinator_guard,
            )
            task = task_ref.get("task")
            if task is not None and task.status in (
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
            ):
                coordinator_done.set()

        async def worker_handler(message, connection: MeshWeaverTCPConnection) -> None:
            if (
                message.type == MessageType.TASK_RESULT
                and message.payload.get("task_id") == "identity-probe"
            ):
                identity_probe_result_received.set()
            await app.handle_tcp_message(
                message,
                connection,
                worker_node,
                worker_registry,
                worker_executor,
                worker_tcp_client,
                Mock(),
                worker_config,
                worker_guard,
            )

        coordinator_server = MeshWeaverTCPServer(
            "127.0.0.1",
            0,
            coordinator_handler,
            ssl_context=coordinator_tls_server,
        )
        worker_server = MeshWeaverTCPServer(
            "127.0.0.1",
            0,
            worker_handler,
            ssl_context=worker_tls_server,
        )

        await coordinator_server.start()
        await worker_server.start()

        try:
            coordinator_address = coordinator_server.address
            worker_address = worker_server.address
            assert coordinator_address is not None
            assert worker_address is not None

            coordinator_registry.register_peer(
                "worker",
                "127.0.0.1",
                9301,
                status=PeerStatus.ACTIVE,
                cpu_percent=5.0,
                tcp_port=worker_address[1],
            )
            worker_registry.register_peer(
                "coordinator",
                "127.0.0.1",
                9300,
                status=PeerStatus.ACTIVE,
                cpu_percent=10.0,
                tcp_port=coordinator_address[1],
            )

            coordinator_config.tls_peer_fingerprints["worker"] = "0" * 64
            await worker_tcp_client.send_message(
                "127.0.0.1",
                coordinator_address[1],
                Message(
                    type=MessageType.TASK_ASSIGN,
                    sender_id="worker",
                    payload={
                        "task_id": "identity-probe",
                        "task_type": "echo",
                        "payload": {"message": "untrusted identity"},
                        "assignment_attempt": 1,
                    },
                ),
            )
            await asyncio.sleep(0.1)
            assert not identity_probe_result_received.is_set()
            coordinator_config.tls_peer_fingerprints["worker"] = fingerprint

            task = await coordinator_executor.submit_serialized_task(_multiply, 6, 7)
            task_ref["task"] = task

            dispatched = await coordinator_executor.dispatch_next()
            assert dispatched is not None
            assert dispatched[1] == "worker"

            await asyncio.wait_for(coordinator_done.wait(), timeout=8.0)

            assert task.status == TaskStatus.COMPLETED
            result = coordinator_executor.get_result(task.task_id)
            assert result is not None
            assert result["output"] == 42
        finally:
            await coordinator_server.close()
            await worker_server.close()

    asyncio.run(run())
