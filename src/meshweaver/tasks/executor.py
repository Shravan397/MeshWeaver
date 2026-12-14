"""Distributed task dispatcher and worker execution for MeshWeaver."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import logging
import time
from collections import Counter
from collections.abc import Awaitable, Callable
from math import isfinite
from typing import Any

from meshweaver.config import NodeConfig
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType, encode_message
from meshweaver.network.tcp import MeshWeaverTCPClient
from meshweaver.security.signatures import sign_message
from meshweaver.tasks.queue import TaskQueue
from meshweaver.tasks.scheduler import select_best_peer_for_task
from meshweaver.tasks.serializer import (
    decode_base64,
    deserialize_result,
    deserialize_task,
    encode_base64,
    generate_result_hash,
    generate_task_hash,
    serialize_result,
    serialize_task,
    verify_result_hash,
    verify_task_hash,
)
from meshweaver.tasks.task import Task, TaskStatus

TaskHandler = Callable[[dict[str, Any]], Any | Awaitable[Any]]

SERIALIZED_TASK_TYPE = "__serialized__"
logger = logging.getLogger(__name__)


async def execute_serialized_task(
    serialized_data: bytes,
    expected_hash: str,
) -> bytes:
    """Verify, deserialize, execute a task, and serialize its result."""
    if not verify_task_hash(serialized_data, expected_hash):
        raise ValueError("Task hash verification failed")

    function, args, kwargs = deserialize_task(serialized_data)

    try:
        outcome = await asyncio.to_thread(function, *args, **kwargs)

        if inspect.isawaitable(outcome):
            outcome = await outcome

        result = {
            "status": TaskStatus.COMPLETED.value,
            "result": outcome,
        }
    except Exception as exc:
        logger.exception("Serialized task execution failed")
        result = {
            "status": TaskStatus.FAILED.value,
            "error": str(exc),
        }

    return serialize_result(result)


def default_task_handlers() -> dict[str, TaskHandler]:
    """Return built-in task handlers supported by MeshWeaver workers."""

    def handle_echo(payload: dict[str, Any]) -> dict[str, Any]:
        return {"echo": payload}

    def handle_sum(payload: dict[str, Any]) -> dict[str, Any]:
        numbers = payload.get("numbers", [])
        if not isinstance(numbers, list) or not all(
            isinstance(number, (int, float)) and not isinstance(number, bool)
            for number in numbers
        ):
            raise ValueError("'numbers' must be a list of numbers")
        return {"sum": sum(numbers)}

    def handle_sha256(payload: dict[str, Any]) -> dict[str, Any]:
        text = payload.get("text")
        if not isinstance(text, str):
            raise ValueError("'text' must be a string")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return {"sha256": digest}

    def handle_factorial(payload: dict[str, Any]) -> dict[str, Any]:
        number = payload.get("number")
        if not isinstance(number, int) or isinstance(number, bool) or number < 0:
            raise ValueError("'number' must be a non-negative integer")
        if number > 10000:
            raise ValueError("'number' must not exceed 10000")

        outcome = 1
        for value in range(2, number + 1):
            outcome *= value
        return {"factorial": outcome}

    def handle_prime(payload: dict[str, Any]) -> dict[str, Any]:
        number = payload.get("number")
        if not isinstance(number, int) or isinstance(number, bool) or number < 2:
            raise ValueError("'number' must be an integer of at least 2")

        if number == 2:
            return {"number": number, "is_prime": True}
        if number % 2 == 0:
            return {"number": number, "is_prime": False}

        divisor = 3
        while divisor * divisor <= number:
            if number % divisor == 0:
                return {"number": number, "is_prime": False}
            divisor += 2
        return {"number": number, "is_prime": True}

    def handle_transform(payload: dict[str, Any]) -> dict[str, Any]:
        text = payload.get("text")
        mode = payload.get("mode", "upper")
        if not isinstance(text, str):
            raise ValueError("'text' must be a string")
        if mode == "upper":
            output = text.upper()
        elif mode == "lower":
            output = text.lower()
        else:
            raise ValueError("'mode' must be 'upper' or 'lower'")
        return {"transformed": output}

    def handle_primes_up_to(payload: dict[str, Any]) -> dict[str, Any]:
        limit = payload.get("limit")
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 2
            or limit > 100000
        ):
            raise ValueError("'limit' must be an integer from 2 to 100000")

        sieve = bytearray(b"\x01") * (limit + 1)
        sieve[:2] = b"\x00\x00"
        for divisor in range(2, int(limit**0.5) + 1):
            if sieve[divisor]:
                start = divisor * divisor
                sieve[start : limit + 1 : divisor] = b"\x00" * (
                    ((limit - start) // divisor) + 1
                )
        primes = [number for number in range(2, limit + 1) if sieve[number]]
        return {"limit": limit, "count": len(primes), "primes": primes}

    def handle_bounded_compute(payload: dict[str, Any]) -> dict[str, Any]:
        start = payload.get("start")
        end = payload.get("end")
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
            or start < 0
            or end < start
            or end - start > 100000
        ):
            raise ValueError("'start' and 'end' must be bounded non-negative integers")

        total = sum((number * number) + number for number in range(start, end + 1))
        return {"start": start, "end": end, "sum_of_squares_plus_n": total}

    return {
        "echo": handle_echo,
        "sum": handle_sum,
        "sha256": handle_sha256,
        "factorial": handle_factorial,
        "prime": handle_prime,
        "transform": handle_transform,
        "primes_up_to": handle_primes_up_to,
        "bounded_compute": handle_bounded_compute,
    }


class TaskExecutor:
    """Coordinate task dispatch and recovery across MeshWeaver peers."""

    def __init__(
        self,
        node_id: str,
        transport: Any,
        peer_registry: PeerRegistry,
        task_queue: TaskQueue | None = None,
        handlers: dict[str, TaskHandler] | None = None,
        config: NodeConfig | None = None,
        tcp_client: MeshWeaverTCPClient | None = None,
    ) -> None:
        self.node_id = node_id
        self.transport = transport
        self.peer_registry = peer_registry
        self.config = config if config is not None else NodeConfig()
        self.tcp_client = tcp_client
        self.task_queue = task_queue if task_queue is not None else TaskQueue()
        self.handlers: dict[str, TaskHandler] = (
            dict(handlers) if handlers is not None else default_task_handlers()
        )
        self._assigned_peers: dict[str, str] = {}
        self._assignment_sent_at: dict[str, float] = {}
        self._temporarily_excluded_peers: dict[str, float] = {}
        self._assignment_attempts: dict[str, int] = {}
        self._results: dict[str, dict[str, Any]] = {}
        self._last_wait_log_at = 0.0
        self._active_task_count = 0

    @property
    def active_task_count(self) -> int:
        """Return the number of tasks currently executing on this worker."""
        return self._active_task_count

    def register_handler(self, task_type: str, handler: TaskHandler) -> None:
        """Register a handler function for a task_type."""
        if not isinstance(task_type, str) or not task_type.strip():
            raise ValueError("task_type must be a non-empty string")
        self.handlers[task_type] = handler

    async def submit_task(self, task_type: str, payload: dict[str, Any]) -> Task:
        """Create a Task and enqueue it for peer dispatch."""
        task = Task(task_type=task_type, payload=payload)
        await self.task_queue.enqueue(task)
        return task

    async def submit_serialized_task(
        self,
        function: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Task:
        """Serialize and enqueue a task for remote execution."""
        serialized_data = serialize_task(function, *args, **kwargs)

        task = Task(
            task_type=SERIALIZED_TASK_TYPE,
            payload={
                "serialized_data": encode_base64(serialized_data),
                "task_hash": generate_task_hash(serialized_data),
            },
        )

        await self.task_queue.enqueue(task)
        return task

    def get_result(self, task_id: str) -> dict[str, Any] | None:
        """Return stored result metadata for a finished task."""
        return self._results.get(task_id)

    def expects_serialized_result(self, message: Message) -> bool:
        """Identify results belonging to locally assigned serialized tasks.

        This check does not deserialize the incoming result. It allows the
        network ingress layer to authorize the sender before result processing.
        """
        if message.type != MessageType.TASK_RESULT:
            return False

        task_id = message.payload.get("task_id")
        if not isinstance(task_id, str) or not task_id:
            return False

        task = self.task_queue.get_task(task_id)
        return task is not None and task.task_type == SERIALIZED_TASK_TYPE

    async def dispatch_next(self) -> tuple[Task, str] | None:
        """Dispatch the next pending task to the best eligible peer."""
        peers = self.peer_registry.get_all_peers(as_dicts=True)
        now = time.monotonic()
        self._temporarily_excluded_peers = {
            peer_id: until
            for peer_id, until in self._temporarily_excluded_peers.items()
            if until > now
        }
        available_peers = [
            peer
            for peer in peers
            if str(peer.get("node_id")) not in self._temporarily_excluded_peers
        ]
        if not available_peers:
            available_peers = peers

        task = await self.task_queue.dequeue()
        if task is None:
            return None

        assignment_loads = Counter(self._assigned_peers.values())
        selection_peers = available_peers
        if task.task_type == SERIALIZED_TASK_TYPE:
            selection_peers = [
                peer
                for peer in available_peers
                if str(peer.get("node_id")) in self.config.peer_signing_keys
            ]

        best_peer = select_best_peer_for_task(
            selection_peers,
            task_id=task.task_id,
            local_node_id=self.node_id,
            heartbeat_timeout_seconds=self.config.heartbeat_timeout_seconds,
            assignment_loads=assignment_loads,
        )
        if best_peer is None:
            await self.task_queue.requeue_existing(task)
            if now - self._last_wait_log_at >= 5.0:
                logger.info(
                    "Task dispatch waiting for an eligible peer: %d pending task(s), "
                    "%d known peer(s)",
                    self.task_queue.size(),
                    len(peers),
                )
                self._last_wait_log_at = now
            return None

        target_id = str(best_peer["node_id"])
        target_addr = (str(best_peer["host"]), int(best_peer["port"]))

        signing_key: str | None = None
        if task.task_type == SERIALIZED_TASK_TYPE:
            signing_key = self.config.peer_signing_keys.get(target_id)
            if signing_key is None:
                # Never dispatch executable cloudpickle data without authentication.
                await self.task_queue.requeue_existing(task)
                return None

        attempt = self._assignment_attempts.get(task.task_id, 0) + 1
        task.update_status(TaskStatus.RUNNING)
        self._assigned_peers[task.task_id] = target_id
        self._assignment_attempts[task.task_id] = attempt

        assign_msg = Message(
            type=MessageType.TASK_ASSIGN,
            sender_id=self.node_id,
            payload={
                "task_id": task.task_id,
                "task_type": task.task_type,
                "payload": task.payload,
                "assignment_attempt": attempt,
            },
        )
        if signing_key is not None:
            sign_message(assign_msg, signing_key)

        try:
            tcp_port = best_peer.get("tcp_port")

            if (
                self.tcp_client is not None
                and isinstance(tcp_port, int)
                and not isinstance(tcp_port, bool)
            ):
                await self.tcp_client.send_message(
                    str(best_peer["host"]),
                    tcp_port,
                    assign_msg,
                )
            else:
                send = getattr(self.transport, "sendto", None)
                if send is None:
                    send = self.transport.send

                send(encode_message(assign_msg), target_addr)
        except Exception:
            logger.exception(
                "Could not dispatch task %s to peer %s; requeueing",
                task.task_id,
                target_id,
            )
            self._assigned_peers.pop(task.task_id, None)
            self._assignment_sent_at.pop(task.task_id, None)
            task.reset_for_retry()
            await self.task_queue.requeue_existing(task)
            return None

        self._assignment_sent_at[task.task_id] = time.monotonic()
        return task, target_id

    async def execute_assigned_task(self, message: Message) -> Message:
        """Run an incoming TASK_ASSIGN and build a TASK_RESULT message."""
        task_id = message.payload.get("task_id")
        task_type = message.payload.get("task_type")
        task_payload = message.payload.get("payload")
        attempt = message.payload.get("assignment_attempt")

        result_payload: dict[str, Any] = {
            "task_id": task_id if isinstance(task_id, str) else "",
            "assignment_attempt": attempt,
        }

        if (
            not isinstance(task_id, str)
            or not isinstance(task_type, str)
            or not isinstance(task_payload, dict)
            or isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
        ):
            result_payload.update(
                {
                    "status": TaskStatus.FAILED.value,
                    "error": "Invalid TASK_ASSIGN payload fields",
                }
            )
            return Message(
                type=MessageType.TASK_RESULT,
                sender_id=self.node_id,
                payload=result_payload,
            )

        if task_type == SERIALIZED_TASK_TYPE:
            execution_started_at = time.perf_counter()
            self._active_task_count += 1
            try:
                try:
                    encoded_data = task_payload.get("serialized_data")
                    task_hash = task_payload.get("task_hash")

                    if not isinstance(encoded_data, str) or not isinstance(
                        task_hash, str
                    ):
                        raise ValueError("Invalid serialized task payload")

                    serialized_data = decode_base64(encoded_data)
                    serialized_result = await execute_serialized_task(
                        serialized_data,
                        task_hash,
                    )
                    result = deserialize_result(serialized_result)

                    if not isinstance(result, dict):
                        raise ValueError("Serialized task produced an invalid result")
                except Exception as exc:
                    logger.exception(
                        "Serialized task %s failed on worker %s",
                        task_id,
                        self.node_id,
                    )
                    result = {
                        "status": TaskStatus.FAILED.value,
                        "error": str(exc),
                    }
                    serialized_result = serialize_result(result)

                result_status = result.get("status")
                if result_status not in (
                    TaskStatus.COMPLETED.value,
                    TaskStatus.FAILED.value,
                ):
                    result = {
                        "status": TaskStatus.FAILED.value,
                        "error": "Serialized task produced an invalid result status",
                    }
                    serialized_result = serialize_result(result)
                    result_status = TaskStatus.FAILED.value

                result_payload.update(
                    {
                        "status": result_status,
                        "serialized_result": encode_base64(serialized_result),
                        "result_hash": generate_result_hash(serialized_result),
                    }
                )

                if result_status == TaskStatus.FAILED.value:
                    result_payload["error"] = result["error"]

                return Message(
                    type=MessageType.TASK_RESULT,
                    sender_id=self.node_id,
                    payload=result_payload,
                )
            finally:
                result_payload["execution_duration_seconds"] = max(
                    0.0,
                    time.perf_counter() - execution_started_at,
                )
                self._active_task_count -= 1

        handler = self.handlers.get(task_type)
        if handler is None:
            result_payload.update(
                {
                    "status": TaskStatus.FAILED.value,
                    "error": f"Unsupported task_type: {task_type}",
                }
            )
            return Message(
                type=MessageType.TASK_RESULT,
                sender_id=self.node_id,
                payload=result_payload,
            )

        execution_started_at = time.perf_counter()
        self._active_task_count += 1
        try:
            outcome = await asyncio.to_thread(handler, task_payload)
            if inspect.isawaitable(outcome):
                outcome = await outcome

            result_payload.update(
                {
                    "status": TaskStatus.COMPLETED.value,
                    "output": outcome,
                }
            )
        except Exception as exc:
            logger.exception(
                "Task %s (%s) failed on worker %s",
                task_id,
                task_type,
                self.node_id,
            )
            result_payload.update(
                {
                    "status": TaskStatus.FAILED.value,
                    "error": str(exc),
                }
            )
        finally:
            result_payload["execution_duration_seconds"] = max(
                0.0,
                time.perf_counter() - execution_started_at,
            )
            self._active_task_count -= 1

        return Message(
            type=MessageType.TASK_RESULT,
            sender_id=self.node_id,
            payload=result_payload,
        )

    def handle_result_message(self, message: Message) -> bool:
        """Accept results only from the current worker and assignment attempt."""
        if message.type != MessageType.TASK_RESULT:
            return False

        task_id = message.payload.get("task_id")
        raw_status = message.payload.get("status")
        attempt = message.payload.get("assignment_attempt")

        if (
            not isinstance(task_id, str)
            or not task_id
            or raw_status not in (TaskStatus.COMPLETED.value, TaskStatus.FAILED.value)
            or isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
        ):
            return False

        duration = message.payload.get("execution_duration_seconds")
        if duration is not None and (
            isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or not isfinite(duration)
            or duration < 0
        ):
            return False

        task = self.task_queue.get_task(task_id)
        if task is None or task.status != TaskStatus.RUNNING:
            return False

        assigned_peer = self._assigned_peers.get(task_id)
        if assigned_peer is None or message.sender_id != assigned_peer:
            return False

        if attempt != self._assignment_attempts.get(task_id):
            return False

        if task.task_type == SERIALIZED_TASK_TYPE:
            encoded_result = message.payload.get("serialized_result")
            result_hash = message.payload.get("result_hash")

            # Both successful and failed serialized executions must carry a
            # verifiable serialized result envelope.
            if not isinstance(encoded_result, str) or not isinstance(result_hash, str):
                return False

            try:
                serialized_result = decode_base64(encoded_result)

                if not verify_result_hash(serialized_result, result_hash):
                    return False

                result = deserialize_result(serialized_result)

                if not isinstance(result, dict) or result.get("status") != raw_status:
                    return False

                if raw_status == TaskStatus.COMPLETED.value:
                    if "result" not in result:
                        return False
                    message.payload["output"] = result["result"]
                else:
                    error = result.get("error")
                    if not isinstance(error, str) or not error.strip():
                        return False
                    message.payload["error"] = error
            except Exception:
                return False
        elif raw_status == TaskStatus.FAILED.value:
            error = message.payload.get("error")
            if not isinstance(error, str) or not error.strip():
                return False

        if raw_status == TaskStatus.COMPLETED.value:
            task.update_status(TaskStatus.COMPLETED)
        else:
            task.update_status(TaskStatus.FAILED)

        self._assigned_peers.pop(task_id, None)
        self._assignment_sent_at.pop(task_id, None)
        stored_result = dict(message.payload)
        stored_result["worker_id"] = message.sender_id
        self._results[task_id] = stored_result
        return True

    async def requeue_orphaned_tasks(self) -> list[str]:
        """Retry tasks whose worker is inactive or failed to return in time."""
        requeued: list[str] = []
        now = time.monotonic()

        for task_id, peer_id in list(self._assigned_peers.items()):
            peer = self.peer_registry.get_peer(peer_id)
            sent_at = self._assignment_sent_at.get(task_id)
            timed_out = (
                sent_at is not None
                and now - sent_at >= self.config.task_result_timeout_seconds
            )
            if peer is not None and peer.status == PeerStatus.ACTIVE and not timed_out:
                continue

            if timed_out:
                self._temporarily_excluded_peers[peer_id] = (
                    now + self.config.heartbeat_timeout_seconds
                )
                logger.warning(
                    "Task %s assignment %d to peer %s timed out after %.1f seconds",
                    task_id,
                    self._assignment_attempts.get(task_id, 0),
                    peer_id,
                    now - sent_at,
                )

            task = self.task_queue.get_task(task_id)
            if task is None or task.status != TaskStatus.RUNNING:
                self._assigned_peers.pop(task_id, None)
                self._assignment_sent_at.pop(task_id, None)
                continue

            self._assigned_peers.pop(task_id, None)
            self._assignment_sent_at.pop(task_id, None)
            task.reset_for_retry()

            if await self.task_queue.requeue_existing(task):
                requeued.append(task_id)

        return requeued
