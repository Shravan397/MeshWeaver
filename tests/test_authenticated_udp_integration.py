"""Real UDP integration coverage for authenticated serialized task execution."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

from meshweaver import __main__ as app
from meshweaver.config import NodeConfig
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import decode_message
from meshweaver.network.udp import start_udp_listener
from meshweaver.security.replay import ReplayGuard
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.task import TaskStatus

SHARED_KEY = "meshweaver-real-udp-integration-shared-key-32-bytes"


def _sum_values(left: int, right: int) -> int:
    return left + right


def test_two_real_udp_nodes_execute_authenticated_serialized_task() -> None:
    async def run() -> None:
        coordinator_node = SimpleNamespace(node_id="coordinator")
        worker_node = SimpleNamespace(node_id="worker")
        coordinator_registry = PeerRegistry()
        worker_registry = PeerRegistry()
        coordinator_ready = asyncio.Event()
        task_holder: dict[str, object] = {}

        coordinator_executor: TaskExecutor | None = None
        worker_executor: TaskExecutor | None = None
        coordinator_config: NodeConfig | None = None
        worker_config: NodeConfig | None = None
        coordinator_guard = ReplayGuard()
        worker_guard = ReplayGuard()

        def coordinator_handler(message, addr, transport) -> None:
            assert coordinator_executor is not None
            assert coordinator_config is not None
            app.handle_message(
                message,
                addr,
                transport,
                coordinator_node,
                Mock(),
                None,
                coordinator_registry,
                task_executor=coordinator_executor,
                config=coordinator_config,
                replay_guard=coordinator_guard,
            )
            task = task_holder.get("task")
            if task is not None and task.status in (
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
            ):
                coordinator_ready.set()

        def worker_handler(message, addr, transport) -> None:
            assert worker_executor is not None
            assert worker_config is not None
            app.handle_message(
                message,
                addr,
                transport,
                worker_node,
                Mock(),
                None,
                worker_registry,
                task_executor=worker_executor,
                config=worker_config,
                replay_guard=worker_guard,
            )

        coordinator_transport = None
        worker_transport = None
        try:
            coordinator_transport, _ = await start_udp_listener(
                "127.0.0.1",
                0,
                decoder=decode_message,
                message_handler=coordinator_handler,
            )
            worker_transport, _ = await start_udp_listener(
                "127.0.0.1",
                0,
                decoder=decode_message,
                message_handler=worker_handler,
            )

            coordinator_addr = coordinator_transport.get_extra_info("sockname")
            worker_addr = worker_transport.get_extra_info("sockname")

            coordinator_config = NodeConfig(
                trusted_serialized_peers=[("worker", worker_addr[0], worker_addr[1])],
                peer_signing_keys={"worker": SHARED_KEY},
            )
            worker_config = NodeConfig(
                trusted_serialized_peers=[
                    ("coordinator", coordinator_addr[0], coordinator_addr[1])
                ],
                peer_signing_keys={"coordinator": SHARED_KEY},
            )

            coordinator_registry.register_peer(
                "worker",
                worker_addr[0],
                worker_addr[1],
                status=PeerStatus.ACTIVE,
                cpu_percent=5.0,
            )
            worker_registry.register_peer(
                "coordinator",
                coordinator_addr[0],
                coordinator_addr[1],
                status=PeerStatus.ACTIVE,
                cpu_percent=10.0,
            )

            coordinator_executor = TaskExecutor(
                "coordinator",
                coordinator_transport,
                coordinator_registry,
                config=coordinator_config,
            )
            worker_executor = TaskExecutor(
                "worker",
                worker_transport,
                worker_registry,
                config=worker_config,
            )

            task = await coordinator_executor.submit_serialized_task(
                _sum_values, 19, 23
            )
            task_holder["task"] = task

            dispatched = await coordinator_executor.dispatch_next()
            assert dispatched is not None
            assert dispatched[1] == "worker"

            await asyncio.wait_for(coordinator_ready.wait(), timeout=5.0)
            assert task.status == TaskStatus.COMPLETED
            stored_result = coordinator_executor.get_result(task.task_id)
            assert stored_result is not None
            assert stored_result["output"] == 42

        finally:
            if coordinator_transport is not None:
                coordinator_transport.close()
            if worker_transport is not None:
                worker_transport.close()
            await asyncio.sleep(0)

    asyncio.run(run())
