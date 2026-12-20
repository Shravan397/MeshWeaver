"""Verify a real MeshWeaver cluster using independent Python node processes.

Run from the repository root:
    python scripts/dev/verify_10_node_cluster.py

The verifier reuses the process and port helpers from the existing cluster
acceptance script. It retains stdout logs and writes JSON/Markdown observations
outside the repository unless --report-dir is supplied.
"""

from __future__ import annotations

import argparse
import ast
import base64
import json
import os
import re
import secrets
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
SOURCE_DIR = PROJECT_ROOT / "src"
for import_path in (str(SCRIPT_DIR), str(SOURCE_DIR)):
    if import_path not in sys.path:
        sys.path.insert(0, import_path)

from run_meshweaver_cluster_acceptance import (  # noqa: E402
    HOST,
    NodeProcess,
    reserve_udp_ports,
    start_node,
    wait_until,
)

from meshweaver.network.protocol import (  # noqa: E402
    Message,
    create_find_node_message,
    decode_message,
    encode_message,
)

RESOURCE_PATTERN = re.compile(
    r"Resource update from (?P<peer>node-[\w-]+): "
    r"CPU (?P<cpu>[\d.]+)%, RAM (?P<ram>[\d.]+)%, "
    r"available (?P<available>[\d.]+) MB / (?P<total>[\d.]+) MB total, "
    r"active tasks (?P<active>\d+), timestamp (?P<timestamp>\S+)"
)
ASSIGNMENT_PATTERN = re.compile(
    r"Task assignment (?P<task>[\w-]+): worker=(?P<worker>node-[\w-]+) "
    r"attempt=(?P<attempt>\d+)"
)
RESULT_PATTERN = re.compile(
    r"TCP TASK_RESULT accepted for task (?P<task>[\w-]+) "
    r"from (?P<worker>node-[\w-]+): status=(?P<status>\w+), "
    r"assignment attempt (?P<attempt>\d+) "
    r"\(execution (?P<duration>[\d.]+)s\): (?P<result>.*)"
)
DASHBOARD_NODE_PATTERN = re.compile(r"^\s*NODE\s+(node-[\w-]+)\s*$", re.MULTILINE)
DASHBOARD_PEERS_PATTERN = re.compile(
    r"PEERS\s+(?P<active>\d+) active / (?P<known>\d+) known\s+"
    r"\((?P<inactive>\d+) inactive\)"
)
DASHBOARD_TASKS_PATTERN = re.compile(
    r"TASKS\s+(?P<pending>\d+) pending\s+\|\s+(?P<running>\d+) running\s+"
    r"\|\s+(?P<completed>\d+) done\s+\|\s+(?P<failed>\d+) failed"
)
DASHBOARD_RESOURCES_PATTERN = re.compile(
    r"CPU\s+\[[#?=-]+\]\s+(?P<cpu>[\d.]+%|N/A)\s+"
    r"RAM\s+\[[#?=-]+\]\s+(?P<ram>[\d.]+%|N/A)"
)
DHT_COUNT_PATTERN = re.compile(r"DHT lookup completed: (\d+) peers,")
BROWSER_DASHBOARD_PATTERN = re.compile(
    r"Browser dashboard listening at (http://127\.0\.0\.1:\d+)"
)


def _recv_exact(sock: socket.socket, length: int) -> bytes:
    chunks: list[bytes] = []
    remaining = length
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise ConnectionError("Unexpected EOF reading WebSocket frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _read_ws_state_frame(
    dashboard_url: str, token: str, timeout: float = 10.0
) -> dict[str, Any]:
    parsed = urlsplit(dashboard_url)
    host = parsed.hostname or HOST
    port = parsed.port or 8765
    ws_key = base64.b64encode(os.urandom(16)).decode("ascii")
    request = (
        f"GET /ws?token={token} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {ws_key}\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n"
    ).encode("ascii")
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(request)
        header_buf = bytearray()
        while b"\r\n\r\n" not in header_buf:
            chunk = sock.recv(1024)
            if not chunk:
                raise ConnectionError("WebSocket handshake closed before completion")
            header_buf.extend(chunk)
        header_end = header_buf.index(b"\r\n\r\n") + 4
        headers_text = bytes(header_buf[:header_end]).decode("ascii", errors="replace")
        if "101 Switching Protocols" not in headers_text:
            raise AssertionError(
                f"Expected WebSocket 101 handshake, got: {headers_text}"
            )
        leftover = bytes(header_buf[header_end:])

        def next_bytes(n: int) -> bytes:
            nonlocal leftover
            if len(leftover) >= n:
                out = leftover[:n]
                leftover = leftover[n:]
                return out
            need = n - len(leftover)
            out = leftover + _recv_exact(sock, need)
            leftover = b""
            return out

        first, second = next_bytes(2)
        opcode = first & 0x0F
        if opcode != 0x1:
            raise AssertionError(f"Expected text WebSocket opcode 0x1, got {opcode}")
        length = second & 0x7F
        if length == 126:
            length = struct.unpack("!H", next_bytes(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", next_bytes(8))[0]
        payload = next_bytes(length)
        return json.loads(payload.decode("utf-8"))


def verify_browser_dashboard(
    dashboard_url: str,
    token: str,
    bootstrap_id: str,
    expected_nodes: int,
    timeout: float,
) -> dict[str, Any]:
    """Verify the authenticated Browser Control Center on the live 10-node cluster."""

    def api_request(
        path: str,
        method: str = "GET",
        payload: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> tuple[int, dict[str, Any]]:
        headers: dict[str, str] = {}
        if auth:
            headers["Authorization"] = f"Bearer {token}"
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            dashboard_url + path, data=body, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    unauth_status, _ = api_request("/api/state", auth=False)
    auth_ok = unauth_status == 401

    state_status, state_data = api_request("/api/state")
    endpoint_checks: dict[str, bool] = {}
    for ep in (
        "/api/nodes",
        "/api/scheduler",
        "/api/metrics",
        "/api/security",
        "/api/events",
        "/api/config",
        "/api/system",
    ):
        ep_status, ep_body = api_request(ep)
        endpoint_checks[ep] = ep_status == 200 and isinstance(ep_body, dict)

    ws_frame = _read_ws_state_frame(dashboard_url, token, timeout=10.0)
    ws_data = ws_frame.get("data", {})
    ws_overview = ws_data.get("overview_metrics", {})
    ws_ok = (
        ws_frame.get("type") == "state"
        and ws_data.get("node_id") == bootstrap_id
        and ws_overview.get("known_nodes", 0) >= expected_nodes
    )

    eligible_workers = state_data.get("eligible_workers", [])
    eligible_ids = [
        item["node_id"]
        for item in eligible_workers
        if isinstance(item, dict) and item.get("node_id")
    ]

    submissions: list[tuple[str, dict[str, Any], str | None, Any]] = [
        (
            "matrix_multiply",
            {"left": [[1, 2], [3, 4]], "right": [[5, 6], [7, 8]]},
            None,
            lambda res: (
                isinstance(res, dict) and res.get("product") == [[19, 22], [43, 50]]
            ),
        ),
        (
            "primes_up_to",
            {"limit": 100},
            None,
            lambda res: (
                isinstance(res, dict)
                and res.get("count") == 25
                and res.get("primes", [None])[-1] == 97
            ),
        ),
        (
            "fibonacci",
            {"n": 20},
            None,
            lambda res: isinstance(res, dict) and res.get("fibonacci") == 6765,
        ),
        (
            "data_processing",
            {"values": [10, 20, 30, 40], "operation": "summary"},
            None,
            lambda res: (
                isinstance(res, dict)
                and res.get("operation") == "summary"
                and float(res.get("sum", -1)) == 100.0
                and res.get("mean") == 25.0
            ),
        ),
        (
            "bounded_compute",
            {"start": 0, "end": 100000},
            None,
            lambda res: (
                isinstance(res, dict)
                and res.get("sum_of_squares_plus_n") == 333343333400000
            ),
        ),
        (
            "batch_compute",
            {"items": [2, 3, 4, 5], "operation": "square"},
            None,
            lambda res: isinstance(res, dict) and res.get("results") == [4, 9, 16, 25],
        ),
    ]

    pending_submissions: list[tuple[int, dict[str, Any], Any, str]] = []
    for workload, kwargs, target_worker, validator in submissions:
        req_payload: dict[str, Any] = {
            "workload": workload,
            "args": [],
            "kwargs": kwargs,
            "name": f"verify-{workload}",
        }
        if target_worker is not None:
            req_payload["worker_id"] = target_worker
        post_status, post_body = api_request(
            "/api/tasks",
            method="POST",
            payload=req_payload,
        )
        pending_submissions.append((post_status, post_body, validator, workload))

    details_by_id: dict[str, dict[str, Any]] = {}
    deadline = time.monotonic() + min(timeout, 40.0)
    for post_status, post_body, _validator, _workload in pending_submissions:
        task_id = post_body.get("task_id")
        if post_status != 201 or not task_id:
            continue
        while time.monotonic() < deadline:
            detail_status, detail_body = api_request(f"/api/tasks/{task_id}")
            if detail_status == 200:
                details_by_id[task_id] = detail_body
                if detail_body.get("status") in {"COMPLETED", "FAILED", "EXPIRED"}:
                    break
            time.sleep(0.15)

    # Also verify explicit worker targeting against a second eligible cluster peer.
    used_workers = {
        detail.get("worker_id")
        for detail in details_by_id.values()
        if detail.get("worker_id")
    }
    second_worker = next(
        (wid for wid in eligible_ids if wid not in used_workers),
        eligible_ids[0] if eligible_ids else None,
    )
    targeted_status, targeted_body = api_request(
        "/api/tasks",
        method="POST",
        payload={
            "workload": "factorial",
            "args": [10],
            "kwargs": {},
            "name": "verify-factorial-targeted",
            **({"worker_id": second_worker} if second_worker else {}),
        },
    )
    pending_submissions.append(
        (
            targeted_status,
            targeted_body,
            lambda res: isinstance(res, dict) and res.get("factorial") == 3628800,
            "factorial",
        )
    )
    if targeted_status == 201 and targeted_body.get("task_id"):
        tid = targeted_body["task_id"]
        while time.monotonic() < deadline:
            d_status, d_body = api_request(f"/api/tasks/{tid}")
            if d_status == 200:
                details_by_id[tid] = d_body
                if d_body.get("status") in {"COMPLETED", "FAILED", "EXPIRED"}:
                    break
            time.sleep(0.15)

    _, scheduler_snapshot = api_request("/api/scheduler")
    decisions_by_task = {
        item.get("task_id"): item
        for item in scheduler_snapshot.get("decisions", [])
        if isinstance(item, dict) and item.get("task_id")
    }

    submitted_tasks: list[dict[str, Any]] = []
    for post_status, post_body, validator, workload in pending_submissions:
        task_id = post_body.get("task_id")
        detail = details_by_id.get(task_id, {}) if task_id else {}
        stages = [item.get("stage") for item in detail.get("lifecycle_history", [])]
        decision = decisions_by_task.get(task_id, {}) if task_id else {}
        worker_id = detail.get("worker_id")
        result_val = detail.get("result")
        submitting_node = post_body.get("submitting_node")
        task_ok = bool(
            post_status == 201
            and submitting_node == bootstrap_id
            and detail.get("status") == "COMPLETED"
            and worker_id
            and worker_id != bootstrap_id
            and decision.get("selected_worker_id") == worker_id
            and bool(decision.get("reason"))
            and all(
                stage in stages
                for stage in (
                    "CREATED",
                    "SUBMITTED",
                    "QUEUED",
                    "SCHEDULED",
                    "ASSIGNED",
                    "COMPLETED",
                )
            )
            and validator(result_val)
        )
        submitted_tasks.append(
            {
                "task_id": task_id,
                "workload": workload,
                "post_status": post_status,
                "status": detail.get("status"),
                "submitting_node": submitting_node,
                "worker_id": worker_id,
                "scheduler_reason": decision.get("reason"),
                "lifecycle_stages": stages,
                "result": result_val,
                "valid": task_ok,
            }
        )

    weighted_selection_checks: list[dict[str, Any]] = []
    for task in submitted_tasks:
        decision = decisions_by_task.get(task["task_id"], {})
        worker_scores = decision.get("worker_scores", [])
        eligible_scores = [
            score
            for score in worker_scores
            if isinstance(score, dict)
            and score.get("eligible") is True
            and isinstance(score.get("total_score"), (int, float))
            and not isinstance(score.get("total_score"), bool)
        ]
        selected_score = next(
            (
                score
                for score in eligible_scores
                if score.get("node_id") == decision.get("selected_worker_id")
            ),
            None,
        )
        selected_total = (
            selected_score.get("total_score") if selected_score is not None else None
        )
        minimum_total = (
            min(score["total_score"] for score in eligible_scores)
            if eligible_scores
            else None
        )
        resource_fields = (
            "cpu_percent",
            "ram_percent",
            "ram_total_mb",
            "ram_available_mb",
            "active_tasks",
            "local_assigned_tasks",
            "freshness_age_seconds",
        )
        component_fields = (
            "cpu_load_component",
            "memory_pressure_component",
            "memory_availability_component",
            "queue_load_component",
        )
        selected_resources = (
            {field: selected_score.get(field) for field in resource_fields}
            if selected_score is not None
            else {}
        )
        selected_components = (
            {field: selected_score.get(field) for field in component_fields}
            if selected_score is not None
            else {}
        )
        resource_inputs_valid = bool(
            selected_score is not None
            and all(
                isinstance(selected_score.get(field), (int, float))
                and not isinstance(selected_score.get(field), bool)
                for field in (
                    "cpu_percent",
                    "ram_percent",
                    "ram_total_mb",
                    "ram_available_mb",
                    "freshness_age_seconds",
                )
            )
            and isinstance(selected_score.get("active_tasks"), int)
            and not isinstance(selected_score.get("active_tasks"), bool)
            and isinstance(selected_score.get("local_assigned_tasks"), int)
            and not isinstance(selected_score.get("local_assigned_tasks"), bool)
            and all(
                isinstance(selected_score.get(field), (int, float))
                and not isinstance(selected_score.get(field), bool)
                for field in component_fields
            )
        )
        selection_valid = bool(
            task["valid"]
            and selected_score is not None
            and decision.get("selected_worker_id") == task["worker_id"]
            and selected_total == decision.get("selected_score") == minimum_total
            and resource_inputs_valid
        )
        weighted_selection_checks.append(
            {
                "task_id": task["task_id"],
                "selected_worker_id": decision.get("selected_worker_id"),
                "selected_score": decision.get("selected_score"),
                "minimum_eligible_score": minimum_total,
                "eligible_score_count": len(eligible_scores),
                "selected_worker_resources": selected_resources,
                "selected_score_components": selected_components,
                "valid": selection_valid,
            }
        )

    completion_frame = _read_ws_state_frame(dashboard_url, token, timeout=10.0)
    completion_data = completion_frame.get("data", {})
    websocket_completed_ids = {
        item.get("task_id")
        for item in completion_data.get("tasks", [])
        if isinstance(item, dict) and item.get("status") == "COMPLETED"
    }
    submitted_task_ids = {
        item["task_id"] for item in submitted_tasks if item.get("task_id")
    }
    websocket_task_completion_ok = bool(
        completion_frame.get("type") == "state"
        and submitted_task_ids
        and submitted_task_ids.issubset(websocket_completed_ids)
    )

    displayed_nodes = state_data.get("all_nodes", [])
    nodes_with_live_resources = [
        item
        for item in displayed_nodes
        if isinstance(item, dict)
        and item.get("status") == "active"
        and isinstance(item.get("cpu_percent"), (int, float))
        and isinstance(item.get("ram_percent"), (int, float))
    ]
    dashboard_live_nodes_ok = (
        len(displayed_nodes) >= expected_nodes
        and len(nodes_with_live_resources) >= expected_nodes
    )

    remote_workers = {
        item["worker_id"] for item in submitted_tasks if item.get("worker_id")
    }
    expected_submission_count = len(pending_submissions)
    overview = state_data.get("overview_metrics", {})
    cluster_nodes_seen = overview.get("known_nodes", 0)
    online_nodes_seen = overview.get("online_nodes", 0)
    live_resources_ok = (
        overview.get("cpu_percent") is not None
        and overview.get("ram_percent") is not None
    )
    all_tasks_valid = len(submitted_tasks) == expected_submission_count and all(
        item["valid"] for item in submitted_tasks
    )
    dashboard_ok = bool(
        auth_ok
        and state_status == 200
        and state_data.get("node_id") == bootstrap_id
        and cluster_nodes_seen >= expected_nodes
        and online_nodes_seen >= expected_nodes
        and dashboard_live_nodes_ok
        and live_resources_ok
        and all(endpoint_checks.values())
        and ws_ok
        and websocket_task_completion_ok
        and all_tasks_valid
        and len(weighted_selection_checks) == expected_submission_count
        and all(item["valid"] for item in weighted_selection_checks)
        and len(remote_workers) >= 2
    )
    return {
        "status": "PASS" if dashboard_ok else "FAIL",
        "dashboard_url": dashboard_url,
        "auth_rejected_anonymous_401": auth_ok,
        "state_status": state_status,
        "cluster_nodes_seen": cluster_nodes_seen,
        "online_nodes_seen": online_nodes_seen,
        "displayed_nodes_with_live_resources": len(nodes_with_live_resources),
        "eligible_workers_count": len(state_data.get("eligible_workers", [])),
        "weighted_scheduling_verified": bool(weighted_selection_checks)
        and all(item["valid"] for item in weighted_selection_checks),
        "weighted_selection_checks": weighted_selection_checks,
        "live_resources_ok": live_resources_ok,
        "endpoint_checks": endpoint_checks,
        "websocket_verified": ws_ok,
        "websocket_task_completion_verified": websocket_task_completion_ok,
        "websocket_completed_task_ids": sorted(websocket_completed_ids),
        "submitted_tasks": submitted_tasks,
        "distinct_remote_workers": sorted(remote_workers),
        "summary": (
            f"Browser Control Center at {dashboard_url}: auth 401/200 OK, "
            f"WebSocket OK, {cluster_nodes_seen} cluster nodes visible, "
            f"{len(nodes_with_live_resources)} with live resources, "
            f"{sum(1 for item in submitted_tasks if item['valid'])}/"
            f"{expected_submission_count} submitted tasks completed remotely across "
            f"{len(remote_workers)} distinct workers; weighted-score checks "
            f"{sum(item['valid'] for item in weighted_selection_checks)}/"
            f"{len(weighted_selection_checks)}, WebSocket task completion "
            f"{websocket_task_completion_ok}"
        ),
    }


def build_workloads(index: int) -> list[tuple[str, dict[str, Any]]]:
    """Return small real workloads covering arithmetic, CPU, and elapsed time."""
    numbers = [index, index + 1, index + 2]
    cpu_workloads = (
        ("bounded_compute", {"start": 0, "end": 100000}),
        ("primes_up_to", {"limit": 10000}),
        ("delay", {"seconds": 0.6}),
    )
    return [("sum", {"numbers": numbers}), cpu_workloads[(index - 1) % 3]]


class ProbeClient:
    """Keep one verifier endpoint open and answer node heartbeat probes."""

    def __init__(self, probe_id: str) -> None:
        self.probe_id = probe_id
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if hasattr(socket, "SIO_UDP_CONNRESET"):
            self.socket.ioctl(socket.SIO_UDP_CONNRESET, False)
        self.socket.bind((HOST, 0))
        self.socket.settimeout(0.2)

    def exchange(
        self,
        port: int,
        message: Message,
        response_type: str,
        timeout: float,
    ) -> Message | None:
        deadline = time.monotonic() + timeout
        self.socket.sendto(encode_message(message), (HOST, port))
        while time.monotonic() < deadline:
            try:
                packet, address = self.socket.recvfrom(65507)
            except (TimeoutError, ConnectionResetError):
                continue
            except OSError:
                return None
            try:
                response = decode_message(packet)
            except ValueError:
                continue
            if response.type == "PING":
                pong = Message(
                    type="PONG",
                    sender_id=self.probe_id,
                    message_id=response.message_id,
                    payload={"ref_id": response.message_id},
                )
                self.socket.sendto(encode_message(pong), address)
                continue
            if response.type == response_type:
                if (
                    response_type == "PONG"
                    and response.payload.get("ref_id") != message.message_id
                ):
                    continue
                if (
                    response_type == "NODES"
                    and response.payload.get("request_id") != message.message_id
                ):
                    continue
                return response
        return None

    def close(self) -> None:
        self.socket.close()


def exchange_udp(
    probe: ProbeClient,
    port: int,
    message: Message,
    response_type: str,
    timeout: float,
) -> Message | None:
    """Send one protocol message and return its matching response, if received."""
    return probe.exchange(port, message, response_type, timeout)


def ping_node(
    probe: ProbeClient,
    port: int,
    probe_id: str,
    timeout: float,
) -> dict[str, Any] | None:
    """Verify a live node through its real UDP PING/PONG handler."""
    ping = Message(
        type="PING",
        sender_id=probe_id,
        payload={"target": f"{HOST}:{port}"},
    )
    started = time.monotonic()
    response = exchange_udp(probe, port, ping, "PONG", timeout)
    if response is None:
        return None
    if response.payload.get("ref_id") != ping.message_id:
        return None
    return {
        "node_id": response.sender_id,
        "udp_port": port,
        "tcp_port": response.payload.get("tcp_port"),
        "cpu_percent": response.payload.get("cpu_percent"),
        "active_tasks": response.payload.get("active_tasks"),
        "rtt_seconds": time.monotonic() - started,
    }


def query_dht(
    probe: ProbeClient,
    port: int,
    node_id: str,
    probe_id: str,
    timeout: float,
) -> list[dict[str, Any]] | None:
    """Ask a running node for its actual Kademlia FIND_NODE response."""
    request = create_find_node_message(
        sender_id=probe_id,
        target_id=node_id,
    )
    response = exchange_udp(probe, port, request, "NODES", timeout)
    if response is None or response.payload.get("request_id") != request.message_id:
        return None
    peers = response.payload.get("nodes")
    return peers if isinstance(peers, list) else None


def tcp_listener_responds(port: Any, timeout: float) -> bool:
    """Confirm a node's advertised TCP listener accepts a real connection."""
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        return False
    try:
        with socket.create_connection((HOST, port), timeout=timeout):
            return True
    except OSError:
        return False


def parse_assignments(text: str) -> dict[str, list[dict[str, Any]]]:
    assignments: dict[str, list[dict[str, Any]]] = {}
    for line in text.splitlines():
        match = ASSIGNMENT_PATTERN.search(line)
        if match is None:
            continue
        assignments.setdefault(match.group("task"), []).append(
            {
                "worker_id": match.group("worker"),
                "attempt": int(match.group("attempt")),
            }
        )
    return assignments


def parse_results(text: str) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        match = RESULT_PATTERN.search(line)
        if match is None:
            continue
        raw_result = match.group("result")
        try:
            result: Any = ast.literal_eval(raw_result)
        except (ValueError, SyntaxError):
            result = raw_result
        results[match.group("task")] = {
            "worker_id": match.group("worker"),
            "status": match.group("status"),
            "attempt": int(match.group("attempt")),
            "execution_duration_seconds": float(match.group("duration")),
            "result": result,
        }
    return results


def parse_enqueued_tasks(
    nodes: list[NodeProcess],
) -> dict[str, dict[str, Any]]:
    tasks: dict[str, dict[str, Any]] = {}
    for node in nodes:
        for line in node.log_text().splitlines():
            match = re.search(
                r"Enqueued initial task ([\w-]+) \(([^)]+)\)",
                line,
            )
            if match is not None:
                tasks[match.group(1)] = {
                    "submitter_process": node.name,
                    "task_type": match.group(2),
                }
    return tasks


def parse_resource_updates(text: str) -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    for line in text.splitlines():
        match = RESOURCE_PATTERN.search(line)
        if match is None:
            continue
        values = match.groupdict()
        try:
            timestamp = datetime.fromisoformat(
                values["timestamp"].replace("Z", "+00:00")
            )
        except ValueError:
            continue
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            continue
        age_seconds = (
            datetime.now(timezone.utc) - timestamp.astimezone(timezone.utc)
        ).total_seconds()
        observations.append(
            {
                "peer_id": values["peer"],
                "cpu_percent": float(values["cpu"]),
                "ram_percent": float(values["ram"]),
                "ram_available_mb": float(values["available"]),
                "ram_total_mb": float(values["total"]),
                "active_tasks": int(values["active"]),
                "timestamp": timestamp.isoformat(),
                "age_seconds": age_seconds,
                "fresh": -5 <= age_seconds <= 15,
            }
        )
    return observations


def parse_dashboard(text: str) -> dict[str, Any]:
    node_matches = DASHBOARD_NODE_PATTERN.findall(text)
    peer_matches = list(DASHBOARD_PEERS_PATTERN.finditer(text))
    task_matches = list(DASHBOARD_TASKS_PATTERN.finditer(text))
    resource_matches = list(DASHBOARD_RESOURCES_PATTERN.finditer(text))
    return {
        "node_id": node_matches[-1] if node_matches else None,
        "peers": peer_matches[-1].groupdict() if peer_matches else None,
        "tasks": task_matches[-1].groupdict() if task_matches else None,
        "resources": (
            {
                "cpu_percent": (
                    float(resource_matches[-1].group("cpu")[:-1])
                    if resource_matches[-1].group("cpu") != "N/A"
                    else None
                ),
                "ram_percent": (
                    float(resource_matches[-1].group("ram")[:-1])
                    if resource_matches[-1].group("ram") != "N/A"
                    else None
                ),
            }
            if resource_matches
            else None
        ),
    }


def expected_workload_result(
    task_type: str,
    payload: dict[str, Any],
    actual: Any,
) -> bool:
    """Validate actual result payloads for this verifier's bounded workloads."""
    if task_type == "sum":
        return actual == {"sum": sum(payload["numbers"])}
    if task_type == "bounded_compute":
        start = payload["start"]
        end = payload["end"]
        expected = sum((number * number) + number for number in range(start, end + 1))
        return actual == {
            "start": start,
            "end": end,
            "sum_of_squares_plus_n": expected,
        }
    if task_type == "primes_up_to":
        if isinstance(actual, str):
            match = re.fullmatch(
                r"limit=(\d+), count=(\d+), first=(\d+), last=(\d+)",
                actual,
            )
            return match is not None and tuple(map(int, match.groups())) == (
                payload["limit"],
                1229,
                2,
                9973,
            )
        return (
            isinstance(actual, dict)
            and actual.get("limit") == payload["limit"]
            and actual.get("count") == 1229
            and actual.get("primes", [None])[0] == 2
            and actual.get("primes", [None])[-1] == 9973
        )
    if task_type == "delay":
        return (
            isinstance(actual, dict)
            and actual.get("slept_seconds") == payload["seconds"]
        )
    return False


def task_evidence(
    nodes: list[NodeProcess],
    task_specs: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for node in nodes:
        text = node.log_text()
        assignments = parse_assignments(text)
        results = parse_results(text)
        for task_id, spec in task_specs.items():
            if spec["submitter_process"] != node.name:
                continue
            result = results.get(task_id)
            attempts = assignments.get(task_id, [])
            worker_id = result.get("worker_id") if result else None
            execution_seen = (
                any(
                    f"Task execution started for task {task_id} on worker {worker_id}"
                    in worker.log_text()
                    for worker in nodes
                )
                if worker_id
                else False
            )
            valid = bool(
                result
                and result["status"] == "COMPLETED"
                and worker_id
                and worker_id != spec.get("submitter_node_id")
                and execution_seen
                and expected_workload_result(
                    spec["task_type"],
                    spec["payload"],
                    result["result"],
                )
            )
            evidence.append(
                {
                    "task_id": task_id,
                    "submitting_node": spec.get("submitter_node_id"),
                    "task_type": spec["task_type"],
                    "assigned_worker": worker_id,
                    "attempts": (
                        result["attempt"]
                        if result
                        else max(
                            (item["attempt"] for item in attempts),
                            default=0,
                        )
                    ),
                    "assignment_history": attempts,
                    "final_status": result["status"] if result else "PENDING",
                    "result": result["result"] if result else None,
                    "execution_duration_seconds": (
                        result["execution_duration_seconds"] if result else None
                    ),
                    "error": None
                    if result and result["status"] == "COMPLETED"
                    else (
                        result["result"] if result else "No accepted result observed"
                    ),
                    "remote_worker_execution_verified": execution_seen,
                    "result_valid": valid,
                }
            )
    return evidence


def _has_full_peer_convergence(
    discovery_nodes: list[dict[str, Any]],
    expected_nodes: int,
) -> bool:
    return len(discovery_nodes) == expected_nodes and all(
        item["discovered_peer_count"] >= expected_nodes - 1 for item in discovery_nodes
    )


def wait_for_task_results(
    nodes: list[NodeProcess],
    task_specs: dict[str, dict[str, Any]],
    timeout: float,
    description: str,
) -> None:
    def all_results_seen() -> bool:
        for node in nodes:
            results = parse_results(node.log_text())
            expected_ids = {
                task_id
                for task_id, spec in task_specs.items()
                if spec["submitter_process"] == node.name
            }
            if not expected_ids.issubset(results):
                return False
        return True

    wait_until(all_results_seen, nodes, timeout, description)


def _portable_report_path(path: Path, external_label: str) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return external_label


def markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# MeshWeaver 10-Node Live Verification",
        "",
        f"- Generated: {report['metadata']['generated_at']}",
        (
            f"- Branch / commit: `{report['metadata']['branch']}` / "
            f"`{report['metadata']['commit']}`"
        ),
        f"- Python: `{report['metadata']['python_version']}`",
        f"- Overall: **{report['overall_status']}**",
        f"- Logs: {report['metadata']['log_dir']}",
        "",
        "| Check | Status | Observed |",
        "|---|---|---|",
    ]
    for key in (
        "startup",
        "peer_discovery",
        "heartbeat",
        "gossip",
        "task_execution",
        "worker_distribution",
        "dashboard",
        "terminal_dashboard",
        "worker_failure",
        "bootstrap_failure",
    ):
        section = report[key]
        observed = section.get("summary", "No observation recorded")
        lines.append(
            f"| {key.replace('_', ' ').title()} | {section['status']} | {observed} |"
        )

    lines.extend(
        [
            "",
            "## Nodes",
            "",
            "| Process | PID | UDP | TCP | Node ID |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for node in report["startup"].get("nodes", []):
        lines.append(
            f"| {node['process']} | {node['pid']} | {node['udp_port']} | "
            f"{node.get('tcp_port', 'N/A')} | `{node.get('node_id', 'N/A')}` |"
        )

    lines.extend(
        [
            "",
            "## Peer Discovery and Liveness",
            "",
            "| Node ID | DHT peers | PING responses | TCP listener |",
            "|---|---:|---:|---|",
        ]
    )
    heartbeats = {
        item["node_id"]: item for item in report["heartbeat"].get("nodes", [])
    }
    for view in report["peer_discovery"].get("nodes", []):
        heartbeat = heartbeats.get(view["node_id"], {})
        lines.append(
            f"| `{view['node_id']}` | {view.get('discovered_peer_count', 0)} | "
            f"{heartbeat.get('successful_responses', 0)}/"
            f"{heartbeat.get('attempts', 0)} | "
            f"{'PASS' if heartbeat.get('tcp_listener') else 'FAIL'} |"
        )

    lines.extend(
        [
            "",
            "## Task Results",
            "",
            "| Task ID | Type | Submitter | Worker | Attempts | Status | "
            "Duration (s) | Result valid |",
            "|---|---|---|---|---:|---|---:|---|",
        ]
    )
    for task in report["task_execution"].get("tasks", []):
        duration = task.get("execution_duration_seconds")
        lines.append(
            f"| `{task['task_id']}` | {task['task_type']} | "
            f"`{task.get('submitting_node') or 'N/A'}` | "
            f"`{task.get('assigned_worker') or 'N/A'}` | {task['attempts']} | "
            f"{task['final_status']} | "
            f"{duration if duration is not None else 'N/A'} | "
            f"{task['result_valid']} |"
        )

    lines.extend(
        [
            "",
            "## Worker Distribution",
            "",
            "```json",
            json.dumps(report["worker_distribution"], indent=2),
            "```",
            "",
            "## Failure and Bootstrap Observations",
            "",
            "```json",
            json.dumps(
                {
                    "worker_failure": report["worker_failure"],
                    "bootstrap_failure": report["bootstrap_failure"],
                },
                indent=2,
            ),
            "```",
            "",
            "## Dashboard Observations (Browser & Terminal)",
            "",
            "```json",
            json.dumps(
                {
                    "browser_dashboard": report["dashboard"],
                    "terminal_dashboard": report["terminal_dashboard"],
                },
                indent=2,
            ),
            "```",
            "",
            "## Errors and Warnings",
            "",
        ]
    )
    if report["errors"]:
        lines.extend(f"- ERROR: {error}" for error in report["errors"])
    if report["warnings"]:
        lines.extend(f"- WARNING: {warning}" for warning in report["warnings"])
    if not report["errors"] and not report["warnings"]:
        lines.append("- None observed.")

    lines.extend(
        [
            "",
            "## Repeat Command",
            "",
            "```powershell",
            "python scripts/dev/verify_10_node_cluster.py",
            "```",
            "",
            (
                "The verifier records process logs and stops only child processes "
                "it started. Retries can repeat a task; exactly-once execution is "
                "not claimed."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Launch and verify a real multi-process MeshWeaver cluster, including "
            "DHT, liveness, resource gossip, remote tasks, and controlled failures."
        )
    )
    parser.add_argument("--nodes", type=int, default=10, help="Node count (3-32).")
    parser.add_argument(
        "--timeout",
        type=float,
        default=90.0,
        help="Cluster convergence and task result timeout in seconds.",
    )
    parser.add_argument(
        "--failure-timeout",
        type=float,
        default=75.0,
        help="Time allowed for heartbeat failure detection and retry.",
    )
    parser.add_argument(
        "--failure-delay",
        type=float,
        default=10.0,
        help="Seconds for each controlled in-flight task (maximum 30).",
    )
    parser.add_argument(
        "--failure-tasks",
        type=int,
        default=8,
        help="Concurrent delay tasks used to select a non-bootstrap worker.",
    )
    parser.add_argument(
        "--probe-rounds",
        type=int,
        default=3,
        help="Repeated direct PING probes per node.",
    )
    parser.add_argument(
        "--probe-timeout",
        type=float,
        default=1.0,
        help="Seconds allowed for each direct UDP/TCP probe.",
    )
    parser.add_argument(
        "--report-dir",
        type=Path,
        help="Optional directory for JSON and Markdown reports.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not 3 <= args.nodes <= 32:
        print("ERROR: --nodes must be between 3 and 32", file=sys.stderr)
        return 2
    if (
        args.timeout <= 0
        or args.failure_timeout <= 0
        or not 0 < args.failure_delay <= 30
        or args.failure_tasks < 1
        or args.probe_rounds < 2
        or args.probe_timeout <= 0
    ):
        print(
            "ERROR: all timeouts, rounds, and task counts must be positive",
            file=sys.stderr,
        )
        return 2
    if not (PROJECT_ROOT / "pyproject.toml").is_file():
        print("ERROR: MeshWeaver project files were not found", file=sys.stderr)
        return 2

    log_dir = Path(tempfile.mkdtemp(prefix="meshweaver-10-node-verification-"))
    report_dir = args.report_dir.resolve() if args.report_dir else log_dir
    report_dir.mkdir(parents=True, exist_ok=True)
    ports = reserve_udp_ports(args.nodes + 2)
    nodes: list[NodeProcess] = []
    expected_specs: dict[str, dict[str, Any]] = {}
    probe_id = f"meshweaver-verifier-{uuid.uuid4().hex[:10]}"
    dashboard_token = secrets.token_urlsafe(32)
    dashboard_url: str | None = None
    report: dict[str, Any] = {
        "metadata": {
            "generated_at": datetime.now().astimezone().isoformat(),
            "python_version": sys.version,
            "branch": "UNKNOWN",
            "commit": "UNKNOWN",
            "log_dir": "retained outside repository (not included)",
            "report_dir": _portable_report_path(
                report_dir, "external report directory"
            ),
            "verifier": "scripts/dev/verify_10_node_cluster.py",
            "regression_tests": "NOT RUN by live verifier; run separately",
        },
        "overall_status": "FAIL",
        "startup": {"status": "NOT TESTED", "nodes": []},
        "peer_discovery": {"status": "NOT TESTED", "nodes": []},
        "heartbeat": {"status": "NOT TESTED", "nodes": []},
        "gossip": {"status": "NOT TESTED", "nodes": []},
        "task_execution": {"status": "NOT TESTED", "tasks": []},
        "worker_distribution": {"status": "NOT TESTED", "counts": {}},
        "worker_failure": {"status": "NOT TESTED"},
        "bootstrap_failure": {"status": "NOT TESTED"},
        "dashboard": {"status": "NOT TESTED"},
        "terminal_dashboard": {"status": "NOT TESTED", "nodes": []},
        "errors": [],
        "warnings": [
            (
                "Task retries may execute a function more than once; "
                "exactly-once execution is not claimed."
            )
        ],
    }
    probe: ProbeClient | None = None

    try:
        probe = ProbeClient(probe_id)
        report["metadata"]["branch"] = subprocess.check_output(
            ["git", "-C", str(PROJECT_ROOT), "branch", "--show-current"],
            text=True,
            timeout=5,
        ).strip()
        report["metadata"]["commit"] = subprocess.check_output(
            ["git", "-C", str(PROJECT_ROOT), "rev-parse", "HEAD"],
            text=True,
            timeout=5,
        ).strip()

        print("MESHWEAVER LIVE CLUSTER VERIFICATION")
        print(f"Project: {PROJECT_ROOT}")
        print(
            f"Branch/commit: {report['metadata']['branch']} / "
            f"{report['metadata']['commit']}"
        )
        print(f"Processes: {args.nodes}; logs: {log_dir}")

        for index in range(1, args.nodes + 1):
            node_name = (
                "node-01-bootstrap" if index == 1 else f"node-{index:02d}-worker"
            )
            initial_tasks = build_workloads(index)
            extra_args = (
                ["--web-dashboard", "--dashboard-port", "0"] if index == 1 else None
            )
            extra_env = (
                {"MESHWEAVER_DASHBOARD_TOKEN": dashboard_token} if index == 1 else None
            )
            node = start_node(
                PROJECT_ROOT,
                log_dir,
                node_name,
                ports[index - 1],
                index,
                None if index == 1 else ports[0],
                initial_tasks=initial_tasks,
                extra_args=extra_args,
                extra_env=extra_env,
            )
            nodes.append(node)
            required_markers = [
                "UDP listener started on",
                "TCP task transport listening on",
            ]
            if index == 1:
                required_markers.append(
                    "Browser dashboard listening at http://127.0.0.1:"
                )
            wait_until(
                lambda n=node, markers=required_markers: all(
                    marker in n.log_text() for marker in markers
                ),
                nodes,
                25.0,
                f"{node_name} UDP/TCP/dashboard listeners",
            )
            if index == 1:
                match = BROWSER_DASHBOARD_PATTERN.search(node.log_text())
                if match is None:
                    raise RuntimeError(
                        "Bootstrap node did not log a valid Browser dashboard URL"
                    )
                dashboard_url = match.group(1)
            print(f"  Started {node_name}, PID {node.process.pid}, UDP {node.udp_port}")

        report["startup"]["nodes"] = [
            {
                "process": node.name,
                "pid": node.process.pid,
                "udp_port": node.udp_port,
                "node_id": None,
                "tcp_port": None,
                "independent_process": node.process.pid != os.getpid(),
            }
            for node in nodes
        ]
        identity_by_port: dict[int, dict[str, Any]] = {}
        for node in nodes:
            samples = [
                ping_node(
                    probe,
                    node.udp_port,
                    probe_id,
                    args.probe_timeout,
                )
                for _ in range(args.probe_rounds)
            ]
            valid_samples = [sample for sample in samples if sample is not None]
            identity = valid_samples[-1] if valid_samples else None
            if identity is not None:
                identity_by_port[node.udp_port] = identity
                node_ids = {sample["node_id"] for sample in valid_samples}
                if len(node_ids) == 1:
                    node_id = identity["node_id"]
                    entry = next(
                        item
                        for item in report["startup"]["nodes"]
                        if item["udp_port"] == node.udp_port
                    )
                    entry.update(
                        {
                            "node_id": node_id,
                            "tcp_port": identity["tcp_port"],
                            "tcp_listener": tcp_listener_responds(
                                identity["tcp_port"],
                                args.probe_timeout,
                            ),
                        }
                    )
            else:
                node_ids = set()
            node.verified_node_id = (
                identity["node_id"] if identity is not None else None
            )
            report["heartbeat"]["nodes"].append(
                {
                    "node_id": identity["node_id"] if identity else None,
                    "process": node.name,
                    "attempts": args.probe_rounds,
                    "successful_responses": len(valid_samples),
                    "response_node_ids": sorted(node_ids),
                    "tcp_listener": bool(
                        identity
                        and tcp_listener_responds(
                            identity["tcp_port"],
                            args.probe_timeout,
                        )
                    ),
                    "samples": valid_samples,
                }
            )

        observed_ids = [
            item["node_id"]
            for item in report["startup"]["nodes"]
            if item["node_id"] is not None
        ]
        unique_udp = len({item["udp_port"] for item in report["startup"]["nodes"]})
        unique_pids = len({item["pid"] for item in report["startup"]["nodes"]})
        unique_tcp = len(
            {
                item["tcp_port"]
                for item in report["startup"]["nodes"]
                if item["tcp_port"] is not None
            }
        )
        startup_ok = (
            len(nodes) == args.nodes
            and len(observed_ids) == args.nodes
            and len(set(observed_ids)) == args.nodes
            and unique_udp == args.nodes
            and unique_pids == args.nodes
            and unique_tcp == args.nodes
            and all(item.get("tcp_listener") for item in report["startup"]["nodes"])
        )
        report["startup"].update(
            {
                "status": "PASS" if startup_ok else "FAIL",
                "summary": (
                    f"{len(nodes)} independent processes; {len(set(observed_ids))} "
                    f"unique identities; {unique_udp} UDP and {unique_tcp} TCP ports"
                ),
            }
        )
        report["heartbeat"]["status"] = (
            "PASS"
            if all(
                item["successful_responses"] == args.probe_rounds
                and len(item["response_node_ids"]) == 1
                for item in report["heartbeat"]["nodes"]
            )
            else "FAIL"
        )
        successful_pings = sum(
            item["successful_responses"] for item in report["heartbeat"]["nodes"]
        )
        report["heartbeat"]["summary"] = (
            f"{successful_pings}/{args.nodes * args.probe_rounds} "
            "repeated PING probes succeeded"
        )

        nodes_by_id = {
            node.verified_node_id: node
            for node in nodes
            if getattr(node, "verified_node_id", None)
        }
        if len(nodes_by_id) != args.nodes:
            raise RuntimeError(
                f"Expected {args.nodes} unique PONG identities; "
                f"observed {len(nodes_by_id)}"
            )

        for node in nodes:
            workloads = build_workloads(
                next(
                    index
                    for index, port in enumerate(ports, 1)
                    if port == node.udp_port
                )
            )
            for task_type, payload in workloads:
                expected_specs[f"{node.name}:{task_type}:{len(expected_specs)}"] = {
                    "submitter_process": node.name,
                    "submitter_node_id": node.verified_node_id,
                    "task_type": task_type,
                    "payload": payload,
                }

        def attach_task_ids() -> None:
            for node in nodes:
                enqueued = [
                    match.groups()
                    for line in node.log_text().splitlines()
                    if (
                        match := re.search(
                            r"Enqueued initial task ([\w-]+) \(([^)]+)\)",
                            line,
                        )
                    )
                ]
                specs = [
                    spec
                    for spec in expected_specs.values()
                    if spec["submitter_process"] == node.name
                ]
                for (task_id, task_type), spec in zip(enqueued, specs, strict=False):
                    if task_type == spec["task_type"]:
                        spec["task_id"] = task_id

        attach_task_ids()
        wait_until(
            lambda: all(
                spec.get("task_id") is not None for spec in expected_specs.values()
            ),
            nodes,
            15.0,
            "initial task IDs",
        )
        expected_specs = {spec["task_id"]: spec for spec in expected_specs.values()}
        wait_for_task_results(
            nodes,
            expected_specs,
            args.timeout,
            "initial remote task burst",
        )
        task_rows = task_evidence(nodes, expected_specs)
        task_ok = len(task_rows) == len(expected_specs) and all(
            row["result_valid"] for row in task_rows
        )
        worker_counts = Counter(
            row["assigned_worker"]
            for row in task_rows
            if row["assigned_worker"] is not None
        )
        report["task_execution"].update(
            {
                "status": "PASS" if task_ok else "FAIL",
                "tasks": task_rows,
                "summary": (
                    f"{sum(row['result_valid'] for row in task_rows)}"
                    f"/{len(expected_specs)} "
                    "actual remote results validated"
                ),
            }
        )
        report["worker_distribution"] = {
            "status": "PASS" if len(worker_counts) > 1 else "FAIL",
            "counts": dict(sorted(worker_counts.items())),
            "distinct_workers": len(worker_counts),
            "task_count": len(task_rows),
            "cpu_observations_by_node": {
                node.verified_node_id: identity_by_port[node.udp_port].get(
                    "cpu_percent"
                )
                for node in nodes
            },
            "summary": (
                f"{len(worker_counts)} workers received {sum(worker_counts.values())} "
                "validated tasks; counts reflect observed scheduling, "
                "not an equal-share target"
            ),
        }

        dht_deadline = time.monotonic() + min(args.timeout, 20.0)
        internal_dht_max: dict[str, int] = {}
        while time.monotonic() < dht_deadline:
            internal_dht_max = {
                node.verified_node_id: max(
                    (
                        int(match.group(1))
                        for match in DHT_COUNT_PATTERN.finditer(node.log_text())
                    ),
                    default=0,
                )
                for node in nodes
            }
            if all(count >= args.nodes - 1 for count in internal_dht_max.values()):
                break
            time.sleep(0.5)

        direct_dht_views: dict[str, list[dict[str, Any]] | None] = {}
        for node in nodes:
            direct_dht_views[node.verified_node_id] = query_dht(
                probe,
                node.udp_port,
                node.verified_node_id,
                probe_id,
                args.probe_timeout,
            )
        discovery_nodes = []
        for node in nodes:
            direct_peers = direct_dht_views.get(node.verified_node_id)
            direct_ids = sorted(
                peer["node_id"]
                for peer in (direct_peers or [])
                if isinstance(peer, dict) and isinstance(peer.get("node_id"), str)
            )
            direct_count = len(direct_ids)
            internal_count = internal_dht_max.get(node.verified_node_id, 0)
            discovery_nodes.append(
                {
                    "node_id": node.verified_node_id,
                    "direct_find_node_peer_count": direct_count,
                    "internal_dht_max_peer_count": internal_count,
                    "discovered_peer_count": direct_count,
                    "peer_ids": direct_ids,
                }
            )
        isolated_nodes = [
            item["node_id"]
            for item in discovery_nodes
            if max(
                item["direct_find_node_peer_count"],
                item["internal_dht_max_peer_count"],
            )
            == 0
        ]
        full_convergence = _has_full_peer_convergence(discovery_nodes, args.nodes)
        observed_peer_entries = sum(
            item["discovered_peer_count"] for item in discovery_nodes
        )
        routing_entries = sum(
            item["internal_dht_max_peer_count"] for item in discovery_nodes
        )
        ready_views = sum(
            item["discovered_peer_count"] >= args.nodes - 1 for item in discovery_nodes
        )
        report["peer_discovery"].update(
            {
                "status": "PASS" if full_convergence else "FAIL",
                "nodes": discovery_nodes,
                "full_convergence": full_convergence,
                "isolated_nodes": isolated_nodes,
                "summary": (
                    f"{observed_peer_entries} direct FIND_NODE entries and "
                    f"{routing_entries} internal DHT routing entries observed; "
                    f"isolated={len(isolated_nodes)}; direct N-1 views="
                    f"{ready_views}/{args.nodes}"
                ),
            }
        )
        if not full_convergence:
            report["warnings"].append(
                "Not every node exposed an N-1 DHT view within the "
                "bounded convergence window."
            )

        resource_deadline = time.monotonic() + min(args.timeout, 20.0)
        resource_by_process: dict[str, list[dict[str, Any]]] = {}
        while time.monotonic() < resource_deadline:
            resource_by_process = {
                node.name: parse_resource_updates(node.log_text()) for node in nodes
            }
            if all(
                updates and updates[-1]["fresh"]
                for updates in resource_by_process.values()
            ):
                break
            time.sleep(0.5)
        resource_nodes: list[dict[str, Any]] = []
        for node in nodes:
            updates = resource_by_process.get(node.name, [])
            fresh_updates = [update for update in updates if update["fresh"]]
            resource_nodes.append(
                {
                    "node_id": node.verified_node_id,
                    "received_update_count": len(updates),
                    "distinct_reporting_peers": len(
                        {update["peer_id"] for update in updates}
                    ),
                    "fresh_update_count": len(fresh_updates),
                    "latest_update": updates[-1] if updates else None,
                }
            )
        gossip_ok = all(
            item["received_update_count"] > 0
            and item["latest_update"] is not None
            and item["latest_update"]["fresh"]
            for item in resource_nodes
        )
        fresh_node_count = sum(
            bool(item["latest_update"] and item["latest_update"]["fresh"])
            for item in resource_nodes
        )
        report["gossip"].update(
            {
                "status": "PASS" if gossip_ok else "FAIL",
                "nodes": resource_nodes,
                "summary": (
                    f"{sum(item['received_update_count'] for item in resource_nodes)} "
                    f"resource messages; latest CPU/RAM/available-memory/active-task "
                    "metrics fresh on "
                    f"{fresh_node_count}/{args.nodes} nodes"
                ),
            }
        )

        time.sleep(1.1)
        dashboard_rows: list[dict[str, Any]] = []
        for node in nodes:
            node_log = node.log_text()
            snapshot = parse_dashboard(node_log)
            snapshot.update(
                {
                    "process": node.name,
                    "expected_node_id": node.verified_node_id,
                    "identity_matches": snapshot["node_id"] == node.verified_node_id,
                    "captured_snapshot_count": len(
                        DASHBOARD_NODE_PATTERN.findall(node_log)
                    ),
                }
            )
            dashboard_rows.append(snapshot)
        report["terminal_dashboard"].update(
            {
                "status": "NOT TESTED",
                "nodes": dashboard_rows,
                "mode": "non-interactive subprocess log capture",
                "dynamic_refresh_verified": False,
                "summary": (
                    "Redirected subprocess stdout emits 1 startup snapshot "
                    f"({sum(row['identity_matches'] for row in dashboard_rows)}/"
                    f"{args.nodes} startup identities); live interactive TTY "
                    "refresh remains untested."
                ),
            }
        )
        report["warnings"].append(
            "Terminal dashboard live refresh is NOT TESTED under redirected "
            "subprocess stdout (intentionally emits 1 startup snapshot)."
        )

        if not dashboard_url or not nodes[0].verified_node_id:
            raise RuntimeError("Browser dashboard URL or bootstrap ID is unavailable")
        report["dashboard"] = verify_browser_dashboard(
            dashboard_url=dashboard_url,
            token=dashboard_token,
            bootstrap_id=nodes[0].verified_node_id,
            expected_nodes=args.nodes,
            timeout=args.timeout,
        )
        if report["dashboard"]["status"] != "PASS":
            report["errors"].append(
                f"Browser dashboard E2E check failed: {report['dashboard']['summary']}"
            )

        bootstrap_node = nodes[0]
        bootstrap_id = bootstrap_node.verified_node_id
        failure_port = ports[args.nodes]
        failure_tasks = [
            ("delay", {"seconds": args.failure_delay})
            for _ in range(args.failure_tasks)
        ]
        fault_origin = start_node(
            PROJECT_ROOT,
            log_dir,
            "fault-injection-origin",
            failure_port,
            args.nodes + 1,
            bootstrap_node.udp_port,
            initial_tasks=failure_tasks,
        )
        nodes.append(fault_origin)
        wait_until(
            lambda: all(
                marker in fault_origin.log_text()
                for marker in (
                    "UDP listener started on",
                    "TCP task transport listening on",
                )
            ),
            nodes,
            25.0,
            "fault-injection submitter startup",
        )
        fault_identity = ping_node(
            probe,
            failure_port,
            probe_id,
            args.probe_timeout,
        )
        fault_origin.verified_node_id = (
            fault_identity["node_id"] if fault_identity else None
        )
        fault_task_specs: dict[str, dict[str, Any]] = {}

        def update_fault_specs() -> None:
            enqueued = [
                match.groups()
                for line in fault_origin.log_text().splitlines()
                if (
                    match := re.search(
                        r"Enqueued initial task ([\w-]+) \(([^)]+)\)",
                        line,
                    )
                )
            ]
            for task_id, task_type in enqueued:
                fault_task_specs[task_id] = {
                    "submitter_process": fault_origin.name,
                    "submitter_node_id": fault_origin.verified_node_id,
                    "task_type": task_type,
                    "payload": {"seconds": args.failure_delay},
                    "task_id": task_id,
                }

        victim: NodeProcess | None = None
        victim_task_id: str | None = None
        failure_deadline = time.monotonic() + args.timeout
        while time.monotonic() < failure_deadline and victim is None:
            update_fault_specs()
            assigned = parse_assignments(fault_origin.log_text())
            for task_id, attempts in assigned.items():
                worker_id = attempts[0]["worker_id"] if attempts else None
                if not worker_id or worker_id == bootstrap_id:
                    continue
                candidate = nodes_by_id.get(worker_id)
                if candidate is None or candidate.process.poll() is not None:
                    continue
                if (
                    f"Task execution started for task {task_id} on worker {worker_id}"
                    not in candidate.log_text()
                    or f"TASK_RESULT sent for task {task_id}" in candidate.log_text()
                ):
                    continue
                time.sleep(0.2)
                if f"TASK_RESULT sent for task {task_id}" not in candidate.log_text():
                    victim = candidate
                    victim_task_id = task_id
                    break
            if victim is None:
                time.sleep(0.05)

        if victim is None or victim_task_id is None:
            report["worker_failure"] = {
                "status": "FAIL",
                "summary": (
                    "No in-flight delay task reached a non-bootstrap worker "
                    "before the deadline"
                ),
                "tested": True,
            }
            report["errors"].append(
                "Controlled worker failure could not identify an in-flight "
                "non-bootstrap task."
            )
        else:
            victim_id = victim.verified_node_id
            victim_pid = victim.process.pid
            victim.process.terminate()
            victim.process.wait(timeout=8.0)
            wait_for_task_results(
                [fault_origin],
                fault_task_specs,
                args.failure_timeout,
                "in-flight task reassignment and result return",
            )
            failure_results = parse_results(fault_origin.log_text())
            failure_assignments = parse_assignments(fault_origin.log_text())
            retried = [
                {
                    "task_id": task_id,
                    "assignment_history": attempts,
                    "final_result": failure_results.get(task_id),
                    "reassigned_from_victim": (
                        len(attempts) >= 2
                        and attempts[0]["worker_id"] == victim_id
                        and attempts[-1]["worker_id"] != victim_id
                    ),
                }
                for task_id, attempts in failure_assignments.items()
                if task_id in fault_task_specs
            ]
            retried_victim_tasks = [
                item
                for item in retried
                if item["assignment_history"][0]["worker_id"] == victim_id
            ]
            inactive_event_seen = (
                f"Peer {victim_id} status changed: active -> inactive"
                in fault_origin.log_text()
            )
            requeue_seen = "Requeued orphaned task as" in fault_origin.log_text()
            recovered = any(
                item["reassigned_from_victim"]
                and item["final_result"] is not None
                and item["final_result"]["status"] == "COMPLETED"
                and item["final_result"]["attempt"] >= 2
                for item in retried_victim_tasks
            )
            failure_ok = inactive_event_seen and requeue_seen and recovered
            report["worker_failure"] = {
                "status": "PASS" if failure_ok else "FAIL",
                "tested": True,
                "terminated_process": {
                    "process": victim.name,
                    "pid": victim_pid,
                    "node_id": victim_id,
                    "during_task_id": victim_task_id,
                },
                "heartbeat_marked_inactive": inactive_event_seen,
                "orphan_requeue_observed": requeue_seen,
                "recovered_tasks": retried_victim_tasks,
                "all_delay_results": [
                    failure_results.get(task_id) for task_id in fault_task_specs
                ],
                "summary": (
                    f"Terminated PID {victim_pid} while task {victim_task_id} was "
                    f"executing; heartbeat inactive={inactive_event_seen}, "
                    f"reassignment/result={recovered}"
                ),
            }
            if not failure_ok:
                report["errors"].append(
                    "In-flight worker termination did not produce confirmed "
                    "heartbeat-based reassignment."
                )

            if fault_origin.process.poll() is None:
                fault_origin.process.terminate()
                fault_origin.process.wait(timeout=8.0)

        if bootstrap_node.process.poll() is None:
            bootstrap_pid = bootstrap_node.process.pid
            bootstrap_node.process.terminate()
            bootstrap_node.process.wait(timeout=8.0)
            survivors = [
                node
                for node in nodes[: args.nodes]
                if node.process.poll() is None and node is not victim
            ]
            survivor_samples: list[dict[str, Any]] = []
            survivor_pings_ok = True
            for node in survivors:
                responses = [
                    ping_node(
                        probe,
                        node.udp_port,
                        probe_id,
                        args.probe_timeout,
                    )
                    for _ in range(2)
                ]
                valid = [response for response in responses if response is not None]
                survivor_samples.append(
                    {
                        "node_id": node.verified_node_id,
                        "responses": len(valid),
                        "expected_responses": 2,
                    }
                )
                survivor_pings_ok = survivor_pings_ok and len(valid) == 2

            surviving_bootstrap = survivors[0] if survivors else None
            if surviving_bootstrap is None:
                raise RuntimeError("No live peer remained after bootstrap termination")

            late_port = ports[args.nodes + 1]
            late_task = ("sum", {"numbers": [101, 202, 303]})
            late_joiner = start_node(
                PROJECT_ROOT,
                log_dir,
                "post-bootstrap-late-joiner",
                late_port,
                args.nodes + 2,
                surviving_bootstrap.udp_port,
                initial_tasks=[late_task],
            )
            nodes.append(late_joiner)
            wait_until(
                lambda: all(
                    marker in late_joiner.log_text()
                    for marker in (
                        "UDP listener started on",
                        "TCP task transport listening on",
                    )
                ),
                [late_joiner, *survivors],
                25.0,
                "post-bootstrap late joiner startup",
            )
            late_identity = ping_node(
                probe,
                late_port,
                probe_id,
                args.probe_timeout,
            )
            late_joiner.verified_node_id = (
                late_identity["node_id"] if late_identity else None
            )
            wait_until(
                lambda: bool(parse_results(late_joiner.log_text())),
                [late_joiner, *survivors],
                args.timeout,
                "post-bootstrap task result",
            )
            late_results = parse_results(late_joiner.log_text())
            late_assignments = parse_assignments(late_joiner.log_text())
            late_task_ids = [
                match.group(1)
                for line in late_joiner.log_text().splitlines()
                if (
                    match := re.search(
                        r"Enqueued initial task ([\w-]+) \(sum\)",
                        line,
                    )
                )
            ]
            late_task_id = late_task_ids[0] if late_task_ids else None
            late_result = late_results.get(late_task_id) if late_task_id else None
            late_worker = late_result.get("worker_id") if late_result else None
            late_worker_process = nodes_by_id.get(late_worker)
            late_execution_seen = bool(
                late_worker_process
                and late_task_id
                and (
                    f"Task execution started for task {late_task_id} "
                    f"on worker {late_worker}"
                )
                in late_worker_process.log_text()
            )
            post_bootstrap_dht = (
                query_dht(
                    probe,
                    late_port,
                    late_joiner.verified_node_id,
                    probe_id,
                    args.probe_timeout,
                )
                if late_joiner.verified_node_id
                else None
            )
            bootstrap_ok = (
                survivor_pings_ok
                and late_identity is not None
                and late_result is not None
                and late_result["status"] == "COMPLETED"
                and late_result["result"] == {"sum": 606}
                and late_worker != late_joiner.verified_node_id
                and late_execution_seen
                and post_bootstrap_dht is not None
                and len(post_bootstrap_dht) > 0
            )
            report["bootstrap_failure"] = {
                "status": "PASS" if bootstrap_ok else "FAIL",
                "tested": True,
                "terminated_bootstrap": {
                    "process": bootstrap_node.name,
                    "pid": bootstrap_pid,
                    "node_id": bootstrap_id,
                },
                "survivor_pings": survivor_samples,
                "survivor_ping_checks_passed": survivor_pings_ok,
                "late_joiner": {
                    "node_id": late_joiner.verified_node_id,
                    "udp_port": late_port,
                    "dht_peer_count": (
                        len(post_bootstrap_dht) if post_bootstrap_dht is not None else 0
                    ),
                    "task_id": late_task_id,
                    "assigned_worker": late_worker,
                    "attempt": late_result["attempt"] if late_result else None,
                    "status": late_result["status"] if late_result else "PENDING",
                    "result": late_result["result"] if late_result else None,
                    "remote_execution_verified": late_execution_seen,
                    "assignment_history": (
                        late_assignments.get(late_task_id, []) if late_task_id else []
                    ),
                },
                "summary": (
                    f"Bootstrap PID {bootstrap_pid} stopped; "
                    f"{sum(item['responses'] for item in survivor_samples)}/"
                    f"{2 * len(survivors)} survivor pings succeeded; late-join "
                    "task result="
                    f"{late_result['result'] if late_result else 'NOT RECEIVED'}"
                ),
            }
            if not bootstrap_ok:
                report["errors"].append(
                    "Bootstrap-loss test did not verify survivor liveness, late "
                    "join, DHT, and remote task result."
                )

        required_sections = (
            "startup",
            "peer_discovery",
            "heartbeat",
            "gossip",
            "task_execution",
            "worker_distribution",
            "worker_failure",
            "bootstrap_failure",
            "dashboard",
        )
        report["overall_status"] = (
            "PASS"
            if all(report[key]["status"] == "PASS" for key in required_sections)
            else "FAIL"
        )

    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        print(f"VERIFICATION ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        for node in nodes:
            if node.process.poll() is not None:
                print(
                    f"--- {node.name} exited {node.process.returncode} ---",
                    file=sys.stderr,
                )
                print("\n".join(node.log_text().splitlines()[-30:]), file=sys.stderr)
    finally:
        if probe is not None:
            probe.close()
        for node in nodes:
            if node.process.poll() is None:
                node.process.terminate()
        for node in nodes:
            if node.process.poll() is None:
                try:
                    node.process.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    node.process.kill()
                    node.process.wait(timeout=5.0)
            node.close_log()

        if report["overall_status"] != "PASS":
            report["overall_status"] = "FAIL"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        json_path = report_dir / f"meshweaver-10-node-verification-{stamp}.json"
        markdown_path = report_dir / f"meshweaver-10-node-verification-{stamp}.md"
        report["metadata"]["json_report"] = _portable_report_path(
            json_path, json_path.name
        )
        report["metadata"]["markdown_report"] = _portable_report_path(
            markdown_path, markdown_path.name
        )
        json_path.write_text(
            json.dumps(report, indent=2, default=str), encoding="utf-8"
        )
        markdown_path.write_text(markdown_report(report), encoding="utf-8")
        print(f"JSON report: {json_path}")
        print(f"Markdown report: {markdown_path}")
        print(f"Logs retained: {log_dir}")

    print(f"\nMESHWEAVER LIVE VERIFICATION: {report['overall_status']}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
