"""Fault-injection test for authenticated task reassignment after worker death.

Run from the MeshWeaver repository root:
    python -m pytest tests/test_authenticated_failover_multiprocess.py -v -s

The test uses two independent worker processes and the real UDP message ingress.
It kills the first worker while its serialized task is executing, marks that
peer INACTIVE (the state a failure detector must report), and verifies that
TaskExecutor reassigns the same task to a second authenticated worker.
"""

from __future__ import annotations

import asyncio
import multiprocessing as mp
import os
import socket
from queue import Empty
from time import monotonic

from meshweaver import __main__ as app
from meshweaver.config import NodeConfig
from meshweaver.network.discovery import PeerDiscovery
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import decode_message
from meshweaver.network.udp import start_udp_listener
from meshweaver.node import Node
from meshweaver.security.replay import ReplayGuard
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.task import TaskStatus

HOST = "127.0.0.1"
KEY_A = "meshweaver-failover-worker-a-shared-key-32-bytes"
KEY_B = "meshweaver-failover-worker-b-shared-key-32-bytes"


def _worker_sensitive_add(left: int, right: int) -> int:
    """Keep worker A busy so the test can terminate it mid-execution."""
    import time

    if os.environ.get("MESHWEAVER_FAILOVER_TEST_NODE") == "worker-a":
        time.sleep(60.0)
    else:
        time.sleep(0.05)
    return left + right


def _reserve_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, 0))
        return int(sock.getsockname()[1])


async def _worker_async(
    node_id: str,
    worker_port: int,
    coordinator_port: int,
    signing_key: str,
    events: mp.queues.Queue,
    stop_event: mp.synchronize.Event,
) -> None:
    os.environ["MESHWEAVER_FAILOVER_TEST_NODE"] = node_id
    node = Node(node_id=node_id)
    registry = PeerRegistry()
    registry.register_peer(
        "coordinator",
        HOST,
        coordinator_port,
        status=PeerStatus.ACTIVE,
        cpu_percent=5.0,
    )
    config = NodeConfig(
        listen_host=HOST,
        listen_port=worker_port,
        trusted_serialized_peers=[("coordinator", HOST, coordinator_port)],
        peer_signing_keys={"coordinator": signing_key},
    )
    discovery = PeerDiscovery(registry)
    replay_guard = ReplayGuard()
    executor: TaskExecutor | None = None

    original_run_and_reply = app._run_and_reply_task

    async def observed_run_and_reply(
        message,
        address,
        transport,
        task_executor,
        runtime_config=None,
    ) -> None:
        events.put(("task-started", node_id, message.payload.get("task_id")))
        await original_run_and_reply(
            message,
            address,
            transport,
            task_executor,
            runtime_config,
        )

    app._run_and_reply_task = observed_run_and_reply

    def on_message(message, address, transport) -> None:
        if executor is None:
            return
        app.handle_message(
            message,
            address,
            transport,
            node,
            discovery,
            None,
            registry,
            task_executor=executor,
            config=config,
            replay_guard=replay_guard,
        )

    transport, _protocol = await start_udp_listener(
        HOST,
        worker_port,
        decoder=decode_message,
        message_handler=on_message,
    )
    executor = TaskExecutor(
        node_id,
        transport,
        registry,
        config=config,
    )
    events.put(("ready", node_id, worker_port))

    try:
        while not stop_event.is_set():
            await asyncio.sleep(0.03)
    finally:
        transport.close()
        await asyncio.sleep(0)


def _worker_entry(
    node_id: str,
    worker_port: int,
    coordinator_port: int,
    signing_key: str,
    events: mp.queues.Queue,
    stop_event: mp.synchronize.Event,
) -> None:
    try:
        asyncio.run(
            _worker_async(
                node_id,
                worker_port,
                coordinator_port,
                signing_key,
                events,
                stop_event,
            )
        )
    except BaseException as exc:
        events.put(("worker-error", node_id, f"{type(exc).__name__}: {exc}"))
        raise


async def _next_event(events: mp.queues.Queue, timeout: float):
    try:
        return await asyncio.to_thread(events.get, True, timeout)
    except Empty as exc:
        raise TimeoutError("Timed out waiting for worker-process event") from exc


def test_authenticated_serialized_task_is_reassigned_after_worker_process_death() -> (
    None
):
    async def run() -> None:
        context = mp.get_context("spawn")
        events = context.Queue()
        stop_a = context.Event()
        stop_b = context.Event()

        coordinator_port = _reserve_udp_port()
        worker_a_port = _reserve_udp_port()
        worker_b_port = _reserve_udp_port()

        coordinator_node = Node(node_id="coordinator")
        coordinator_registry = PeerRegistry()
        coordinator_registry.register_peer(
            "worker-a",
            HOST,
            worker_a_port,
            status=PeerStatus.ACTIVE,
            cpu_percent=1.0,
        )
        coordinator_registry.register_peer(
            "worker-b",
            HOST,
            worker_b_port,
            status=PeerStatus.ACTIVE,
            cpu_percent=20.0,
        )
        coordinator_config = NodeConfig(
            listen_host=HOST,
            listen_port=coordinator_port,
            trusted_serialized_peers=[
                ("worker-a", HOST, worker_a_port),
                ("worker-b", HOST, worker_b_port),
            ],
            peer_signing_keys={"worker-a": KEY_A, "worker-b": KEY_B},
            heartbeat_interval_seconds=0.2,
            heartbeat_timeout_seconds=60,
        )
        coordinator_replay_guard = ReplayGuard()
        coordinator_discovery = PeerDiscovery(coordinator_registry)
        coordinator_executor: TaskExecutor | None = None
        task_ref: dict[str, object] = {}
        completed = asyncio.Event()

        def on_coordinator_message(message, address, transport) -> None:
            if coordinator_executor is None:
                return
            app.handle_message(
                message,
                address,
                transport,
                coordinator_node,
                coordinator_discovery,
                None,
                coordinator_registry,
                task_executor=coordinator_executor,
                config=coordinator_config,
                replay_guard=coordinator_replay_guard,
            )
            task = task_ref.get("task")
            if task is not None and task.status in (
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
            ):
                completed.set()

        coordinator_transport, _protocol = await start_udp_listener(
            HOST,
            coordinator_port,
            decoder=decode_message,
            message_handler=on_coordinator_message,
        )
        coordinator_executor = TaskExecutor(
            "coordinator",
            coordinator_transport,
            coordinator_registry,
            config=coordinator_config,
        )

        worker_a = context.Process(
            target=_worker_entry,
            args=("worker-a", worker_a_port, coordinator_port, KEY_A, events, stop_a),
            name="meshweaver-failover-worker-a",
        )
        worker_b = context.Process(
            target=_worker_entry,
            args=("worker-b", worker_b_port, coordinator_port, KEY_B, events, stop_b),
            name="meshweaver-failover-worker-b",
        )

        try:
            worker_a.start()
            worker_b.start()

            ready: set[str] = set()
            ready_deadline = monotonic() + 20.0
            while ready != {"worker-a", "worker-b"}:
                remaining = ready_deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"Workers did not become ready: {ready}")
                kind, node_id, detail = await _next_event(events, remaining)
                if kind == "worker-error":
                    raise RuntimeError(f"{node_id} failed to start: {detail}")
                if kind == "ready":
                    ready.add(node_id)

            task = await coordinator_executor.submit_serialized_task(
                _worker_sensitive_add,
                19,
                23,
            )
            task_ref["task"] = task

            first_dispatch = await coordinator_executor.dispatch_next()
            assert first_dispatch is not None
            assert first_dispatch[1] == "worker-a"
            assert task.status == TaskStatus.RUNNING

            started_deadline = monotonic() + 15.0
            while True:
                remaining = started_deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("Worker A did not begin its assigned task")
                kind, node_id, detail = await _next_event(events, remaining)
                if kind == "worker-error":
                    raise RuntimeError(f"{node_id} failed: {detail}")
                if kind == "task-started" and node_id == "worker-a":
                    assert detail == task.task_id
                    break

            # Fault injection: terminate the independent worker while its task
            # is still executing. The next line represents the INACTIVE state
            # reported by the failure detector; heartbeat wiring is tested
            # separately from this deterministic task-recovery scenario.
            worker_a.terminate()
            worker_a.join(timeout=5.0)
            if worker_a.is_alive():
                worker_a.kill()
                worker_a.join(timeout=3.0)
            assert not worker_a.is_alive()

            coordinator_registry.update_peer(
                "worker-a",
                status=PeerStatus.INACTIVE,
            )
            requeued = await coordinator_executor.requeue_orphaned_tasks()
            assert requeued == [task.task_id]
            assert task.status == TaskStatus.PENDING

            retry_dispatch = await coordinator_executor.dispatch_next()
            assert retry_dispatch is not None
            assert retry_dispatch[0].task_id == task.task_id
            assert retry_dispatch[1] == "worker-b"

            await asyncio.wait_for(completed.wait(), timeout=15.0)
            assert task.status == TaskStatus.COMPLETED
            result = coordinator_executor.get_result(task.task_id)
            assert result is not None
            assert result["output"] == 42
            assert result["assignment_attempt"] == 2

            print("FAILOVER RESULT: PASS")
            print("  First worker: worker-a (terminated during execution)")
            print("  Retry worker: worker-b")
            print("  Stable task ID:", task.task_id)
            print("  Assignment attempt:", result["assignment_attempt"])
            print("  Authenticated result:", result["output"])
        finally:
            stop_a.set()
            stop_b.set()
            for process in (worker_a, worker_b):
                if process.pid is None:
                    continue
                # Let the stop event shut down a healthy worker cleanly first.
                process.join(timeout=5.0)
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5.0)
            coordinator_transport.close()
            await asyncio.sleep(0)
            events.close()
            events.join_thread()

        if worker_b.pid is not None:
            assert worker_b.exitcode == 0

    asyncio.run(run())
