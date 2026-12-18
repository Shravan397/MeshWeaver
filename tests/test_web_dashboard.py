"""Authenticated browser dashboard API and distributed submission integration."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from meshweaver import __main__ as app
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.tcp import (
    MeshWeaverTCPClient,
    MeshWeaverTCPConnection,
    MeshWeaverTCPServer,
)
from meshweaver.tasks.demo_workloads import build_workload_payload
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.task import TaskStatus
from meshweaver.web_dashboard import DASHBOARD_HTML, WebDashboard

TOKEN = "meshweaver-dashboard-integration-token-32-bytes"


def _json(response: tuple[int, str, bytes]) -> dict:
    return json.loads(response[2])


def test_workload_validation_maps_function_arguments_to_engine_payload() -> None:
    assert build_workload_payload(
        "matrix_multiply",
        [],
        {"left": [[1, 2], [3, 4]], "right": [[5], [6]]},
    ) == (
        "matrix_multiply",
        {"left": [[1, 2], [3, 4]], "right": [[5], [6]]},
    )

    with pytest.raises(ValueError, match="incompatible"):
        build_workload_payload(
            "matrix_multiply",
            [],
            {"left": [[1, 2]], "right": [[3, 4]]},
        )
    with pytest.raises(ValueError, match="unexpected keyword"):
        build_workload_payload("sum_numbers", [], {"numbers": [1], "code": "x"})
    with pytest.raises(ValueError, match="Unsupported"):
        build_workload_payload("python", [], {})


def test_dashboard_requires_loopback_and_strong_token() -> None:
    executor = TaskExecutor("node-a", Mock(), PeerRegistry())
    with pytest.raises(ValueError, match="loopback"):
        WebDashboard("node-a", executor, PeerRegistry(), TOKEN, host="0.0.0.0")
    with pytest.raises(ValueError, match="32 UTF-8 bytes"):
        WebDashboard("node-a", executor, PeerRegistry(), "short")


def test_api_rejects_unauthorized_invalid_and_workerless_submissions() -> None:
    async def run() -> None:
        registry = PeerRegistry()
        executor = TaskExecutor("node-a", Mock(), registry)
        dashboard = WebDashboard("node-a", executor, registry, TOKEN)

        unauthorized = await dashboard._route("GET", "/api/state", {}, b"")
        assert unauthorized[0] == 401

        headers = {
            "authorization": f"Bearer {TOKEN}",
            "content-type": "application/json",
        }
        invalid = await dashboard._route(
            "POST",
            "/api/tasks",
            headers,
            json.dumps(
                {"workload": "sum_numbers", "args": [], "kwargs": {"numbers": "bad"}}
            ).encode(),
        )
        assert invalid[0] == 422
        assert executor.task_queue.get_all_tasks() == []

        no_worker = await dashboard._route(
            "POST",
            "/api/tasks",
            headers,
            json.dumps(
                {"workload": "sum_numbers", "args": [], "kwargs": {"numbers": [1]}}
            ).encode(),
        )
        assert no_worker[0] == 503
        assert "No eligible remote worker" in _json(no_worker)["error"]
        assert executor.task_queue.get_all_tasks() == []

    asyncio.run(run())


def test_browser_dashboard_submission_executes_on_remote_node_and_returns_result() -> (
    None
):
    async def run() -> None:
        coordinator_node = SimpleNamespace(node_id="node-a")
        worker_node = SimpleNamespace(node_id="node-d")
        coordinator_registry = PeerRegistry()
        worker_registry = PeerRegistry()
        coordinator_client = MeshWeaverTCPClient()
        worker_client = MeshWeaverTCPClient()
        coordinator_executor = TaskExecutor(
            "node-a",
            Mock(),
            coordinator_registry,
            tcp_client=coordinator_client,
        )
        worker_executor = TaskExecutor(
            "node-d",
            Mock(),
            worker_registry,
            tcp_client=worker_client,
        )
        dashboard = WebDashboard(
            "node-a",
            coordinator_executor,
            coordinator_registry,
            TOKEN,
        )
        task_ref: dict[str, object] = {}
        executed_nodes: list[str] = []
        completed = asyncio.Event()

        original_execute = worker_executor.execute_assigned_task

        async def record_worker_execution(message):
            executed_nodes.append(worker_executor.node_id)
            return await original_execute(message)

        worker_executor.execute_assigned_task = record_worker_execution

        async def coordinator_handler(
            message, connection: MeshWeaverTCPConnection
        ) -> None:
            await app.handle_tcp_message(
                message,
                connection,
                coordinator_node,
                coordinator_registry,
                coordinator_executor,
                coordinator_client,
                Mock(),
            )
            task = task_ref.get("task")
            if task is not None and task.status in {
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
            }:
                completed.set()

        async def worker_handler(message, connection: MeshWeaverTCPConnection) -> None:
            await app.handle_tcp_message(
                message,
                connection,
                worker_node,
                worker_registry,
                worker_executor,
                worker_client,
                Mock(),
            )

        coordinator_server = MeshWeaverTCPServer("127.0.0.1", 0, coordinator_handler)
        worker_server = MeshWeaverTCPServer("127.0.0.1", 0, worker_handler)
        await coordinator_server.start()
        await worker_server.start()
        try:
            coordinator_address = coordinator_server.address
            worker_address = worker_server.address
            assert coordinator_address is not None
            assert worker_address is not None
            coordinator_registry.register_peer(
                "node-d",
                "127.0.0.1",
                9304,
                status=PeerStatus.ACTIVE,
                cpu_percent=2.0,
                tcp_port=worker_address[1],
            )
            worker_registry.register_peer(
                "node-a",
                "127.0.0.1",
                9300,
                status=PeerStatus.ACTIVE,
                cpu_percent=5.0,
                tcp_port=coordinator_address[1],
            )

            response = await dashboard._route(
                "POST",
                "/api/tasks",
                {
                    "authorization": f"Bearer {TOKEN}",
                    "content-type": "application/json",
                },
                json.dumps(
                    {
                        "workload": "sum_numbers",
                        "args": [],
                        "kwargs": {"numbers": [12, 24, 36]},
                        "worker_id": "node-d",
                    }
                ).encode(),
            )
            assert response[0] == 201
            task_id = _json(response)["task_id"]
            task = coordinator_executor.task_queue.get_task(task_id)
            assert task is not None
            task_ref["task"] = task

            dispatched = await coordinator_executor.dispatch_next()
            assert dispatched is not None
            assert dispatched[1] == "node-d"
            await asyncio.wait_for(completed.wait(), timeout=5.0)

            assert executed_nodes == ["node-d"]
            assert task.status == TaskStatus.COMPLETED
            detail = await dashboard._route(
                "GET",
                f"/api/tasks/{task_id}",
                {"authorization": f"Bearer {TOKEN}"},
                b"",
            )
            result = _json(detail)
            assert result["worker_id"] == "node-d"
            assert result["result"] == {"sum": 72}
            assert result["attempts"] == 1
            assert result["execution_duration_seconds"] >= 0
            assert result["kwargs"] == {"numbers": [12, 24, 36]}

            state = _json(
                await dashboard._route(
                    "GET",
                    "/api/state",
                    {"authorization": f"Bearer {TOKEN}"},
                    b"",
                )
            )
            assert state["stats"]["completed"] == 1, state
            assert state["tasks"][0]["task_id"] == task_id
            assert state["tasks"][0]["worker_id"] == "node-d"
        finally:
            await coordinator_server.close()
            await worker_server.close()

    asyncio.run(run())


def test_dashboard_page_exposes_submit_navigation_and_task_details_route() -> None:
    assert "Submit Task" in DASHBOARD_HTML
    assert "Execution worker" in DASHBOARD_HTML
    assert "/api/tasks/" in DASHBOARD_HTML
    for section in (
        "Network Topology",
        "Node Details",
        "Scheduler",
        "Resource Monitoring",
        "Network Events",
        "Fault Tolerance",
        "Security",
        "Configuration",
        "System Information",
    ):
        assert section in DASHBOARD_HTML


def test_dashboard_new_workloads_and_control_endpoints() -> None:
    assert build_workload_payload("fibonacci", [], {"n": 25}) == (
        "fibonacci",
        {"n": 25},
    )
    assert build_workload_payload(
        "data_processing", [], {"values": [1, 2, 3], "operation": "summary"}
    ) == ("data_processing", {"values": [1, 2, 3], "operation": "summary"})
    assert build_workload_payload(
        "batch_compute", [], {"items": [2, 4], "operation": "square"}
    ) == ("batch_compute", {"items": [2, 4], "operation": "square"})

    async def run() -> None:
        registry = PeerRegistry()
        registry.register_peer(
            "worker-1",
            "127.0.0.1",
            9101,
            status=PeerStatus.ACTIVE,
            cpu_percent=12.0,
        )
        executor = TaskExecutor("node-api", Mock(), registry)
        dashboard = WebDashboard("node-api", executor, registry, TOKEN)
        headers = {"authorization": f"Bearer {TOKEN}"}

        for endpoint in (
            "/api/nodes",
            "/api/scheduler",
            "/api/events",
            "/api/metrics",
            "/api/security",
            "/api/config",
            "/api/system",
        ):
            status, _, body = await dashboard._route("GET", endpoint, headers, b"")
            assert status == 200, (endpoint, body)

        created = await dashboard._route(
            "POST",
            "/api/tasks",
            {**headers, "content-type": "application/json"},
            json.dumps(
                {
                    "workload": "fibonacci",
                    "args": [],
                    "kwargs": {"n": 15},
                    "name": "dash-fib-15",
                    "timeout_seconds": 12.0,
                }
            ).encode(),
        )
        assert created[0] == 201
        task_id = _json(created)["task_id"]
        assert _json(created)["name"] == "dash-fib-15"

        cancelled = await dashboard._route(
            "POST",
            f"/api/tasks/{task_id}/cancel",
            headers,
            b"{}",
        )
        assert cancelled[0] == 200
        assert _json(cancelled)["status"] == "CANCELLED"

        running = await executor.submit_task("echo", {"message": "already assigned"})
        assert await executor.dispatch_next() is not None
        denied = await dashboard._route(
            "POST",
            f"/api/tasks/{running.task_id}/cancel",
            headers,
            b"{}",
        )
        assert denied[0] == 422
        assert "remote execution cannot be interrupted" in _json(denied)["error"]

    asyncio.run(run())


def test_real_http_dashboard_submit_executes_on_remote_runtime() -> None:
    import urllib.request

    from meshweaver.config import NodeConfig
    from meshweaver.node import Node
    from meshweaver.runtime import MeshWeaverRuntime

    def reserve_udp() -> int:
        import socket

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind(("127.0.0.1", 0))
            return int(s.getsockname()[1])

    async def run() -> None:
        w_port = reserve_udp()
        c_port = reserve_udp()
        worker = MeshWeaverRuntime(
            NodeConfig(
                listen_host="127.0.0.1",
                listen_port=w_port,
                heartbeat_interval_seconds=0.4,
                heartbeat_timeout_seconds=10.0,
                gossip_interval_seconds=0.4,
            ),
            node=Node(node_id="http-worker"),
        )
        coordinator = MeshWeaverRuntime(
            NodeConfig(
                listen_host="127.0.0.1",
                listen_port=c_port,
                bootstrap_peers=[("127.0.0.1", w_port)],
                heartbeat_interval_seconds=0.4,
                heartbeat_timeout_seconds=10.0,
                gossip_interval_seconds=0.4,
                role="coordinator",
            ),
            node=Node(node_id="http-coordinator"),
            send_ping=True,
            web_dashboard_token=TOKEN,
            web_dashboard_port=0,
        )
        await worker.start()
        await coordinator.start()
        try:
            url = coordinator.dashboard_url
            assert url is not None

            def http_call(
                path: str, method: str = "GET", payload: dict | None = None
            ) -> dict:
                data = json.dumps(payload).encode() if payload is not None else None
                headers = {"Authorization": f"Bearer {TOKEN}"}
                if data is not None:
                    headers["Content-Type"] = "application/json"
                req = urllib.request.Request(
                    url + path, data=data, headers=headers, method=method
                )
                with urllib.request.urlopen(req, timeout=5.0) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            deadline = asyncio.get_running_loop().time() + 10.0
            while asyncio.get_running_loop().time() < deadline:
                state = await asyncio.to_thread(http_call, "/api/state")
                if state["eligible_workers"]:
                    break
                await asyncio.sleep(0.15)
            assert state["eligible_workers"], "Worker did not become eligible in time"

            created = await asyncio.to_thread(
                http_call,
                "/api/tasks",
                "POST",
                {
                    "workload": "matrix_multiply",
                    "args": [],
                    "kwargs": {
                        "left": [[1, 2], [3, 4]],
                        "right": [[5, 6], [7, 8]],
                    },
                    "name": "http-e2e-matrix",
                },
            )
            task_id = created["task_id"]

            detail = {}
            deadline = asyncio.get_running_loop().time() + 10.0
            while asyncio.get_running_loop().time() < deadline:
                detail = await asyncio.to_thread(http_call, f"/api/tasks/{task_id}")
                if detail["status"] == "COMPLETED":
                    break
                await asyncio.sleep(0.15)

            assert detail["status"] == "COMPLETED"
            assert detail["worker_id"] == "http-worker"
            assert detail["result"]["product"] == [[19, 22], [43, 50]]
            stages = [item["stage"] for item in detail["lifecycle_history"]]
            assert "SUBMITTED" in stages
            assert "SCHEDULED" in stages
            assert "COMPLETED" in stages
        finally:
            await coordinator.stop()
            await worker.stop()

    asyncio.run(run())
