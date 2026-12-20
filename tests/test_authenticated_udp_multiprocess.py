"""Cross-process UDP integration test for authenticated serialized tasks."""

from __future__ import annotations

import asyncio
import multiprocessing as mp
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

SHARED_KEY = "meshweaver-cross-process-udp-key-at-least-32-bytes"
HOST = "127.0.0.1"


def _add_for_multiprocess_test(left: int, right: int) -> int:
    return left + right


def _reserve_udp_port() -> int:
    """Ask the OS for an available UDP port, then release it for the child."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, 0))
        return int(sock.getsockname()[1])


async def _worker_process_async(
    worker_port: int,
    coordinator_port: int,
    output_queue: mp.queues.Queue,
    stop_event: mp.synchronize.Event,
) -> None:
    node = Node(node_id="worker-process")
    registry = PeerRegistry()
    registry.register_peer(
        "coordinator-process",
        HOST,
        coordinator_port,
        status=PeerStatus.ACTIVE,
        cpu_percent=10.0,
    )
    config = NodeConfig(
        listen_host=HOST,
        listen_port=worker_port,
        trusted_serialized_peers=[("coordinator-process", HOST, coordinator_port)],
        peer_signing_keys={"coordinator-process": SHARED_KEY},
    )
    discovery = PeerDiscovery(registry)
    executor: TaskExecutor | None = None
    replay_guard = ReplayGuard()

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
        node.node_id,
        transport,
        registry,
        config=config,
    )
    output_queue.put(("worker-ready", worker_port))

    try:
        while not stop_event.is_set():
            await asyncio.sleep(0.05)
    finally:
        transport.close()
        await asyncio.sleep(0)


def _worker_process_entry(
    worker_port: int,
    coordinator_port: int,
    output_queue: mp.queues.Queue,
    stop_event: mp.synchronize.Event,
) -> None:
    try:
        asyncio.run(
            _worker_process_async(
                worker_port,
                coordinator_port,
                output_queue,
                stop_event,
            )
        )
    except BaseException as exc:
        output_queue.put(("worker-error", f"{type(exc).__name__}: {exc}"))
        raise


async def _coordinator_process_async(
    coordinator_port: int,
    worker_port: int,
    output_queue: mp.queues.Queue,
    worker_ready_event: mp.synchronize.Event,
) -> None:
    node = Node(node_id="coordinator-process")
    registry = PeerRegistry()
    registry.register_peer(
        "worker-process",
        HOST,
        worker_port,
        status=PeerStatus.ACTIVE,
        cpu_percent=5.0,
    )
    config = NodeConfig(
        listen_host=HOST,
        listen_port=coordinator_port,
        trusted_serialized_peers=[("worker-process", HOST, worker_port)],
        peer_signing_keys={"worker-process": SHARED_KEY},
    )
    discovery = PeerDiscovery(registry)
    replay_guard = ReplayGuard()
    executor: TaskExecutor | None = None
    completion = asyncio.Event()
    task_ref: dict[str, object] = {}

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
        task = task_ref.get("task")
        if task is not None and task.status in (
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
        ):
            completion.set()

    transport, _protocol = await start_udp_listener(
        HOST,
        coordinator_port,
        decoder=decode_message,
        message_handler=on_message,
    )
    executor = TaskExecutor(
        node.node_id,
        transport,
        registry,
        config=config,
    )
    output_queue.put(("coordinator-ready", coordinator_port))

    try:
        deadline = monotonic() + 10.0
        while not worker_ready_event.is_set():
            if monotonic() >= deadline:
                raise TimeoutError("Worker process did not become ready")
            await asyncio.sleep(0.02)

        task = await executor.submit_serialized_task(
            _add_for_multiprocess_test,
            19,
            23,
        )
        task_ref["task"] = task
        dispatched = await executor.dispatch_next()
        if dispatched is None or dispatched[1] != "worker-process":
            raise RuntimeError("Coordinator could not dispatch to worker process")

        await asyncio.wait_for(completion.wait(), timeout=10.0)
        if task.status != TaskStatus.COMPLETED:
            raise AssertionError(
                f"Remote task did not complete: {executor.get_result(task.task_id)}"
            )

        result = executor.get_result(task.task_id)
        if result is None or result.get("output") != 42:
            raise AssertionError(f"Unexpected remote result: {result!r}")

        output_queue.put(("result", result["output"]))
    finally:
        transport.close()
        await asyncio.sleep(0)


def _coordinator_process_entry(
    coordinator_port: int,
    worker_port: int,
    output_queue: mp.queues.Queue,
    worker_ready_event: mp.synchronize.Event,
) -> None:
    try:
        asyncio.run(
            _coordinator_process_async(
                coordinator_port,
                worker_port,
                output_queue,
                worker_ready_event,
            )
        )
    except BaseException as exc:
        output_queue.put(("coordinator-error", f"{type(exc).__name__}: {exc}"))
        raise


def test_authenticated_serialized_task_between_independent_processes() -> None:
    """A separate worker process executes a signed task and returns a signed result."""
    context = mp.get_context("spawn")
    output_queue = context.Queue()
    stop_event = context.Event()
    worker_ready_event = context.Event()
    worker_port = _reserve_udp_port()
    coordinator_port = _reserve_udp_port()

    worker = context.Process(
        target=_worker_process_entry,
        args=(worker_port, coordinator_port, output_queue, stop_event),
        name="meshweaver-worker-process-test",
    )
    coordinator = context.Process(
        target=_coordinator_process_entry,
        args=(coordinator_port, worker_port, output_queue, worker_ready_event),
        name="meshweaver-coordinator-process-test",
    )

    try:
        worker.start()
        coordinator.start()

        ready: set[str] = set()
        result_value: int | None = None
        deadline = monotonic() + 20.0

        while ready != {"worker-ready", "coordinator-ready"}:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Child processes did not become ready: {ready}")
            try:
                kind, payload = output_queue.get(timeout=remaining)
            except Empty as exc:
                raise TimeoutError(
                    "Timed out waiting for child process readiness"
                ) from exc

            if kind == "worker-ready":
                ready.add(kind)
                worker_ready_event.set()
            elif kind == "coordinator-ready":
                ready.add(kind)
            elif kind.endswith("-error"):
                raise AssertionError(f"{kind}: {payload}")
            elif kind == "result":
                result_value = payload

        if result_value is None:
            remaining = deadline - monotonic()
            try:
                kind, payload = output_queue.get(timeout=max(remaining, 0.1))
            except Empty as exc:
                raise TimeoutError("Coordinator did not report a task result") from exc
            if kind.endswith("-error"):
                raise AssertionError(f"{kind}: {payload}")
            assert kind == "result", f"Unexpected child process message: {kind}"
            result_value = payload

        assert result_value == 42
    finally:
        stop_event.set()
        for process in (coordinator, worker):
            if process.pid is not None:
                process.join(timeout=5.0)
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=2.0)
        output_queue.close()
        output_queue.join_thread()

    assert coordinator.exitcode == 0
    assert worker.exitcode == 0
