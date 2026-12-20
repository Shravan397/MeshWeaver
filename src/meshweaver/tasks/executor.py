"""Distributed task dispatcher and worker execution for MeshWeaver."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import logging
import math
import time
from collections import Counter, deque
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from math import isfinite
from typing import Any

from meshweaver.config import NodeConfig
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType, encode_message
from meshweaver.network.tcp import MeshWeaverTCPClient
from meshweaver.security.signatures import sign_message
from meshweaver.tasks.queue import TaskQueue
from meshweaver.tasks.scheduler import (
    SchedulerDecision,
    SchedulerPolicy,
    evaluate_workers,
)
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
from meshweaver.tasks.task import Task, TaskLifecycleStage, TaskStatus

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
        thread_execution = asyncio.create_task(
            asyncio.to_thread(function, *args, **kwargs)
        )
        try:
            outcome = await asyncio.shield(thread_execution)
        except asyncio.CancelledError:
            try:
                await asyncio.shield(thread_execution)
            except Exception:
                logger.exception("Serialized task failed during cancellation cleanup")
            raise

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

    def handle_matrix_multiply(payload: dict[str, Any]) -> dict[str, Any]:
        left = payload.get("left")
        right = payload.get("right")
        for name, matrix in (("left", left), ("right", right)):
            if (
                not isinstance(matrix, list)
                or not 1 <= len(matrix) <= 32
                or not all(isinstance(row, list) for row in matrix)
            ):
                raise ValueError(
                    f"'{name}' must be a non-empty matrix with at most 32 rows"
                )
            columns = len(matrix[0])
            if not 1 <= columns <= 32:
                raise ValueError(f"'{name}' must have between 1 and 32 columns")
            if any(
                len(row) != columns
                or any(
                    isinstance(item, bool)
                    or not isinstance(item, (int, float))
                    or not isfinite(item)
                    for item in row
                )
                for row in matrix
            ):
                raise ValueError(
                    f"'{name}' must be rectangular and contain finite numbers"
                )
        if len(left[0]) != len(right):
            raise ValueError("Matrix dimensions are incompatible for multiplication")
        product = [
            [
                sum(
                    left_value * right_value
                    for left_value, right_value in zip(row, column)
                )
                for column in zip(*right)
            ]
            for row in left
        ]
        if any(not isfinite(value) for row in product for value in row):
            raise ValueError("Matrix multiplication produced a non-finite result")
        return {"rows": len(product), "columns": len(product[0]), "product": product}

    def handle_delay(payload: dict[str, Any]) -> dict[str, Any]:
        seconds = payload.get("seconds")
        if (
            isinstance(seconds, bool)
            or not isinstance(seconds, (int, float))
            or not isfinite(seconds)
            or not 0 < seconds <= 30
        ):
            raise ValueError("'seconds' must be greater than 0 and at most 30")
        time.sleep(seconds)
        return {"slept_seconds": seconds}

    def handle_fibonacci(payload: dict[str, Any]) -> dict[str, Any]:
        n = payload.get("n")
        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 10000:
            raise ValueError("'n' must be an integer from 0 to 10,000")
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a + b
        value = str(a) if n > 70 else a
        return {"n": n, "fibonacci": value, "digits": len(str(a))}

    def handle_data_processing(payload: dict[str, Any]) -> dict[str, Any]:
        values = payload.get("values")
        operation = payload.get("operation", "summary")
        if (
            not isinstance(values, list)
            or not 1 <= len(values) <= 1000
            or any(
                isinstance(item, bool)
                or not isinstance(item, (int, float))
                or not isfinite(item)
                for item in values
            )
        ):
            raise ValueError("'values' must contain 1 to 1,000 finite numbers")
        if operation == "summary":
            total = sum(values)
            mean = total / len(values)
            variance = sum((x - mean) ** 2 for x in values) / len(values)
            return {
                "operation": "summary",
                "count": len(values),
                "min": min(values),
                "max": max(values),
                "sum": total,
                "mean": round(mean, 6),
                "stddev": round(math.sqrt(variance), 6),
            }
        if operation == "normalize":
            low, high = min(values), max(values)
            span = high - low
            normalized = (
                [0.0 for _ in values]
                if span == 0
                else [round((x - low) / span, 6) for x in values]
            )
            return {
                "operation": "normalize",
                "count": len(values),
                "values": normalized,
            }
        if operation == "moving_avg":
            window = min(3, len(values))
            averages = [
                round(sum(values[i : i + window]) / window, 6)
                for i in range(len(values) - window + 1)
            ]
            return {
                "operation": "moving_avg",
                "window": window,
                "values": averages,
            }
        raise ValueError("'operation' must be 'summary', 'normalize', or 'moving_avg'")

    def handle_batch_compute(payload: dict[str, Any]) -> dict[str, Any]:
        items = payload.get("items")
        operation = payload.get("operation", "square")
        if (
            not isinstance(items, list)
            or not 1 <= len(items) <= 256
            or any(
                isinstance(item, bool)
                or not isinstance(item, (int, float))
                or not isfinite(item)
                for item in items
            )
        ):
            raise ValueError("'items' must contain 1 to 256 finite numbers")
        if operation == "square":
            results = [x * x for x in items]
        elif operation == "cube":
            results = [x * x * x for x in items]
        elif operation == "sqrt":
            if any(x < 0 for x in items):
                raise ValueError("'items' must be non-negative for sqrt")
            results = [round(math.sqrt(x), 6) for x in items]
        else:
            raise ValueError("'operation' must be 'square', 'cube', or 'sqrt'")
        return {"operation": operation, "count": len(results), "results": results}

    return {
        "echo": handle_echo,
        "sum": handle_sum,
        "sha256": handle_sha256,
        "factorial": handle_factorial,
        "prime": handle_prime,
        "transform": handle_transform,
        "primes_up_to": handle_primes_up_to,
        "bounded_compute": handle_bounded_compute,
        "matrix_multiply": handle_matrix_multiply,
        "delay": handle_delay,
        "fibonacci": handle_fibonacci,
        "data_processing": handle_data_processing,
        "batch_compute": handle_batch_compute,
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
        scheduler_policy: SchedulerPolicy | None = None,
        event_log: Any | None = None,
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
        self.scheduler_policy = (
            scheduler_policy if scheduler_policy is not None else SchedulerPolicy()
        )
        self.event_log = event_log
        self._assigned_peers: dict[str, str] = {}
        self._assignment_sent_at: dict[str, float] = {}
        self._temporarily_excluded_peers: dict[str, float] = {}
        self._assignment_attempts: dict[str, int] = {}
        self._results: dict[str, dict[str, Any]] = {}
        self._last_wait_log_at = 0.0
        self._active_task_count = 0
        self._preferred_workers: dict[str, str] = {}
        self._scheduler_decisions: deque[SchedulerDecision] = deque(maxlen=100)
        self._recovery_history: deque[dict[str, Any]] = deque(maxlen=100)
        self._completion_events: dict[str, asyncio.Event] = {}
        self._rtt_provider: Any | None = None

    def attach_rtt_provider(self, provider: Any) -> None:
        """Attach a callable returning peer_id -> RTT seconds."""
        self._rtt_provider = provider

    def _emit_event(
        self,
        category: str,
        message: str,
        *,
        level: str = "INFO",
        details: dict[str, Any] | None = None,
    ) -> None:
        if self.event_log is not None:
            self.event_log.record(category, message, level=level, details=details)

    def _release_task_slot_after_thread(self, execution: asyncio.Task[Any]) -> None:
        """Release a slot only after a background worker thread has stopped."""
        try:
            execution.exception()
        except asyncio.CancelledError:
            pass
        self._active_task_count -= 1

    @property
    def scheduler_decisions(self) -> list[dict[str, Any]]:
        """Return recent scheduler decisions (newest first)."""
        return [decision.to_dict() for decision in reversed(self._scheduler_decisions)]

    @property
    def recovery_history(self) -> list[dict[str, Any]]:
        """Return recent task recovery/reassignment records (newest first)."""
        return list(reversed(self._recovery_history))

    @property
    def active_task_count(self) -> int:
        """Return the number of tasks currently executing on this worker."""
        return self._active_task_count

    def register_handler(self, task_type: str, handler: TaskHandler) -> None:
        """Register a handler function for a task_type."""
        if not isinstance(task_type, str) or not task_type.strip():
            raise ValueError("task_type must be a non-empty string")
        self.handlers[task_type] = handler

    async def submit_task(
        self,
        task_type: str,
        payload: dict[str, Any],
        preferred_worker_id: str | None = None,
        *,
        name: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int = 3,
    ) -> Task:
        """Create a Task and enqueue it for peer dispatch."""
        if preferred_worker_id is not None and (
            not isinstance(preferred_worker_id, str) or not preferred_worker_id.strip()
        ):
            raise ValueError("preferred_worker_id must be a non-empty string")
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not isfinite(timeout_seconds)
            or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a positive finite number")
        if (
            isinstance(max_retries, bool)
            or not isinstance(max_retries, int)
            or max_retries < 1
        ):
            raise ValueError("max_retries must be at least 1")

        parsed_timeout = float(timeout_seconds) if timeout_seconds is not None else None
        task = Task(
            task_type=task_type,
            payload=payload,
            name=name,
            timeout_seconds=parsed_timeout,
            max_retries=max_retries,
        )
        task.record_stage(TaskLifecycleStage.SUBMITTED, f"Submitted on {self.node_id}")
        await self.task_queue.enqueue(task)
        task.record_stage(
            TaskLifecycleStage.QUEUED, "Queued for distributed scheduling"
        )
        self._completion_events[task.task_id] = asyncio.Event()
        if preferred_worker_id is not None:
            self._preferred_workers[task.task_id] = preferred_worker_id
        self._emit_event(
            "task",
            f"Submitted task {task.task_id} ({task.task_type})",
            details={"task_id": task.task_id, "task_type": task.task_type},
        )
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
            name=getattr(function, "__name__", "serialized_callable"),
        )
        task.record_stage(TaskLifecycleStage.SUBMITTED, f"Submitted on {self.node_id}")
        await self.task_queue.enqueue(task)
        task.record_stage(
            TaskLifecycleStage.QUEUED, "Queued for authenticated dispatch"
        )
        self._completion_events[task.task_id] = asyncio.Event()
        self._emit_event(
            "task",
            f"Submitted serialized task {task.task_id} ({task.name})",
            details={"task_id": task.task_id, "task_type": SERIALIZED_TASK_TYPE},
        )
        return task

    async def wait_for_result(
        self,
        task_id: str,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Await task completion on this node and return its result payload."""
        task = self.task_queue.get_task(task_id)
        if task is None:
            raise KeyError(f"Unknown task_id: {task_id}")
        if task.status in {
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
            TaskStatus.EXPIRED,
        }:
            return self._results.get(task_id, {"status": task.status.value})
        event = self._completion_events.setdefault(task_id, asyncio.Event())
        await asyncio.wait_for(event.wait(), timeout=timeout)
        return self._results.get(task_id, {"status": task.status.value})

    def cancel_task(self, task_id: str, reason: str = "Cancelled by user") -> bool:
        """Cancel a task only while it is still pending and undispatched."""
        task = self.task_queue.get_task(task_id)
        if task is None or task.status != TaskStatus.PENDING:
            return False
        task.update_status(TaskStatus.CANCELLED)
        task.record_stage(TaskLifecycleStage.CANCELLED, reason)
        self._assigned_peers.pop(task_id, None)
        self._assignment_sent_at.pop(task_id, None)
        self._preferred_workers.pop(task_id, None)
        self._results[task_id] = {
            "task_id": task_id,
            "status": TaskStatus.CANCELLED.value,
            "error": reason,
        }
        event = self._completion_events.get(task_id)
        if event is not None:
            event.set()
        self._emit_event("task", f"Cancelled task {task_id}: {reason}", level="WARNING")
        return True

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

        preferred_worker_id = self._preferred_workers.get(task.task_id)
        assignment_loads = Counter(self._assigned_peers.values())
        selection_peers = available_peers
        if preferred_worker_id is not None:
            selection_peers = [
                peer
                for peer in selection_peers
                if str(peer.get("node_id")) == preferred_worker_id
            ]
        if task.task_type == SERIALIZED_TASK_TYPE:
            selection_peers = [
                peer
                for peer in selection_peers
                if str(peer.get("node_id")) in self.config.peer_signing_keys
            ]

        rtts = self._rtt_provider() if callable(self._rtt_provider) else {}
        scored_workers = evaluate_workers(
            selection_peers,
            local_node_id=self.node_id,
            heartbeat_timeout_seconds=self.config.heartbeat_timeout_seconds,
            assignment_loads=assignment_loads,
            response_times_seconds=rtts,
            policy=self.scheduler_policy,
        )

        eligible_scores = [
            item
            for item in scored_workers
            if item.eligible and item.total_score is not None
        ]
        best_score = (
            min(
                eligible_scores,
                key=lambda item: (
                    item.total_score,
                    hashlib.sha256(f"{task.task_id}:{item.node_id}".encode()).digest(),
                ),
            )
            if eligible_scores
            else None
        )
        best_peer = (
            next(
                (
                    peer
                    for peer in selection_peers
                    if peer.get("node_id") == best_score.node_id
                ),
                None,
            )
            if best_score is not None
            else None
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
        selected_breakdown = next(
            (item for item in scored_workers if item.node_id == target_id),
            None,
        )
        score_txt = selected_breakdown.total_score if selected_breakdown else "N/A"
        reason = (
            f"Preferred worker {target_id}"
            if preferred_worker_id is not None
            else (
                f"Selected {target_id} (CPU={best_peer.get('cpu_percent')}%, "
                f"score={score_txt})"
            )
        )
        self._scheduler_decisions.append(
            SchedulerDecision(
                timestamp=datetime.now(timezone.utc).isoformat(),
                task_id=task.task_id,
                selected_worker_id=target_id,
                reason=reason,
                selected_score=(
                    selected_breakdown.total_score if selected_breakdown else None
                ),
                candidate_count=len(peers),
                eligible_count=sum(1 for item in scored_workers if item.eligible),
                worker_scores=[item.to_dict() for item in scored_workers[:10]],
            )
        )
        task.record_stage(
            TaskLifecycleStage.SCHEDULED,
            reason,
            worker_id=target_id,
        )
        self._emit_event(
            "scheduler",
            f"Scheduled task {task.task_id} -> {target_id}: {reason}",
            details={"task_id": task.task_id, "worker_id": target_id},
        )

        signing_key: str | None = None
        if task.task_type == SERIALIZED_TASK_TYPE:
            signing_key = self.config.peer_signing_keys.get(target_id)
            if signing_key is None:
                # Never dispatch executable cloudpickle data without authentication.
                await self.task_queue.requeue_existing(task)
                return None

        attempt = self._assignment_attempts.get(task.task_id, 0) + 1
        task.update_status(TaskStatus.RUNNING)
        task.record_stage(
            TaskLifecycleStage.ASSIGNED,
            f"Dispatched assignment attempt {attempt} to {target_id}",
            worker_id=target_id,
            attempt=attempt,
        )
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
                **(
                    {"timeout_seconds": task.timeout_seconds}
                    if task.timeout_seconds is not None
                    else {}
                ),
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

        handler = self.handlers.get(task_type)
        if task_type != SERIALIZED_TASK_TYPE and handler is None:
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

        if self._active_task_count >= self.config.max_concurrent_tasks:
            capacity_error = (
                "Worker is at max_concurrent_tasks capacity; assignment rejected "
                "before execution"
            )
            result_payload.update(
                {
                    "status": TaskStatus.FAILED.value,
                    "error": capacity_error,
                    "error_code": "WORKER_AT_CAPACITY",
                    "execution_duration_seconds": 0.0,
                }
            )
            if task_type == SERIALIZED_TASK_TYPE:
                serialized_result = serialize_result(
                    {
                        "status": TaskStatus.FAILED.value,
                        "error": capacity_error,
                    }
                )
                result_payload.update(
                    {
                        "serialized_result": encode_base64(serialized_result),
                        "result_hash": generate_result_hash(serialized_result),
                    }
                )
            return Message(
                type=MessageType.TASK_RESULT,
                sender_id=self.node_id,
                payload=result_payload,
            )

        self._active_task_count += 1
        if task_type == SERIALIZED_TASK_TYPE:
            execution_started_at = time.perf_counter()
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

        assert handler is not None
        execution_started_at = time.perf_counter()
        raw_timeout = message.payload.get("timeout_seconds")
        exec_timeout = (
            float(raw_timeout)
            if isinstance(raw_timeout, (int, float))
            and not isinstance(raw_timeout, bool)
            and isfinite(raw_timeout)
            and raw_timeout > 0
            else None
        )
        thread_execution = asyncio.create_task(asyncio.to_thread(handler, task_payload))
        slot_transferred = False
        try:
            outcome = (
                await asyncio.wait_for(
                    asyncio.shield(thread_execution),
                    timeout=exec_timeout,
                )
                if exec_timeout is not None
                else await asyncio.shield(thread_execution)
            )
            if inspect.isawaitable(outcome):
                outcome = (
                    await asyncio.wait_for(outcome, timeout=exec_timeout)
                    if exec_timeout is not None
                    else await outcome
                )

            result_payload.update(
                {
                    "status": TaskStatus.COMPLETED.value,
                    "output": outcome,
                }
            )
        except asyncio.TimeoutError:
            if not thread_execution.done():
                thread_execution.add_done_callback(self._release_task_slot_after_thread)
                slot_transferred = True
            elif not thread_execution.cancelled():
                thread_execution.exception()
            logger.warning(
                "Task %s (%s) timed out after %.2fs on worker %s",
                task_id,
                task_type,
                exec_timeout or 0.0,
                self.node_id,
            )
            result_payload.update(
                {
                    "status": TaskStatus.FAILED.value,
                    "error": f"Task execution timed out after {exec_timeout:.2f}s",
                }
            )
        except asyncio.CancelledError:
            if not thread_execution.done():
                thread_execution.add_done_callback(self._release_task_slot_after_thread)
                slot_transferred = True
            raise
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
            if not slot_transferred:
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
            task.record_stage(
                TaskLifecycleStage.COMPLETED,
                f"Completed on {message.sender_id}",
                worker_id=message.sender_id,
                attempt=attempt,
            )
            self._emit_event(
                "task",
                f"Task {task_id} completed on worker {message.sender_id}",
                details={"task_id": task_id, "worker_id": message.sender_id},
            )
        else:
            task.update_status(TaskStatus.FAILED)
            task.record_stage(
                TaskLifecycleStage.FAILED,
                str(message.payload.get("error", "Execution failed")),
                worker_id=message.sender_id,
                attempt=attempt,
            )
            self._emit_event(
                "task",
                f"Task {task_id} failed on worker {message.sender_id}",
                level="WARNING",
                details={"task_id": task_id, "worker_id": message.sender_id},
            )

        self._assigned_peers.pop(task_id, None)
        self._assignment_sent_at.pop(task_id, None)
        self._preferred_workers.pop(task_id, None)
        stored_result = dict(message.payload)
        stored_result["worker_id"] = message.sender_id
        self._results[task_id] = stored_result
        event = self._completion_events.get(task_id)
        if event is not None:
            event.set()
        return True

    async def requeue_orphaned_tasks(self) -> list[str]:
        """Retry tasks whose worker is inactive or failed to return in time."""
        requeued: list[str] = []
        now = time.monotonic()

        for task_id, peer_id in list(self._assigned_peers.items()):
            peer = self.peer_registry.get_peer(peer_id)
            sent_at = self._assignment_sent_at.get(task_id)
            task = self.task_queue.get_task(task_id)
            effective_timeout = (
                task.timeout_seconds
                if task is not None and task.timeout_seconds is not None
                else self.config.task_result_timeout_seconds
            )
            timed_out = sent_at is not None and now - sent_at >= effective_timeout
            if peer is not None and peer.status == PeerStatus.ACTIVE and not timed_out:
                continue

            reason = "result_timeout" if timed_out else "peer_inactive"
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

            if task is None or task.status != TaskStatus.RUNNING:
                self._assigned_peers.pop(task_id, None)
                self._assignment_sent_at.pop(task_id, None)
                continue

            attempts = self._assignment_attempts.get(task_id, 1)
            if attempts >= task.max_retries:
                self._assigned_peers.pop(task_id, None)
                self._assignment_sent_at.pop(task_id, None)
                self._preferred_workers.pop(task_id, None)
                final_status = TaskStatus.EXPIRED if timed_out else TaskStatus.FAILED
                task.update_status(final_status)
                task.record_stage(
                    TaskLifecycleStage.EXPIRED
                    if timed_out
                    else TaskLifecycleStage.FAILED,
                    f"Exhausted max_retries ({task.max_retries}) after {reason}",
                    worker_id=peer_id,
                    attempt=attempts,
                )
                self._results[task_id] = {
                    "task_id": task_id,
                    "status": final_status.value,
                    "worker_id": peer_id,
                    "error": f"Task exhausted {task.max_retries} attempt(s) ({reason})",
                }
                event = self._completion_events.get(task_id)
                if event is not None:
                    event.set()
                self._recovery_history.append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "task_id": task_id,
                        "failed_worker_id": peer_id,
                        "attempt": attempts,
                        "reason": reason,
                        "outcome": final_status.value,
                    }
                )
                self._emit_event(
                    "reliability",
                    f"Task {task_id} marked {final_status.value} "
                    f"after {attempts} attempts",
                    level="ERROR",
                )
                continue

            self._assigned_peers.pop(task_id, None)
            self._assignment_sent_at.pop(task_id, None)
            task.reset_for_retry(f"Reassigned after {reason} from {peer_id}")

            if await self.task_queue.requeue_existing(task):
                requeued.append(task_id)
                self._recovery_history.append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "task_id": task_id,
                        "failed_worker_id": peer_id,
                        "attempt": attempts,
                        "reason": reason,
                        "outcome": "REQUEUED",
                    }
                )
                self._emit_event(
                    "reliability",
                    f"Requeued orphaned task {task_id} from {peer_id} ({reason})",
                    level="WARNING",
                    details={"task_id": task_id, "failed_worker_id": peer_id},
                )

        return requeued
