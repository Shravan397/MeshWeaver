"""Unit and two-node UDP integration tests for TaskExecutor."""

from __future__ import annotations

import asyncio
import time

from meshweaver.config import NodeConfig
from meshweaver.network.discovery import PeerDiscovery
from meshweaver.network.heartbeat import HeartbeatManager
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import (
    Message,
    MessageType,
    decode_message,
    encode_message,
)
from meshweaver.network.udp import start_udp_listener
from meshweaver.tasks.executor import TaskExecutor, execute_serialized_task
from meshweaver.tasks.serializer import (
    decode_base64,
    deserialize_result,
    encode_base64,
    generate_result_hash,
    generate_task_hash,
    serialize_result,
    serialize_task,
)
from meshweaver.tasks.task import TaskStatus


def test_default_handlers_support_demonstration_workloads() -> None:
    async def run_test() -> None:
        executor = TaskExecutor("node-1", DummyTransport(), PeerRegistry())

        factorial = await executor.execute_assigned_task(
            Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": "factorial-1",
                    "task_type": "factorial",
                    "payload": {"number": 6},
                    "assignment_attempt": 1,
                },
            )
        )
        prime = await executor.execute_assigned_task(
            Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": "prime-1",
                    "task_type": "prime",
                    "payload": {"number": 29},
                    "assignment_attempt": 1,
                },
            )
        )
        primes = await executor.execute_assigned_task(
            Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": "primes-1",
                    "task_type": "primes_up_to",
                    "payload": {"limit": 20},
                    "assignment_attempt": 1,
                },
            )
        )
        compute = await executor.execute_assigned_task(
            Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": "compute-1",
                    "task_type": "bounded_compute",
                    "payload": {"start": 1, "end": 100},
                    "assignment_attempt": 1,
                },
            )
        )
        delay = await executor.execute_assigned_task(
            Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": "delay-1",
                    "task_type": "delay",
                    "payload": {"seconds": 0.01},
                    "assignment_attempt": 1,
                },
            )
        )

        assert factorial.payload["output"] == {"factorial": 720}
        assert prime.payload["output"] == {"number": 29, "is_prime": True}
        assert primes.payload["output"]["count"] == 8
        assert primes.payload["output"]["primes"] == [2, 3, 5, 7, 11, 13, 17, 19]
        assert compute.payload["status"] == "COMPLETED"
        assert delay.payload["output"] == {"slept_seconds": 0.01}
        assert delay.payload["execution_duration_seconds"] >= 0.01

    asyncio.run(run_test())


class DummyTransport:
    """In-memory transport capturing sent UDP packets."""

    def __init__(self) -> None:
        self.sent: list[tuple[bytes, tuple[str, int]]] = []

    def sendto(self, data: bytes, addr: tuple[str, int]) -> None:
        self.sent.append((data, addr))


class FailingTransport:
    """Transport that simulates a network send failure."""

    def sendto(self, data: bytes, addr: tuple[str, int]) -> None:
        raise OSError("Simulated UDP send failure")


def test_dispatch_selects_lowest_cpu_peer_and_completes_on_result() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-busy", "127.0.0.1", 9101, status=PeerStatus.ACTIVE, cpu_percent=78.5
        )
        registry.register_peer(
            "node-idle", "127.0.0.1", 9102, status=PeerStatus.ACTIVE, cpu_percent=12.0
        )

        transport = DummyTransport()
        executor = TaskExecutor("node-coord", transport, registry)

        task = await executor.submit_task("sum", {"numbers": [10, 20, 30]})
        dispatched = await executor.dispatch_next()

        assert dispatched is not None
        dispatched_task, target_id = dispatched
        assert dispatched_task.task_id == task.task_id
        assert target_id == "node-idle"
        assert task.status == TaskStatus.RUNNING
        assert len(transport.sent) == 1

        raw_packet, dest_addr = transport.sent[0]
        assert dest_addr == ("127.0.0.1", 9102)
        assign_msg = decode_message(raw_packet)
        assert assign_msg.type == MessageType.TASK_ASSIGN
        assert assign_msg.payload["task_id"] == task.task_id
        assert assign_msg.payload["assignment_attempt"] == 1

        result_msg = Message(
            type=MessageType.TASK_RESULT,
            sender_id="node-idle",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 1,
                "status": TaskStatus.COMPLETED.value,
                "output": {"sum": 60},
            },
        )
        assert executor.handle_result_message(result_msg) is True
        assert task.status == TaskStatus.COMPLETED
        assert executor.get_result(task.task_id)["output"] == {"sum": 60}
        assert executor.get_result(task.task_id)["worker_id"] == "node-idle"

        # A duplicate result must not complete or overwrite the task again.
        assert executor.handle_result_message(result_msg) is False

    asyncio.run(run_test())


def test_dispatch_selects_worker_using_weighted_resource_score() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "worker-low-cpu-low-memory",
            "127.0.0.1",
            9101,
            status=PeerStatus.ACTIVE,
            cpu_percent=5.0,
            ram_percent=90.0,
            ram_total_mb=1000.0,
            ram_available_mb=50.0,
        )
        registry.register_peer(
            "worker-higher-cpu-more-memory",
            "127.0.0.1",
            9102,
            status=PeerStatus.ACTIVE,
            cpu_percent=25.0,
            ram_percent=10.0,
            ram_total_mb=10000.0,
            ram_available_mb=9000.0,
        )
        executor = TaskExecutor("node-coord", DummyTransport(), registry)
        task = await executor.submit_task("echo", {"message": "weighted"})

        dispatched = await executor.dispatch_next()

        assert dispatched is not None
        assert dispatched[0] is task
        assert dispatched[1] == "worker-higher-cpu-more-memory"
        decision = executor.scheduler_decisions[0]
        assert decision["selected_worker_id"] == dispatched[1]
        assert decision["selected_score"] is not None
        scores = {score["node_id"]: score for score in decision["worker_scores"]}
        assert (
            scores["worker-low-cpu-low-memory"]["memory_availability_component"]
            > scores["worker-higher-cpu-more-memory"]["memory_availability_component"]
        )

    asyncio.run(run_test())


def test_dispatch_accounts_for_worker_reported_active_tasks() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "worker-low-cpu-busy",
            "127.0.0.1",
            9101,
            status=PeerStatus.ACTIVE,
            cpu_percent=5.0,
            active_tasks=3,
        )
        registry.register_peer(
            "worker-higher-cpu-idle",
            "127.0.0.1",
            9102,
            status=PeerStatus.ACTIVE,
            cpu_percent=25.0,
            active_tasks=0,
        )
        executor = TaskExecutor("node-coord", DummyTransport(), registry)
        task = await executor.submit_task("echo", {"message": "load"})

        dispatched = await executor.dispatch_next()

        assert dispatched is not None
        assert dispatched[0] is task
        assert dispatched[1] == "worker-higher-cpu-idle"

    asyncio.run(run_test())


def test_worker_rejects_assignment_when_concurrency_limit_is_reached() -> None:
    async def run_test() -> None:
        executor = TaskExecutor(
            "node-worker",
            DummyTransport(),
            PeerRegistry(),
            config=NodeConfig(max_concurrent_tasks=1),
        )

        def assignment(task_id: str) -> Message:
            return Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": task_id,
                    "task_type": "delay",
                    "payload": {"seconds": 0.2},
                    "assignment_attempt": 1,
                },
            )

        first_execution = asyncio.create_task(
            executor.execute_assigned_task(assignment("task-running"))
        )
        for _ in range(20):
            if executor.active_task_count == 1:
                break
            await asyncio.sleep(0.005)

        assert executor.active_task_count == 1
        rejected = await executor.execute_assigned_task(assignment("task-over-limit"))

        assert rejected.payload["status"] == TaskStatus.FAILED.value
        assert rejected.payload["error_code"] == "WORKER_AT_CAPACITY"
        assert executor.active_task_count == 1

        serialized_rejected = await executor.execute_assigned_task(
            Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": "serialized-over-limit",
                    "task_type": "__serialized__",
                    "payload": {},
                    "assignment_attempt": 1,
                },
            )
        )
        serialized_result = decode_base64(
            serialized_rejected.payload["serialized_result"]
        )
        assert serialized_rejected.payload["error_code"] == "WORKER_AT_CAPACITY"
        assert serialized_rejected.payload["result_hash"] == generate_result_hash(
            serialized_result
        )
        assert (
            deserialize_result(serialized_result)["status"] == TaskStatus.FAILED.value
        )

        completed = await first_execution
        assert completed.payload["status"] == TaskStatus.COMPLETED.value
        assert executor.active_task_count == 0

    asyncio.run(run_test())


def test_worker_keeps_capacity_reserved_after_execution_cancellation() -> None:
    async def run_test() -> None:
        executor = TaskExecutor(
            "node-worker",
            DummyTransport(),
            PeerRegistry(),
            config=NodeConfig(max_concurrent_tasks=1),
        )
        running = asyncio.create_task(
            executor.execute_assigned_task(
                Message(
                    type=MessageType.TASK_ASSIGN,
                    sender_id="node-coord",
                    payload={
                        "task_id": "cancelled-caller",
                        "task_type": "delay",
                        "payload": {"seconds": 0.2},
                        "assignment_attempt": 1,
                    },
                )
            )
        )
        for _ in range(20):
            if executor.active_task_count == 1:
                break
            await asyncio.sleep(0.005)
        assert executor.active_task_count == 1

        running.cancel()
        try:
            await running
        except asyncio.CancelledError:
            pass
        else:
            raise AssertionError("Execution coroutine should propagate cancellation")

        assert executor.active_task_count == 1
        rejected = await executor.execute_assigned_task(
            Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload={
                    "task_id": "still-over-limit",
                    "task_type": "delay",
                    "payload": {"seconds": 0.01},
                    "assignment_attempt": 1,
                },
            )
        )
        assert rejected.payload["error_code"] == "WORKER_AT_CAPACITY"
        await asyncio.sleep(0.25)
        assert executor.active_task_count == 0

    asyncio.run(run_test())


def test_worker_keeps_capacity_reserved_until_timed_out_thread_exits() -> None:
    async def run_test() -> None:
        executor = TaskExecutor(
            "node-worker",
            DummyTransport(),
            PeerRegistry(),
            config=NodeConfig(max_concurrent_tasks=1),
        )

        def assignment(task_id: str, timeout: float | None = None) -> Message:
            payload = {
                "task_id": task_id,
                "task_type": "delay",
                "payload": {"seconds": 0.2},
                "assignment_attempt": 1,
            }
            if timeout is not None:
                payload["timeout_seconds"] = timeout
            return Message(
                type=MessageType.TASK_ASSIGN,
                sender_id="node-coord",
                payload=payload,
            )

        timed_out = await executor.execute_assigned_task(
            assignment("timed-out-task", timeout=0.02)
        )
        assert timed_out.payload["status"] == TaskStatus.FAILED.value
        assert executor.active_task_count == 1

        rejected = await executor.execute_assigned_task(assignment("task-over-limit"))
        assert rejected.payload["error_code"] == "WORKER_AT_CAPACITY"
        assert executor.active_task_count == 1

        await asyncio.sleep(0.25)
        assert executor.active_task_count == 0

    asyncio.run(run_test())


def test_cancel_task_does_not_claim_to_cancel_an_assigned_task() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker",
            "127.0.0.1",
            9103,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
        )
        executor = TaskExecutor("node-coord", DummyTransport(), registry)
        task = await executor.submit_task("echo", {"message": "remote"})
        dispatched = await executor.dispatch_next()
        assert dispatched is not None

        assert executor.cancel_task(task.task_id) is False
        assert task.status == TaskStatus.RUNNING

        result = Message(
            type=MessageType.TASK_RESULT,
            sender_id="node-worker",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 1,
                "status": TaskStatus.COMPLETED.value,
                "output": {"message": "remote"},
            },
        )
        assert executor.handle_result_message(result) is True
        assert task.status == TaskStatus.COMPLETED

    asyncio.run(run_test())


def test_requeue_orphaned_tasks_preserves_id_and_is_idempotent() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker", "127.0.0.1", 9103, status=PeerStatus.ACTIVE, cpu_percent=15.0
        )
        transport = DummyTransport()
        executor = TaskExecutor("node-coord", transport, registry)

        original = await executor.submit_task("echo", {"msg": "hello"})
        await executor.dispatch_next()
        assert original.status == TaskStatus.RUNNING

        registry.update_peer("node-worker", status=PeerStatus.INACTIVE)
        requeued_ids = await executor.requeue_orphaned_tasks()

        assert requeued_ids == [original.task_id]
        assert original.status == TaskStatus.PENDING
        assert executor.task_queue.size() == 1

        retry_task = executor.task_queue.get_task(original.task_id)
        assert retry_task is original
        assert retry_task.task_id == original.task_id
        assert retry_task.payload == {"msg": "hello"}

        # Calling recovery again must not add the same task twice.
        assert await executor.requeue_orphaned_tasks() == []
        assert executor.task_queue.size() == 1

    asyncio.run(run_test())


def test_dispatch_load_balances_concurrent_tasks_across_workers() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        for node_id, port in (
            ("node-a", 9115),
            ("node-b", 9116),
            ("node-c", 9117),
        ):
            registry.register_peer(
                node_id,
                "127.0.0.1",
                port,
                status=PeerStatus.ACTIVE,
                cpu_percent=10.0,
            )

        executor = TaskExecutor("node-coord", DummyTransport(), registry)
        tasks = [
            await executor.submit_task("sum", {"numbers": [value]})
            for value in (1, 2, 3)
        ]

        assigned_workers = []
        for task in tasks:
            dispatched = await executor.dispatch_next()
            assert dispatched is not None
            assert dispatched[0] is task
            assigned_workers.append(dispatched[1])

        assert len(set(assigned_workers)) == 3

    asyncio.run(run_test())


def test_assignment_timeout_retries_on_another_worker_and_rejects_late_result() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-a",
            "127.0.0.1",
            9118,
            status=PeerStatus.ACTIVE,
            cpu_percent=1.0,
        )
        registry.register_peer(
            "node-b",
            "127.0.0.1",
            9119,
            status=PeerStatus.ACTIVE,
            cpu_percent=20.0,
        )
        executor = TaskExecutor(
            "node-coord",
            DummyTransport(),
            registry,
            config=NodeConfig(task_result_timeout_seconds=0.01),
        )

        task = await executor.submit_task("sum", {"numbers": [10, 20, 30]})
        first_dispatch = await executor.dispatch_next()
        assert first_dispatch is not None
        assert first_dispatch[1] == "node-a"

        await asyncio.sleep(0.02)
        assert await executor.requeue_orphaned_tasks() == [task.task_id]

        second_dispatch = await executor.dispatch_next()
        assert second_dispatch is not None
        assert second_dispatch[1] == "node-b"

        late_result = Message(
            type=MessageType.TASK_RESULT,
            sender_id="node-a",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 1,
                "status": TaskStatus.COMPLETED.value,
                "output": {"sum": 60},
            },
        )
        assert executor.handle_result_message(late_result) is False
        assert task.status == TaskStatus.RUNNING

    asyncio.run(run_test())


def test_dispatch_send_failure_restores_task_to_pending_queue() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker", "127.0.0.1", 9104, status=PeerStatus.ACTIVE, cpu_percent=10.0
        )
        task_executor = TaskExecutor("node-coord", FailingTransport(), registry)

        task = await task_executor.submit_task("echo", {"msg": "retry me"})

        dispatched = await task_executor.dispatch_next()

        assert dispatched is None
        assert task.status == TaskStatus.PENDING
        assert task_executor.task_queue.get_task(task.task_id) is task
        assert task_executor.task_queue.size() == 1

        # A later dispatch should be able to retry the same task.
        working_transport = DummyTransport()
        task_executor.transport = working_transport

        dispatched = await task_executor.dispatch_next()
        assert dispatched is not None
        assert dispatched[0] is task
        assert task.status == TaskStatus.RUNNING
        assert task_executor.task_queue.size() == 0

        assign_msg = decode_message(working_transport.sent[0][0])
        assert assign_msg.payload["task_id"] == task.task_id
        # The failed first send consumes attempt 1; this is attempt 2.
        assert assign_msg.payload["assignment_attempt"] == 2

    asyncio.run(run_test())


def test_rejects_result_from_wrong_peer() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker", "127.0.0.1", 9105, status=PeerStatus.ACTIVE, cpu_percent=10.0
        )
        transport = DummyTransport()
        executor = TaskExecutor("node-coord", transport, registry)

        task = await executor.submit_task("echo", {"msg": "check sender"})
        await executor.dispatch_next()

        wrong_result = Message(
            type=MessageType.TASK_RESULT,
            sender_id="node-imposter",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 1,
                "status": TaskStatus.COMPLETED.value,
                "output": {"echo": {"msg": "check sender"}},
            },
        )

        assert executor.handle_result_message(wrong_result) is False
        assert task.status == TaskStatus.RUNNING
        assert executor.get_result(task.task_id) is None

    asyncio.run(run_test())


def test_rejects_invalid_worker_execution_duration() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker",
            "127.0.0.1",
            9120,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
        )
        executor = TaskExecutor("node-coord", DummyTransport(), registry)
        task = await executor.submit_task("sum", {"numbers": [1, 2]})
        await executor.dispatch_next()

        invalid_result = Message(
            type=MessageType.TASK_RESULT,
            sender_id="node-worker",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 1,
                "status": TaskStatus.COMPLETED.value,
                "output": {"sum": 3},
                "execution_duration_seconds": -1,
            },
        )

        assert executor.handle_result_message(invalid_result) is False
        assert task.status == TaskStatus.RUNNING

    asyncio.run(run_test())


def test_rejects_late_result_from_previous_assignment() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker-a",
            "127.0.0.1",
            9106,
            status=PeerStatus.ACTIVE,
            cpu_percent=5.0,
        )
        transport = DummyTransport()
        executor = TaskExecutor("node-coord", transport, registry)

        task = await executor.submit_task("echo", {"msg": "recover"})
        first_dispatch = await executor.dispatch_next()

        assert first_dispatch is not None
        assert first_dispatch[1] == "node-worker-a"

        registry.update_peer("node-worker-a", status=PeerStatus.INACTIVE)
        registry.register_peer(
            "node-worker-b",
            "127.0.0.1",
            9107,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
        )

        recovered_ids = await executor.requeue_orphaned_tasks()
        assert recovered_ids == [task.task_id]

        second_dispatch = await executor.dispatch_next()
        assert second_dispatch is not None
        assert second_dispatch[0] is task
        assert second_dispatch[1] == "node-worker-b"

        late_result = Message(
            type=MessageType.TASK_RESULT,
            sender_id="node-worker-a",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 1,
                "status": TaskStatus.COMPLETED.value,
                "output": {"old": True},
            },
        )

        assert executor.handle_result_message(late_result) is False
        assert task.status == TaskStatus.RUNNING
        assert executor.get_result(task.task_id) is None

        valid_result = Message(
            type=MessageType.TASK_RESULT,
            sender_id="node-worker-b",
            payload={
                "task_id": task.task_id,
                "assignment_attempt": 2,
                "status": TaskStatus.COMPLETED.value,
                "output": {"recovered": True},
            },
        )

        assert executor.handle_result_message(valid_result) is True
        assert task.status == TaskStatus.COMPLETED
        assert executor.get_result(task.task_id)["output"] == {"recovered": True}

    asyncio.run(run_test())


def test_execute_assigned_task_handles_errors_and_async_handlers() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        executor = TaskExecutor("node-worker", DummyTransport(), registry)

        async def async_double(payload: dict) -> dict:
            await asyncio.sleep(0)
            return {"doubled": payload["value"] * 2}

        executor.register_handler("double", async_double)

        ok_msg = Message(
            type=MessageType.TASK_ASSIGN,
            sender_id="node-coord",
            payload={
                "task_id": "t-1",
                "task_type": "double",
                "payload": {"value": 21},
                "assignment_attempt": 1,
            },
        )
        ok_reply = await executor.execute_assigned_task(ok_msg)
        assert ok_reply.type == MessageType.TASK_RESULT
        assert ok_reply.payload["status"] == TaskStatus.COMPLETED.value
        assert ok_reply.payload["output"] == {"doubled": 42}
        assert ok_reply.payload["assignment_attempt"] == 1

        bad_msg = Message(
            type=MessageType.TASK_ASSIGN,
            sender_id="node-coord",
            payload={
                "task_id": "t-2",
                "task_type": "unknown_op",
                "payload": {},
                "assignment_attempt": 1,
            },
        )
        bad_reply = await executor.execute_assigned_task(bad_msg)
        assert bad_reply.payload["status"] == TaskStatus.FAILED.value
        assert "Unsupported task_type" in bad_reply.payload["error"]
        assert bad_reply.payload["assignment_attempt"] == 1

    asyncio.run(run_test())


def test_serialized_sync_callable_does_not_block_event_loop() -> None:
    async def run_test() -> None:
        def slow_task() -> int:
            time.sleep(0.25)
            return 42

        serialized_data = serialize_task(slow_task)
        task = asyncio.create_task(
            execute_serialized_task(
                serialized_data,
                generate_task_hash(serialized_data),
            )
        )

        loop = asyncio.get_running_loop()
        started = loop.time()
        await asyncio.sleep(0.01)

        assert loop.time() - started < 0.1
        result = deserialize_result(await task)
        assert result == {"status": TaskStatus.COMPLETED.value, "result": 42}

    asyncio.run(run_test())


def test_two_nodes_exchange_heartbeat_cpu_and_execute_task_over_udp() -> None:
    async def run_test() -> None:
        reg_a = PeerRegistry()
        reg_b = PeerRegistry()
        disc_a = PeerDiscovery(reg_a)
        disc_b = PeerDiscovery(reg_b)

        exec_a: TaskExecutor | None = None
        exec_b: TaskExecutor | None = None
        hb_a: HeartbeatManager | None = None
        hb_b: HeartbeatManager | None = None
        completed_event = asyncio.Event()

        def handler_a(
            msg: Message, addr: tuple[str, int], transport: asyncio.DatagramTransport
        ) -> None:
            if msg.type in (MessageType.PING, MessageType.PONG):
                disc_a.handle_discovery_message(msg, addr)
            if msg.type == MessageType.PONG and hb_a is not None:
                hb_a.handle_message(msg)
            elif msg.type == MessageType.TASK_RESULT and exec_a is not None:
                if exec_a.handle_result_message(msg):
                    completed_event.set()

        def handler_b(
            msg: Message, addr: tuple[str, int], transport: asyncio.DatagramTransport
        ) -> None:
            if msg.type in (MessageType.PING, MessageType.PONG):
                disc_b.handle_discovery_message(msg, addr)
            if msg.type == MessageType.PING and hb_b is not None:
                pong = hb_b.build_pong(msg)
                transport.sendto(encode_message(pong), addr)
            elif msg.type == MessageType.TASK_ASSIGN and exec_b is not None:

                async def _work() -> None:
                    reply = await exec_b.execute_assigned_task(msg)
                    transport.sendto(encode_message(reply), addr)

                asyncio.create_task(_work())

        trans_a, _ = await start_udp_listener(
            "127.0.0.1", 0, decoder=decode_message, message_handler=handler_a
        )
        trans_b, _ = await start_udp_listener(
            "127.0.0.1", 0, decoder=decode_message, message_handler=handler_b
        )

        try:
            addr_b = trans_b.get_extra_info("sockname")
            hb_a = HeartbeatManager("node-a", trans_a, reg_a, interval=1.0, timeout=5.0)
            hb_b = HeartbeatManager(
                "node-b",
                trans_b,
                reg_b,
                interval=1.0,
                timeout=5.0,
                cpu_provider=lambda: 18.5,
            )
            exec_a = TaskExecutor("node-a", trans_a, reg_a)
            exec_b = TaskExecutor("node-b", trans_b, reg_b)

            reg_a.register_peer(
                "node-b", addr_b[0], addr_b[1], status=PeerStatus.ACTIVE
            )
            hb_a.send_heartbeat("node-b")
            await asyncio.sleep(0.05)

            peer_b = reg_a.get_peer("node-b")
            assert peer_b is not None
            assert peer_b.cpu_percent == 18.5

            task = await exec_a.submit_task("sha256", {"text": "meshweaver"})
            dispatched = await exec_a.dispatch_next()
            assert dispatched is not None

            await asyncio.wait_for(completed_event.wait(), timeout=2.0)
            assert task.status == TaskStatus.COMPLETED
            result = exec_a.get_result(task.task_id)
            assert result is not None
            assert len(result["output"]["sha256"]) == 64
        finally:
            trans_a.close()
            trans_b.close()
            await asyncio.sleep(0)

    asyncio.run(run_test())


def test_dispatch_uses_configured_heartbeat_timeout() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker",
            "127.0.0.1",
            9105,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
            last_seen=time.time() - 20,
        )

        transport = DummyTransport()
        config = NodeConfig(heartbeat_timeout_seconds=30)
        executor = TaskExecutor(
            "node-coord",
            transport,
            registry,
            config=config,
        )

        task = await executor.submit_task("echo", {"msg": "hello"})
        dispatched = await executor.dispatch_next()

        assert dispatched is not None
        assert dispatched[0] is task
        assert dispatched[1] == "node-worker"
        assert task.status == TaskStatus.RUNNING

    asyncio.run(run_test())


def test_execute_assigned_task_rejects_invalid_payload() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        executor = TaskExecutor("node-worker", DummyTransport(), registry)

        message = Message(
            type=MessageType.TASK_ASSIGN,
            sender_id="node-coord",
            payload={
                "task_id": "invalid-1",
                "task_type": "echo",
                "payload": "not-a-dictionary",
                "assignment_attempt": 1,
            },
        )

        reply = await executor.execute_assigned_task(message)

        assert reply.type == MessageType.TASK_RESULT
        assert reply.payload["status"] == TaskStatus.FAILED.value
        assert "payload" in reply.payload["error"].lower()

    asyncio.run(run_test())


def test_serialized_task_assignment_and_result_flow() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker",
            "127.0.0.1",
            9110,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
        )

        coordinator_transport = DummyTransport()
        coordinator = TaskExecutor(
            "node-coord",
            coordinator_transport,
            registry,
            config=NodeConfig(
                peer_signing_keys={
                    "node-worker": "meshweaver-executor-test-shared-key-32-bytes"
                }
            ),
        )
        worker = TaskExecutor(
            "node-worker",
            DummyTransport(),
            PeerRegistry(),
        )

        def add_numbers(a: int, b: int) -> int:
            return a + b

        # Step 1: Submit a serialized task.
        task = await coordinator.submit_serialized_task(add_numbers, 20, 22)

        assert task.status == TaskStatus.PENDING
        assert task.task_type == "__serialized__"

        # Step 2: Dispatch the task to the worker.
        dispatched = await coordinator.dispatch_next()

        assert dispatched is not None
        assert dispatched[0] is task
        assert dispatched[1] == "node-worker"

        assign_message = decode_message(coordinator_transport.sent[0][0])

        assert assign_message.type == MessageType.TASK_ASSIGN
        assert assign_message.payload["task_id"] == task.task_id

        # Step 3: Worker executes the serialized task.
        result_message = await worker.execute_assigned_task(assign_message)

        assert result_message.type == MessageType.TASK_RESULT
        assert result_message.payload["status"] == (TaskStatus.COMPLETED.value)
        assert "serialized_result" in result_message.payload
        assert "result_hash" in result_message.payload

        # Step 4: Coordinator verifies and accepts the result.
        assert coordinator.handle_result_message(result_message) is True

        assert task.status == TaskStatus.COMPLETED

        stored_result = coordinator.get_result(task.task_id)
        assert stored_result is not None
        assert stored_result["output"] == 42

    asyncio.run(run_test())


def test_serialized_task_propagates_remote_exception_to_coordinator() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker",
            "127.0.0.1",
            9111,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
        )

        coordinator = TaskExecutor(
            "node-coord",
            DummyTransport(),
            registry,
            config=NodeConfig(
                peer_signing_keys={
                    "node-worker": "meshweaver-executor-test-shared-key-32-bytes"
                }
            ),
        )
        worker = TaskExecutor("node-worker", DummyTransport(), PeerRegistry())

        def failing_task() -> None:
            raise ValueError("Remote calculation failed")

        task = await coordinator.submit_serialized_task(failing_task)

        dispatched = await coordinator.dispatch_next()
        assert dispatched is not None

        assign_message = decode_message(coordinator.transport.sent[0][0])

        result_message = await worker.execute_assigned_task(assign_message)

        assert result_message.payload["status"] == TaskStatus.FAILED.value
        assert result_message.payload["error"] == "Remote calculation failed"

        assert coordinator.handle_result_message(result_message) is True

        stored_result = coordinator.get_result(task.task_id)

        assert stored_result is not None
        assert stored_result["status"] == TaskStatus.FAILED.value
        assert stored_result["error"] == "Remote calculation failed"
        assert task.status == TaskStatus.FAILED

    asyncio.run(run_test())


def test_serialized_task_rejects_invalid_result_hash() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker",
            "127.0.0.1",
            9112,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
        )

        coordinator_transport = DummyTransport()
        coordinator = TaskExecutor(
            "node-coord",
            coordinator_transport,
            registry,
            config=NodeConfig(
                peer_signing_keys={
                    "node-worker": "meshweaver-executor-test-shared-key-32-bytes"
                }
            ),
        )
        worker = TaskExecutor(
            "node-worker",
            DummyTransport(),
            PeerRegistry(),
        )

        async def add_numbers(a: int, b: int) -> int:
            return a + b

        task = await coordinator.submit_serialized_task(add_numbers, 10, 20)
        await coordinator.dispatch_next()

        assign_message = decode_message(coordinator_transport.sent[0][0])
        result_message = await worker.execute_assigned_task(assign_message)

        result_message.payload["result_hash"] = "invalid-hash"

        assert coordinator.handle_result_message(result_message) is False
        assert task.status == TaskStatus.RUNNING

    asyncio.run(run_test())


def test_serialized_task_rejects_malformed_result_structure() -> None:
    async def run_test() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "node-worker",
            "127.0.0.1",
            9113,
            status=PeerStatus.ACTIVE,
            cpu_percent=10.0,
        )

        coordinator_transport = DummyTransport()
        coordinator = TaskExecutor(
            "node-coord",
            coordinator_transport,
            registry,
            config=NodeConfig(
                peer_signing_keys={
                    "node-worker": "meshweaver-executor-test-shared-key-32-bytes"
                }
            ),
        )
        worker = TaskExecutor(
            "node-worker",
            DummyTransport(),
            PeerRegistry(),
        )

        async def add_numbers(a: int, b: int) -> int:
            return a + b

        task = await coordinator.submit_serialized_task(add_numbers, 10, 20)
        await coordinator.dispatch_next()

        assign_message = decode_message(coordinator_transport.sent[0][0])
        result_message = await worker.execute_assigned_task(assign_message)

        # Replace the valid serialized result with a serialized list.
        malformed_result = serialize_result(["not", "a", "result", "dict"])
        result_message.payload["serialized_result"] = encode_base64(malformed_result)
        result_message.payload["result_hash"] = generate_result_hash(malformed_result)

        assert coordinator.handle_result_message(result_message) is False
        assert task.status == TaskStatus.RUNNING

    asyncio.run(run_test())
