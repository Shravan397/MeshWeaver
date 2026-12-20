"""Loopback-only authenticated browser dashboard backed by TaskExecutor and runtime."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import platform
import re
import socket
import struct
import time
import uuid
from typing import Any
from urllib.parse import parse_qs, urlsplit

from meshweaver import __version__
from meshweaver.dashboard.ui import DASHBOARD_HTML
from meshweaver.network.peer_registry import PeerRegistry
from meshweaver.tasks.demo_workloads import build_workload_payload, public_workloads
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.scheduler import evaluate_workers, select_best_peer_for_task
from meshweaver.tasks.task import TaskStatus

logger = logging.getLogger(__name__)
MAX_REQUEST_BODY = 32 * 1024
MAX_HEADER_BYTES = 16 * 1024
WS_MAGIC_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

__all__ = ["DASHBOARD_HTML", "WebDashboard"]


class WebDashboard:
    """Serve the browser UI, REST API, and WebSocket stream on loopback only."""

    def __init__(
        self,
        node_id: str,
        task_executor: TaskExecutor,
        peer_registry: PeerRegistry,
        token: str,
        *,
        host: str = "127.0.0.1",
        port: int = 8765,
        runtime: Any | None = None,
    ) -> None:
        try:
            is_loopback = ipaddress.ip_address(host).is_loopback
        except ValueError as exc:
            raise ValueError(
                "The web dashboard host must be a loopback IP address"
            ) from exc
        if not is_loopback:
            raise ValueError("The web dashboard may only bind to a loopback address")
        if not isinstance(token, str) or len(token.encode("utf-8")) < 32:
            raise ValueError("The dashboard token must contain at least 32 UTF-8 bytes")
        if (
            isinstance(port, bool)
            or not isinstance(port, int)
            or not 0 <= port <= 65535
        ):
            raise ValueError("The dashboard port must be between 0 and 65535")
        self.node_id = node_id
        self.task_executor = task_executor
        self.peer_registry = peer_registry
        self.token = token
        self.host = host
        self.port = port
        self.runtime = runtime
        self.started_at = time.time()
        self._server: asyncio.Server | None = None
        self._submitted_arguments: dict[str, dict[str, Any]] = {}
        self._ws_writers: set[asyncio.StreamWriter] = set()

    @property
    def address(self) -> tuple[str, int] | None:
        if self._server is None or not self._server.sockets:
            return None
        address = self._server.sockets[0].getsockname()
        return str(address[0]), int(address[1])

    async def start(self) -> None:
        if self._server is not None:
            raise RuntimeError("The web dashboard has already been started")
        self._server = await asyncio.start_server(
            self._handle_client,
            self.host,
            self.port,
            limit=8192,
        )
        logger.info("Browser dashboard listening at http://%s:%s", *self.address)

    async def close(self) -> None:
        for writer in list(self._ws_writers):
            writer.close()
        self._ws_writers.clear()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            method, target, headers, body = await asyncio.wait_for(
                self._read_request(reader),
                timeout=5.0,
            )
            parsed = urlsplit(target)
            if (
                parsed.path == "/ws"
                and method == "GET"
                and headers.get("upgrade", "").lower() == "websocket"
            ):
                await self._handle_websocket(reader, writer, target, headers)
                return

            status, content_type, response_body = await self._route(
                method,
                target,
                headers,
                body,
            )
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, ValueError) as exc:
            status, content_type, response_body = self._json_response(
                400,
                {"error": str(exc) or "Invalid HTTP request"},
            )
        except Exception:
            logger.exception("Browser dashboard request failed")
            status, content_type, response_body = self._json_response(
                500,
                {"error": "Internal dashboard error"},
            )
        try:
            reason = {
                200: "OK",
                201: "Created",
                400: "Bad Request",
                401: "Unauthorized",
                404: "Not Found",
                405: "Method Not Allowed",
                413: "Payload Too Large",
                415: "Unsupported Media Type",
                422: "Unprocessable Entity",
                503: "Service Unavailable",
            }.get(status, "Internal Server Error")
            ws_connect = (
                f"ws://{self.host}:{self.address[1]}"
                if self.address is not None
                else "'self'"
            )
            resp_headers = (
                f"HTTP/1.1 {status} {reason}\r\n"
                f"Content-Type: {content_type}\r\n"
                f"Content-Length: {len(response_body)}\r\n"
                "Cache-Control: no-store\r\n"
                "X-Content-Type-Options: nosniff\r\n"
                "X-Frame-Options: DENY\r\n"
                "Content-Security-Policy: default-src 'none'; "
                "script-src 'unsafe-inline'; "
                f"style-src 'unsafe-inline'; connect-src 'self' {ws_connect}; "
                "base-uri 'none'; frame-ancestors 'none'\r\n"
                "Connection: close\r\n\r\n"
            ).encode("ascii")
            writer.write(resp_headers + response_body)
            await writer.drain()
        except (ConnectionError, OSError):
            logger.debug("Browser dashboard client disconnected before response")
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass

    async def _handle_websocket(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        target: str,
        headers: dict[str, str],
    ) -> None:
        query = parse_qs(urlsplit(target).query)
        supplied_token = (query.get("token") or [""])[0]
        if not hmac.compare_digest(supplied_token, self.token):
            writer.write(
                b"HTTP/1.1 401 Unauthorized\r\nContent-Length: 0\r\n"
                b"Connection: close\r\n\r\n"
            )
            await writer.drain()
            writer.close()
            return

        ws_key = headers.get("sec-websocket-key", "")
        if not ws_key:
            writer.write(
                b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n"
                b"Connection: close\r\n\r\n"
            )
            await writer.drain()
            writer.close()
            return

        accept_digest = hashlib.sha1((ws_key + WS_MAGIC_GUID).encode("ascii")).digest()
        accept_token = base64.b64encode(accept_digest).decode("ascii")
        handshake = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept_token}\r\n\r\n"
        ).encode("ascii")
        writer.write(handshake)
        await writer.drain()
        self._ws_writers.add(writer)

        try:
            while self._server is not None and not writer.is_closing():
                payload = json.dumps(
                    {"type": "state", "data": self._state()},
                    allow_nan=False,
                    separators=(",", ":"),
                ).encode("utf-8")
                writer.write(self._encode_ws_frame(payload))
                await writer.drain()
                # Wait briefly or detect client close/ping frames
                try:
                    data = await asyncio.wait_for(reader.read(64), timeout=1.0)
                    if not data or (data[0] & 0x0F) == 0x8:
                        break
                except asyncio.TimeoutError:
                    continue
        except (ConnectionError, OSError, asyncio.CancelledError):
            pass
        finally:
            self._ws_writers.discard(writer)
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass

    @staticmethod
    def _encode_ws_frame(payload: bytes, opcode: int = 0x1) -> bytes:
        header = bytearray([0x80 | (opcode & 0x0F)])
        length = len(payload)
        if length < 126:
            header.append(length)
        elif length < 65536:
            header.append(126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(127)
            header.extend(struct.pack("!Q", length))
        return bytes(header) + payload

    async def _read_request(
        self,
        reader: asyncio.StreamReader,
    ) -> tuple[str, str, dict[str, str], bytes]:
        request_line = await reader.readline()
        if len(request_line) > 8192:
            raise ValueError("HTTP request line is too long")
        try:
            method, target, version = request_line.decode("ascii").strip().split(" ")
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError("Malformed HTTP request line") from exc
        if version not in {"HTTP/1.0", "HTTP/1.1"}:
            raise ValueError("Unsupported HTTP version")

        headers: dict[str, str] = {}
        total_header_bytes = len(request_line)
        while True:
            line = await reader.readline()
            total_header_bytes += len(line)
            if total_header_bytes > MAX_HEADER_BYTES:
                raise ValueError("HTTP headers are too large")
            if line in (b"\r\n", b"\n"):
                break
            try:
                key, value = line.decode("ascii").split(":", 1)
            except (UnicodeDecodeError, ValueError) as exc:
                raise ValueError("Malformed HTTP header") from exc
            normalized_key = key.strip().lower()
            if not normalized_key or normalized_key in headers:
                raise ValueError("Duplicate or empty HTTP header")
            headers[normalized_key] = value.strip()

        if "transfer-encoding" in headers:
            raise ValueError("Transfer-encoded requests are not supported")
        raw_length = headers.get("content-length", "0")
        if not raw_length.isdigit():
            raise ValueError("Invalid Content-Length")
        body_length = int(raw_length)
        if body_length > MAX_REQUEST_BODY:
            raise ValueError("Request body exceeds the dashboard limit")
        body = await reader.readexactly(body_length)
        return method, target, headers, body

    async def _route(
        self,
        method: str,
        target: str,
        headers: dict[str, str],
        body: bytes,
    ) -> tuple[int, str, bytes]:
        path = urlsplit(target).path
        if path == "/" or re.fullmatch(r"/tasks/[0-9a-fA-F-]{36}", path):
            if method != "GET":
                return self._json_response(405, {"error": "Method not allowed"})
            return 200, "text/html; charset=utf-8", DASHBOARD_HTML.encode("utf-8")

        if not path.startswith("/api/"):
            return self._json_response(404, {"error": "Not found"})
        authorization = headers.get("authorization", "")
        supplied_token = (
            authorization[7:] if authorization.startswith("Bearer ") else ""
        )
        if not hmac.compare_digest(supplied_token, self.token):
            return self._json_response(401, {"error": "Unauthorized dashboard token"})

        if path == "/api/state" and method == "GET":
            return self._json_response(200, self._state())
        if path == "/api/nodes" and method == "GET":
            return self._json_response(200, {"nodes": self._all_nodes()})
        if path == "/api/scheduler" and method == "GET":
            return self._json_response(200, self._scheduler_info())
        if path == "/api/events" and method == "GET":
            return self._json_response(200, {"events": self._events()})
        if path == "/api/metrics" and method == "GET":
            return self._json_response(200, {"history": self._metrics_history()})
        if path == "/api/security" and method == "GET":
            return self._json_response(200, self._security_info())
        if path == "/api/config" and method == "GET":
            return self._json_response(200, self._config_info())
        if path == "/api/system" and method == "GET":
            return self._json_response(200, self._system_info())

        if path == "/api/tasks" and method == "POST":
            if (
                headers.get("content-type", "").split(";", 1)[0].strip()
                != "application/json"
            ):
                return self._json_response(
                    415, {"error": "Content-Type must be application/json"}
                )
            try:

                def reject_constant(value: str) -> None:
                    raise ValueError(f"Invalid JSON number: {value}")

                request = json.loads(
                    body.decode("utf-8"),
                    parse_constant=reject_constant,
                )
                if not isinstance(request, dict):
                    raise ValueError("Request must be a JSON object")
                task_type, payload = build_workload_payload(
                    request.get("workload"),
                    request.get("args"),
                    request.get("kwargs"),
                )
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                return self._json_response(422, {"error": str(exc)})

            peers = self.peer_registry.get_all_peers(as_dicts=True)
            eligible = self._eligible_workers(peers)
            if not eligible:
                return self._json_response(
                    503,
                    {
                        "error": (
                            "No eligible remote worker is available. Wait for a "
                            "fresh peer heartbeat and resource update, then retry."
                        )
                    },
                )
            worker_id = request.get("worker_id")
            if worker_id is not None and (
                not isinstance(worker_id, str)
                or worker_id not in {peer["node_id"] for peer in eligible}
            ):
                return self._json_response(
                    422,
                    {"error": "The selected worker is not currently eligible"},
                )

            raw_name = request.get("name")
            task_name = (
                raw_name.strip()[:80]
                if isinstance(raw_name, str) and raw_name.strip()
                else None
            )
            raw_timeout = request.get("timeout_seconds")
            timeout_seconds = (
                float(raw_timeout)
                if isinstance(raw_timeout, (int, float))
                and not isinstance(raw_timeout, bool)
                and raw_timeout > 0
                else None
            )

            task = await self.task_executor.submit_task(
                task_type,
                payload,
                preferred_worker_id=worker_id,
                name=task_name,
                timeout_seconds=timeout_seconds,
            )
            self._submitted_arguments[task.task_id] = {
                "args": request["args"],
                "kwargs": request["kwargs"],
            }
            logger.info(
                "Browser dashboard submitted task %s (%s) from node %s",
                task.task_id,
                task.task_type,
                self.node_id,
            )
            return self._json_response(
                201,
                {
                    "task_id": task.task_id,
                    "name": task.name,
                    "status": task.status.value,
                    "submitting_node": self.node_id,
                    "worker_id": worker_id,
                },
            )

        cancel_match = re.fullmatch(r"/api/tasks/([0-9a-fA-F-]{36})/cancel", path)
        if cancel_match and method == "POST":
            task_id = str(uuid.UUID(cancel_match.group(1)))
            if self.task_executor.cancel_task(task_id, "Cancelled via dashboard"):
                return self._json_response(
                    200, {"task_id": task_id, "status": "CANCELLED"}
                )
            return self._json_response(
                422,
                {
                    "error": (
                        "Only pending, undispatched tasks can be cancelled; "
                        "remote execution cannot be interrupted"
                    )
                },
            )

        match = re.fullmatch(r"/api/tasks/([0-9a-fA-F-]{36})", path)
        if match and method == "GET":
            try:
                task_id = str(uuid.UUID(match.group(1)))
            except ValueError:
                return self._json_response(404, {"error": "Task not found"})
            task = self.task_executor.task_queue.get_task(task_id)
            if task is None:
                return self._json_response(404, {"error": "Task not found"})
            result = self.task_executor.get_result(task_id)
            attempts = self.task_executor._assignment_attempts.get(task_id, 0)
            status = task.status
            return self._json_response(
                200,
                {
                    "task_id": task.task_id,
                    "name": task.name,
                    "task_type": task.task_type,
                    "status": status.value,
                    "submitting_node": self.node_id,
                    "worker_id": (
                        self.task_executor._assigned_peers.get(task_id)
                        or (result.get("worker_id") if result else None)
                    ),
                    "attempts": attempts,
                    "retry_count": max(0, attempts - 1),
                    "created_at": task.created_at.isoformat(),
                    "started_at": (
                        task.started_at.isoformat() if task.started_at else None
                    ),
                    "completed_at": (
                        task.completed_at.isoformat() if task.completed_at else None
                    ),
                    "execution_duration_seconds": (
                        result.get("execution_duration_seconds") if result else None
                    ),
                    "lifecycle_history": list(task.lifecycle_history),
                    "args": self._submitted_arguments.get(task_id, {}).get("args", []),
                    "kwargs": self._submitted_arguments.get(task_id, {}).get(
                        "kwargs", task.payload
                    ),
                    "result": result.get("output") if result else None,
                    "error": result.get("error") if result else None,
                },
            )
        return self._json_response(404, {"error": "Not found"})

    def _eligible_workers(self, peers: list[dict[str, Any]]) -> list[dict[str, Any]]:
        eligible = []
        for peer in peers:
            selected = select_best_peer_for_task(
                [peer],
                task_id="dashboard-eligibility-check",
                local_node_id=self.node_id,
                heartbeat_timeout_seconds=(
                    self.task_executor.config.heartbeat_timeout_seconds
                ),
            )
            if selected is not None:
                eligible.append(
                    {
                        "node_id": peer["node_id"],
                        "status": peer["status"],
                        "cpu_percent": peer.get("cpu_percent"),
                    }
                )
        return eligible

    def _all_nodes(self) -> list[dict[str, Any]]:
        now = time.time()
        local_cpu = (
            self.runtime.cpu_state.get("cpu_percent")
            if self.runtime is not None
            else None
        )
        local_snapshot = (
            self.runtime.resource_state.get("snapshot")
            if self.runtime is not None
            else None
        )
        udp_addr = self.runtime.udp_address if self.runtime is not None else None
        tcp_addr = self.runtime.tcp_address if self.runtime is not None else None
        nodes: list[dict[str, Any]] = [
            {
                "node_id": self.node_id,
                "is_local": True,
                "status": "active",
                "endpoint": (
                    f"{udp_addr[0]}:{udp_addr[1]}"
                    if udp_addr
                    else f"{self.task_executor.config.listen_host}:"
                    f"{self.task_executor.config.listen_port}"
                ),
                "tcp_port": tcp_addr[1] if tcp_addr else None,
                "cpu_percent": local_cpu,
                "ram_percent": getattr(local_snapshot, "ram_percent", None),
                "ram_available_mb": getattr(local_snapshot, "ram_available_mb", None),
                "active_tasks": self.task_executor.active_task_count,
                "last_heartbeat_age": "local",
                "resource_timestamp": getattr(local_snapshot, "timestamp", None),
                "capabilities": list(
                    getattr(self.task_executor.config, "capabilities", [])
                ),
            }
        ]
        for peer in self.peer_registry.get_all_peers():
            age_s = max(0.0, now - peer.last_seen) if peer.last_seen else None
            nodes.append(
                {
                    "node_id": peer.node_id,
                    "is_local": False,
                    "status": peer.status.value,
                    "endpoint": f"{peer.host}:{peer.port}",
                    "tcp_port": peer.tcp_port,
                    "cpu_percent": peer.cpu_percent,
                    "ram_percent": peer.ram_percent,
                    "ram_available_mb": peer.ram_available_mb,
                    "active_tasks": peer.active_tasks,
                    "last_heartbeat_age": (
                        f"{age_s:.0f}s ago" if age_s is not None else "Never"
                    ),
                    "resource_timestamp": peer.resource_timestamp,
                }
            )
        return nodes

    def _topology(self) -> dict[str, Any]:
        nodes = self._all_nodes()
        dht_ids: set[str] = set()
        if self.runtime is not None and self.runtime.dht is not None:
            dht_ids = {
                str(p.node_id) for p in self.runtime.dht.routing_table.get_all_peers()
            }
        edges: list[dict[str, Any]] = []
        for peer in self.peer_registry.get_all_peers():
            edges.append(
                {
                    "source": self.node_id,
                    "target": peer.node_id,
                    "active": peer.status.value == "active",
                    "kind": "dht" if peer.node_id in dht_ids else "peer",
                }
            )
        return {
            "nodes": [
                {
                    "node_id": n["node_id"],
                    "is_local": n["is_local"],
                    "status": n["status"],
                    "cpu_percent": n["cpu_percent"],
                }
                for n in nodes
            ],
            "edges": edges,
        }

    def _scheduler_info(self) -> dict[str, Any]:
        peers = self.peer_registry.get_all_peers(as_dicts=True)
        rtts = (
            self.runtime.heartbeat_manager.response_times
            if self.runtime is not None and self.runtime.heartbeat_manager is not None
            else {}
        )
        loads: dict[str, int] = {}
        for worker_id in self.task_executor._assigned_peers.values():
            loads[worker_id] = loads.get(worker_id, 0) + 1
        scores = evaluate_workers(
            peers,
            local_node_id=self.node_id,
            heartbeat_timeout_seconds=self.task_executor.config.heartbeat_timeout_seconds,
            assignment_loads=loads,
            response_times_seconds=rtts,
            policy=getattr(self.task_executor, "scheduler_policy", None),
        )
        return {
            "worker_scores": [score.to_dict() for score in scores],
            "decisions": list(getattr(self.task_executor, "scheduler_decisions", [])),
        }

    def _events(self) -> list[dict[str, Any]]:
        if self.runtime is None or not hasattr(self.runtime, "event_log"):
            return []
        return self.runtime.event_log.list_events(limit=150)

    def _metrics_history(self) -> list[dict[str, Any]]:
        if self.runtime is None or not hasattr(self.runtime, "metrics_collector"):
            return []
        return self.runtime.metrics_collector.history(limit=120)

    def _security_info(self) -> dict[str, Any]:
        cfg = self.task_executor.config
        audit = (
            self.runtime.security_audit.snapshot()
            if self.runtime is not None and hasattr(self.runtime, "security_audit")
            else {
                "signatures_verified": 0,
                "signatures_rejected": 0,
                "replay_rejected": 0,
                "unauthorized_rejected": 0,
                "malformed_rejected": 0,
                "total_rejected": 0,
                "recent_events": [],
            }
        )
        replay_entries = (
            len(self.runtime.replay_guard)
            if self.runtime is not None and hasattr(self.runtime, "replay_guard")
            else 0
        )
        return {
            **audit,
            "tls_enabled": cfg.tls_certfile is not None,
            "tls_subject": "Configured mTLS certificate" if cfg.tls_certfile else None,
            "tls_issuer": "Configured CA bundle" if cfg.tls_ca_file else None,
            "tls_not_after": None,
            "trusted_serialized_peer_count": len(cfg.trusted_serialized_peers),
            "trusted_hmac_peer_count": len(cfg.peer_signing_keys),
            "replay_guard_entries": replay_entries,
        }

    def _config_info(self) -> dict[str, Any]:
        cfg = self.task_executor.config
        if hasattr(cfg, "to_safe_dict"):
            return cfg.to_safe_dict()
        return {"listen_host": cfg.listen_host, "listen_port": cfg.listen_port}

    def _system_info(self) -> dict[str, Any]:
        start_ts = (
            self.runtime.started_at
            if self.runtime is not None and self.runtime.started_at is not None
            else self.started_at
        )
        udp_addr = self.runtime.udp_address if self.runtime is not None else None
        tcp_addr = self.runtime.tcp_address if self.runtime is not None else None
        return {
            "node_id": self.node_id,
            "role": getattr(self.task_executor.config, "role", "worker"),
            "profile": getattr(self.task_executor.config, "profile", "development"),
            "version": __version__,
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "hostname": socket.gethostname(),
            "uptime_seconds": round(max(0.0, time.time() - start_ts), 1),
            "udp_endpoint": f"{udp_addr[0]}:{udp_addr[1]}" if udp_addr else None,
            "tcp_endpoint": f"{tcp_addr[0]}:{tcp_addr[1]}" if tcp_addr else None,
            "dashboard_url": (
                f"http://{self.address[0]}:{self.address[1]}"
                if self.address is not None
                else None
            ),
        }

    def _state(self) -> dict[str, Any]:
        peers = self.peer_registry.get_all_peers(as_dicts=True)
        eligible_workers = self._eligible_workers(peers)
        eligible_ids = {peer["node_id"] for peer in eligible_workers}
        tasks = self.task_executor.task_queue.get_all_tasks()
        history = [self._task_summary(task) for task in tasks]
        history.sort(key=lambda task: task["created_at"], reverse=True)
        stats = {
            "total": len(tasks),
            "pending": sum(task.status == TaskStatus.PENDING for task in tasks),
            "running": sum(task.status == TaskStatus.RUNNING for task in tasks),
            "completed": sum(task.status == TaskStatus.COMPLETED for task in tasks),
            "failed": sum(task.status == TaskStatus.FAILED for task in tasks),
            "cancelled": sum(task.status == TaskStatus.CANCELLED for task in tasks),
            "expired": sum(task.status == TaskStatus.EXPIRED for task in tasks),
        }
        metrics_hist = self._metrics_history()
        latest_sample = metrics_hist[-1] if metrics_hist else {}
        online_nodes = 1 + sum(1 for p in peers if p.get("status") == "active")
        offline_nodes = sum(1 for p in peers if p.get("status") != "active")
        retried_tasks = sum(
            1
            for tid in self.task_executor._assignment_attempts
            if self.task_executor._assignment_attempts[tid] > 1
        )
        return {
            "node_id": self.node_id,
            "role": getattr(self.task_executor.config, "role", "worker"),
            "workloads": public_workloads(),
            "peers": [
                {
                    "node_id": peer.node_id,
                    "status": peer.status.value,
                    "cpu_percent": peer.cpu_percent,
                    "eligible": peer.node_id in eligible_ids,
                }
                for peer in self.peer_registry.get_all_peers()
            ],
            "eligible_workers": eligible_workers,
            "all_nodes": self._all_nodes(),
            "topology": self._topology(),
            "tasks": history,
            "stats": stats,
            "overview_metrics": {
                "known_nodes": 1 + len(peers),
                "online_nodes": online_nodes,
                "offline_nodes": offline_nodes,
                "retried_tasks": retried_tasks,
                "cpu_percent": latest_sample.get("cpu_percent"),
                "ram_percent": latest_sample.get("ram_percent"),
                "avg_execution_latency_s": latest_sample.get("avg_execution_latency_s"),
                "throughput_tasks_per_min": latest_sample.get(
                    "throughput_tasks_per_min", 0.0
                ),
            },
            "scheduler": self._scheduler_info(),
            "metrics_history": metrics_hist,
            "events": self._events(),
            "fault_tolerance": {
                "heartbeat_interval_seconds": (
                    self.task_executor.config.heartbeat_interval_seconds
                ),
                "heartbeat_timeout_seconds": (
                    self.task_executor.config.heartbeat_timeout_seconds
                ),
                "task_result_timeout_seconds": (
                    self.task_executor.config.task_result_timeout_seconds
                ),
                "recovery_history": list(
                    getattr(self.task_executor, "recovery_history", [])
                ),
            },
            "security": self._security_info(),
            "config": self._config_info(),
            "system": self._system_info(),
        }

    def _task_summary(self, task: Any) -> dict[str, Any]:
        result = self.task_executor.get_result(task.task_id)
        attempts = self.task_executor._assignment_attempts.get(task.task_id, 0)
        return {
            "task_id": task.task_id,
            "name": getattr(task, "name", None),
            "task_type": task.task_type,
            "status": task.status.value,
            "worker_id": (
                self.task_executor._assigned_peers.get(task.task_id)
                or (result.get("worker_id") if result else None)
            ),
            "execution_duration_seconds": (
                result.get("execution_duration_seconds") if result else None
            ),
            "retry_count": max(0, attempts - 1),
            "created_at": task.created_at.isoformat(),
        }

    @staticmethod
    def _json_response(
        status: int,
        payload: dict[str, Any],
    ) -> tuple[int, str, bytes]:
        data = json.dumps(
            payload,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        return status, "application/json; charset=utf-8", data
