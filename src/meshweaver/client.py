"""Python developer API for connecting to and submitting tasks on MeshWeaver."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from meshweaver.config import NodeConfig
from meshweaver.node import Node
from meshweaver.runtime import MeshWeaverRuntime
from meshweaver.tasks.task import Task


class MeshClient:
    """High-level async client backed by a real MeshWeaverRuntime node."""

    def __init__(
        self,
        config: NodeConfig | None = None,
        *,
        node: Node | None = None,
        send_ping: bool | None = None,
        web_dashboard_token: str | None = None,
        web_dashboard_port: int = 8765,
    ) -> None:
        self.config = config if config is not None else NodeConfig()
        should_ping = (
            bool(self.config.bootstrap_peers) if send_ping is None else send_ping
        )
        self.runtime = MeshWeaverRuntime(
            self.config,
            node=node,
            send_ping=should_ping,
            web_dashboard_token=web_dashboard_token,
            web_dashboard_port=web_dashboard_port,
            enable_terminal_dashboard=False,
        )

    @property
    def node_id(self) -> str:
        return self.runtime.node.node_id

    @property
    def udp_address(self) -> tuple[str, int] | None:
        return self.runtime.udp_address

    @property
    def tcp_address(self) -> tuple[str, int] | None:
        return self.runtime.tcp_address

    async def start(self) -> MeshClient:
        """Start the underlying MeshWeaver node runtime."""
        await self.runtime.start()
        return self

    async def close(self) -> None:
        """Gracefully stop the underlying MeshWeaver node runtime."""
        await self.runtime.stop()

    async def __aenter__(self) -> MeshClient:
        return await self.start()

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    async def submit(
        self,
        function: Callable[..., Any],
        *args: Any,
        timeout: float | None = 30.0,
        **kwargs: Any,
    ) -> Any:
        """Submit a Python callable for remote execution and await its result."""
        task = await self.runtime.submit_callable(function, *args, **kwargs)
        result = await self.wait_for_result(task.task_id, timeout=timeout)
        if result.get("status") != "COMPLETED":
            raise RuntimeError(result.get("error") or "Task execution failed")
        return result.get("output", result.get("result"))

    async def submit_task(
        self,
        task_type: str,
        payload: dict[str, Any],
        *,
        preferred_worker_id: str | None = None,
        name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> Task:
        """Enqueue a built-in workload task and return its Task handle."""
        return await self.runtime.submit_task(
            task_type,
            payload,
            preferred_worker_id=preferred_worker_id,
            name=name,
            timeout_seconds=timeout_seconds,
        )

    async def wait_for_result(
        self,
        task_id: str,
        timeout: float | None = 30.0,
    ) -> dict[str, Any]:
        """Wait for a submitted task to finish and return result metadata."""
        if self.runtime.task_executor is None:
            raise RuntimeError("MeshClient is not started")
        return await self.runtime.task_executor.wait_for_result(
            task_id,
            timeout=timeout,
        )

    def get_task_status(self, task_id: str) -> str | None:
        """Return the current status string of a task, or None if unknown."""
        if self.runtime.task_executor is None:
            return None
        task = self.runtime.task_executor.task_queue.get_task(task_id)
        return task.status.value if task is not None else None

    def get_result(self, task_id: str) -> dict[str, Any] | None:
        """Return stored execution result metadata for task_id, if completed."""
        if self.runtime.task_executor is None:
            return None
        return self.runtime.task_executor.get_result(task_id)

    def cancel_task(
        self, task_id: str, reason: str = "Cancelled by MeshClient"
    ) -> bool:
        """Cancel a pending, undispatched task.

        Running remote work cannot be stopped.
        """
        if self.runtime.task_executor is None:
            return False
        return self.runtime.task_executor.cancel_task(task_id, reason=reason)

    def list_peers(self) -> list[dict[str, Any]]:
        """Return snapshots of all peers currently in the peer registry."""
        return self.runtime.peer_registry.get_all_peers(as_dicts=True)

    def get_metrics(self) -> dict[str, Any]:
        """Return current local resource metrics, gossip stats, and peer/task counts."""
        snapshot = self.runtime.resource_state.get("snapshot")
        return {
            "node_id": self.node_id,
            "cpu_percent": self.runtime.cpu_state.get("cpu_percent"),
            "ram_percent": getattr(snapshot, "ram_percent", None),
            "ram_total_mb": getattr(snapshot, "ram_total_mb", None),
            "ram_available_mb": getattr(snapshot, "ram_available_mb", None),
            "gossip": self.runtime.gossip_engine.status_summary(),
            "latest_sample": self.runtime.record_metrics_snapshot(),
        }

    def get_scheduler_decisions(self) -> list[dict[str, Any]]:
        """Return recent scheduler decision logs."""
        if self.runtime.task_executor is None:
            return []
        return self.runtime.task_executor.scheduler_decisions

    def get_events(
        self,
        *,
        category: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Return recent structured runtime events."""
        return self.runtime.event_log.list_events(category=category, limit=limit)
