"""Automatic heartbeat-driven authenticated task failover across processes.

Run from the MeshWeaver repository root:
    python -m pytest tests/test_automatic_heartbeat_failover_multiprocess.py -v -s

Two independent workers receive real UDP messages. Worker A is killed
during task execution. The coordinator's real HeartbeatManager must detect the
missing PONG, mark that worker INACTIVE, and let the normal dispatch loop
reassign the same task to the second authenticated worker. No peer status is
changed manually by the test.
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
from meshweaver.network.heartbeat import HeartbeatManager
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
    heartbeat_manager: HeartbeatManager | None = None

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
            heartbeat_manager,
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
    heartbeat_manager = HeartbeatManager(
        node_id=node_id,
        transport=transport,
        peer_registry=registry,
        interval=0.2,
        timeout=1.0,
        cpu_provider=lambda: 1.0 if node_id == "worker-a" else 20.0,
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


def test_automatic_heartbeat_detects_worker_death_and_reassigns_task() -> None:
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
        coordinator_heartbeat: HeartbeatManager | None = None
        dispatcher_task: asyncio.Task[None] | None = None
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
                coordinator_heartbeat,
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

        loop = asyncio.get_running_loop()
        heartbeat_transport = app.ThreadSafeUDPTransport(
            loop,
            coordinator_transport,
        )
        coordinator_heartbeat = HeartbeatManager(
            node_id="coordinator",
            transport=heartbeat_transport,
            peer_registry=coordinator_registry,
            interval=0.1,
            timeout=0.6,
            probe_inactive=True,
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

            # Start real heartbeat probes and wait until both workers prove
            # that they can answer the coordinator.
            coordinator_heartbeat.start()
            heartbeat_deadline = monotonic() + 10.0
            expected_workers = {"worker-a", "worker-b"}
            while not expected_workers.issubset(coordinator_heartbeat.response_times):
                if monotonic() >= heartbeat_deadline:
                    raise TimeoutError(
                        "Workers did not complete initial heartbeat checks"
                    )
                await asyncio.sleep(0.02)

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

            # Start the same dispatcher used by the real application. It
            # continuously checks orphaned tasks and dispatches pending work.
            dispatcher_task = asyncio.create_task(
                app.dispatch_tasks_loop(
                    coordinator_executor,
                    interval=0.05,
                )
            )

            # Fault injection: terminate worker A while its task is executing.
            # Do not mutate the registry or manually requeue the task.
            worker_a.terminate()
            worker_a.join(timeout=5.0)
            if worker_a.is_alive():
                worker_a.kill()
                worker_a.join(timeout=3.0)
            assert not worker_a.is_alive()

            # The heartbeat manager must detect the missing PONG itself.
            inactive_deadline = monotonic() + 8.0
            while monotonic() < inactive_deadline:
                failed_peer = coordinator_registry.get_peer("worker-a")
                if (
                    failed_peer is not None
                    and failed_peer.status == PeerStatus.INACTIVE
                ):
                    break
                await asyncio.sleep(0.02)
            else:
                raise AssertionError("Heartbeat manager did not mark worker-a INACTIVE")

            # Wait for worker B to receive the automatically retried task.
            # Wait for the actual coordinator to accept worker B's result.
            # Do not depend on multiprocessing.Queue after worker A is killed.
            completion_deadline = monotonic() + 20.0

            while monotonic() < completion_deadline:
                if task.status in (
                    TaskStatus.COMPLETED,
                    TaskStatus.FAILED,
                ):
                    break

                if not worker_b.is_alive():
                    raise AssertionError(
                        "Worker B exited before completing the recovered task"
                    )

                await asyncio.sleep(0.02)

            assert task.status == TaskStatus.COMPLETED, (
                f"Automatic failover did not complete: "
                f"status={task.status}, "
                f"assignment_attempt="
                f"{coordinator_executor._assignment_attempts.get(task.task_id)}, "
                f"assigned_peer="
                f"{coordinator_executor._assigned_peers.get(task.task_id)}"
            )

            result = coordinator_executor.get_result(task.task_id)

            assert result is not None
            assert result["output"] == 42
            assert result["assignment_attempt"] == 2

            print("AUTOMATIC HEARTBEAT FAILOVER: PASS")
            print("  First worker: worker-a (terminated during execution)")
            print("  Failure detection: HeartbeatManager marked worker-a INACTIVE")
            print("  Retry worker: worker-b (normal dispatch loop)")
            print("  Stable task ID:", task.task_id)
            print("  Assignment attempt:", result["assignment_attempt"])
            print("  Authenticated result:", result["output"])
        finally:
            if coordinator_heartbeat is not None:
                coordinator_heartbeat.stop()

            if dispatcher_task is not None:
                dispatcher_task.cancel()
                try:
                    await dispatcher_task
                except asyncio.CancelledError:
                    pass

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
