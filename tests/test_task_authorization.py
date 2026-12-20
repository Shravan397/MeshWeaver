import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from meshweaver import __main__ as app
from meshweaver.config import NodeConfig
from meshweaver.network.protocol import Message
from meshweaver.tasks.executor import SERIALIZED_TASK_TYPE


def _security_message(message_type, payload):
    return Message(
        type=message_type,
        sender_id="remote-node",
        payload=payload,
    )


def _security_peer_registry():
    registry = Mock()
    registry.get_peer.return_value = SimpleNamespace(
        node_id="remote-node",
        host="127.0.0.1",
        port=9001,
        tcp_port=9002,
    )
    return registry


def test_udp_rejects_untrusted_serialized_assignment_before_scheduling():
    message = _security_message(
        "TASK_ASSIGN",
        {
            "task_id": "serialized-task-1",
            "task_type": SERIALIZED_TASK_TYPE,
        },
    )
    executor = Mock()
    transport = Mock()

    with patch.object(app.asyncio, "create_task") as create_task:
        app.handle_message(
            message,
            ("127.0.0.1", 9001),
            transport,
            SimpleNamespace(node_id="local-node"),
            Mock(),
            Mock(),
            _security_peer_registry(),
            task_executor=executor,
            config=NodeConfig(),
        )

    create_task.assert_not_called()


def test_udp_rejects_untrusted_serialized_result_before_processing():
    message = _security_message(
        "TASK_RESULT",
        {"task_id": "serialized-task-2", "status": "completed"},
    )
    executor = Mock()
    executor.expects_serialized_result.return_value = True

    app.handle_message(
        message,
        ("127.0.0.1", 9001),
        Mock(),
        SimpleNamespace(node_id="local-node"),
        Mock(),
        Mock(),
        _security_peer_registry(),
        task_executor=executor,
        config=NodeConfig(),
    )

    executor.handle_result_message.assert_not_called()


def test_tcp_rejects_untrusted_serialized_assignment_before_execution():
    message = _security_message(
        "TASK_ASSIGN",
        {
            "task_id": "serialized-task-3",
            "task_type": SERIALIZED_TASK_TYPE,
        },
    )
    executor = Mock()
    executor.execute_assigned_task = AsyncMock()

    asyncio.run(
        app.handle_tcp_message(
            message,
            SimpleNamespace(peer_address=("127.0.0.1", 50000)),
            SimpleNamespace(node_id="local-node"),
            _security_peer_registry(),
            executor,
            Mock(),
            Mock(),
            config=NodeConfig(),
        )
    )

    executor.execute_assigned_task.assert_not_awaited()


def test_tcp_rejects_untrusted_serialized_result_before_processing():
    message = _security_message(
        "TASK_RESULT",
        {"task_id": "serialized-task-4", "status": "completed"},
    )
    executor = Mock()
    executor.expects_serialized_result.return_value = True

    asyncio.run(
        app.handle_tcp_message(
            message,
            SimpleNamespace(peer_address=("127.0.0.1", 50000)),
            SimpleNamespace(node_id="local-node"),
            _security_peer_registry(),
            executor,
            Mock(),
            Mock(),
            config=NodeConfig(),
        )
    )

    executor.handle_result_message.assert_not_called()


@pytest.mark.parametrize("pins", [{}, {"remote-node": "a" * 64}])
def test_tcp_rejects_tls_peer_without_matching_node_fingerprint(pins):
    message = _security_message(
        "TASK_ASSIGN",
        {
            "task_id": "identity-probe",
            "task_type": "echo",
            "payload": {"message": "must not execute"},
            "assignment_attempt": 1,
        },
    )
    executor = Mock()
    executor.execute_assigned_task = AsyncMock()
    audit = Mock()
    connection = SimpleNamespace(
        peer_address=("127.0.0.1", 50000),
        peer_certificate_fingerprint="b" * 64,
    )
    config = NodeConfig(
        tls_certfile="node.crt",
        tls_keyfile="node.key",
        tls_ca_file="ca.crt",
        tls_peer_fingerprints=pins,
    )

    asyncio.run(
        app.handle_tcp_message(
            message,
            connection,
            SimpleNamespace(node_id="local-node"),
            _security_peer_registry(),
            executor,
            Mock(),
            Mock(),
            config=config,
            security_audit=audit,
        )
    )

    executor.execute_assigned_task.assert_not_awaited()
    audit.record_unauthorized_rejected.assert_called_once()
