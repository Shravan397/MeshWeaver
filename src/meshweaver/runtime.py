"""Core integrated MeshWeaver node runtime."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import Callable
from logging.handlers import QueueHandler, QueueListener
from queue import SimpleQueue
from typing import Any

from meshweaver.config import NodeConfig
from meshweaver.monitoring.gossip import ResourceGossipEngine
from meshweaver.monitoring.resource_monitor import ResourceMonitor, ResourceSnapshot
from meshweaver.network.dht import KademliaDHT
from meshweaver.network.discovery import PeerDiscovery
from meshweaver.network.heartbeat import HeartbeatManager
from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import (
    Message,
    MessageType,
    decode_message,
    encode_message,
)
from meshweaver.network.tcp import (
    MeshWeaverTCPClient,
    MeshWeaverTCPServer,
    build_client_ssl_context,
    build_server_ssl_context,
)
from meshweaver.network.udp import start_udp_listener
from meshweaver.node import Node
from meshweaver.observability import EventLog, MetricsCollector, SecurityAuditTracker
from meshweaver.security.replay import ReplayGuard
from meshweaver.tasks.executor import TaskExecutor
from meshweaver.tasks.task import Task

logger = logging.getLogger(__name__)


class MeshWeaverRuntime:
    """Self-contained lifecycle manager for one live MeshWeaver node."""

    def __init__(
        self,
        config: NodeConfig | None = None,
        *,
        node: Node | None = None,
        send_ping: bool = False,
        initial_tasks: list[tuple[str, dict[str, Any]]] | None = None,
        web_dashboard_token: str | None = None,
        web_dashboard_port: int = 8765,
        enable_terminal_dashboard: bool = False,
    ) -> None:
        self.config = config if config is not None else NodeConfig()
        self.node = node if node is not None else Node()
        self.send_ping = send_ping
        self.initial_tasks = list(initial_tasks or [])
        self.web_dashboard_token = web_dashboard_token
        self.web_dashboard_port = web_dashboard_port
        self.enable_terminal_dashboard = enable_terminal_dashboard

        self.started_at: float | None = None
        self.peer_registry = PeerRegistry()
        self.discovery = PeerDiscovery(self.peer_registry)
        self.resource_monitor = ResourceMonitor()
        self.event_log = EventLog(maxlen=500)
        self.metrics_collector = MetricsCollector(maxlen=180)
        self.security_audit = SecurityAuditTracker(event_log=self.event_log)
        self.gossip_engine = ResourceGossipEngine(
            self.node.node_id,
            self.peer_registry,
            gossip_interval_seconds=self.config.gossip_interval_seconds,
            stale_threshold_seconds=self.config.heartbeat_timeout_seconds,
        )
        self.replay_guard = ReplayGuard()

        self.cpu_state: dict[str, float | None] = {"cpu_percent": None}
        self.resource_state: dict[str, ResourceSnapshot | None] = {"snapshot": None}

        self.transport: asyncio.DatagramTransport | None = None
        self.dht: KademliaDHT | None = None
        self.task_executor: TaskExecutor | None = None
        self.heartbeat_manager: HeartbeatManager | None = None
        self.tcp_server: MeshWeaverTCPServer | None = None
        self.tcp_client: MeshWeaverTCPClient | None = None
        self.web_dashboard: Any | None = None

        self._background_tasks: list[asyncio.Task[Any]] = []
        self._startup_ready = asyncio.Event()
        self._started = False
        self._runtime_log_handler: logging.Handler | None = None
        self._runtime_log_listener: QueueListener | None = None
        self._runtime_log_queue_handler: QueueHandler | None = None

    @property
    def is_running(self) -> bool:
        return self._started

    @property
    def udp_address(self) -> tuple[str, int] | None:
        if self.transport is None:
            return None
        sockname = self.transport.get_extra_info("sockname")
        if isinstance(sockname, tuple) and len(sockname) >= 2:
            return str(sockname[0]), int(sockname[1])
        return None

    @property
    def tcp_address(self) -> tuple[str, int] | None:
        if self.tcp_server is None:
            return None
        return self.tcp_server.address

    @property
    def dashboard_url(self) -> str | None:
        if self.web_dashboard is None or self.web_dashboard.address is None:
            return None
        host, port = self.web_dashboard.address
        return f"http://{host}:{port}"

    async def start(self) -> None:
        """Initialize listeners, DHT, heartbeat, gossip, executor, and dashboards."""
        if self._started:
            raise RuntimeError("MeshWeaverRuntime is already running")

        from meshweaver import __main__ as app
        from meshweaver.cli.dashboard import run_dashboard
        from meshweaver.web_dashboard import WebDashboard

        self.started_at = time.time()
        self._setup_file_logging()

        tcp_server_ssl_context = None
        tcp_client_ssl_context = None
        if self.config.tls_certfile is not None:
            assert self.config.tls_keyfile is not None
            assert self.config.tls_ca_file is not None
            tcp_server_ssl_context = build_server_ssl_context(
                certfile=self.config.tls_certfile,
                keyfile=self.config.tls_keyfile,
                ca_file=self.config.tls_ca_file,
            )
            tcp_client_ssl_context = build_client_ssl_context(
                certfile=self.config.tls_certfile,
                keyfile=self.config.tls_keyfile,
                ca_file=self.config.tls_ca_file,
            )
            logging.info("Mutual TLS is enabled for TCP task transport.")
            self.event_log.record(
                "security",
                "Mutual TLS enabled for TCP task transport",
            )

        self.tcp_client = (
            MeshWeaverTCPClient(ssl_context=tcp_client_ssl_context)
            if tcp_client_ssl_context is not None
            else MeshWeaverTCPClient()
        )

        try:
            self.transport, _protocol = await start_udp_listener(
                self.config.listen_host,
                self.config.listen_port,
                decoder=decode_message,
                message_handler=lambda message, addr, udp_transport: (
                    app.handle_message(
                        message,
                        addr,
                        udp_transport,
                        self.node,
                        self.discovery,
                        self.heartbeat_manager,
                        self.peer_registry,
                        self.task_executor,
                        self.dht,
                        self.config,
                        self.replay_guard,
                        gossip_engine=self.gossip_engine,
                        event_log=self.event_log,
                        security_audit=self.security_audit,
                    )
                    if self.heartbeat_manager is not None
                    else None
                ),
            )
            address = self.udp_address

            loop = asyncio.get_running_loop()
            heartbeat_transport = app.ThreadSafeUDPTransport(loop, self.transport)

            self.dht = KademliaDHT(
                local_node_id=self.node.node_id,
                registry=self.peer_registry,
                transport=self.transport,
            )
            self.discovery.attach_dht(self.dht)
            logging.info("Kademlia DHT initialized.")
            self.event_log.record(
                "dht", f"Kademlia DHT initialized for {self.node.node_id}"
            )

            self.task_executor = TaskExecutor(
                node_id=self.node.node_id,
                transport=self.transport,
                peer_registry=self.peer_registry,
                config=self.config,
                tcp_client=self.tcp_client,
                event_log=self.event_log,
            )

            tcp_options: dict[str, Any] = {}
            if tcp_server_ssl_context is not None:
                tcp_options["ssl_context"] = tcp_server_ssl_context

            self.tcp_server = MeshWeaverTCPServer(
                self.config.listen_host,
                self.config.tcp_listen_port,
                lambda message, connection: app.handle_tcp_message(
                    message,
                    connection,
                    self.node,
                    self.peer_registry,
                    self.task_executor,
                    self.tcp_client,
                    self.transport,
                    self.config,
                    self.replay_guard,
                    event_log=self.event_log,
                    security_audit=self.security_audit,
                ),
                **tcp_options,
            )
            await self.tcp_server.start()
            tcp_address = self.tcp_server.address
            assert tcp_address is not None
            tcp_port = tcp_address[1]
            logging.info(
                "TCP task transport listening on %s:%s",
                tcp_address[0],
                tcp_port,
            )

            self.heartbeat_manager = HeartbeatManager(
                node_id=self.node.node_id,
                transport=heartbeat_transport,
                peer_registry=self.peer_registry,
                interval=self.config.heartbeat_interval_seconds,
                timeout=self.config.heartbeat_timeout_seconds,
                cpu_provider=lambda: self.cpu_state["cpu_percent"],
                tcp_port=tcp_port,
                active_tasks_provider=lambda: (
                    self.task_executor.active_task_count
                    if self.task_executor is not None
                    else 0
                ),
            )
            self.task_executor.attach_rtt_provider(
                lambda: (
                    self.heartbeat_manager.response_times
                    if self.heartbeat_manager is not None
                    else {}
                )
            )

            if self.web_dashboard_token is not None:
                self.web_dashboard = WebDashboard(
                    node_id=self.node.node_id,
                    task_executor=self.task_executor,
                    peer_registry=self.peer_registry,
                    token=self.web_dashboard_token,
                    port=self.web_dashboard_port,
                    runtime=self,
                )
                await self.web_dashboard.start()
                logging.info(
                    "Authenticated browser dashboard ready at http://%s:%s",
                    *self.web_dashboard.address,
                )

            if self.send_ping:
                if not self.config.bootstrap_peers:
                    raise ValueError(
                        "A bootstrap peer is required when --ping is enabled."
                    )
                bootstrap_host, bootstrap_port = self.config.bootstrap_peers[0]
                ping = Message(
                    type="PING",
                    sender_id=self.node.node_id,
                    payload={
                        "target": f"{bootstrap_host}:{bootstrap_port}",
                        "tcp_port": tcp_port,
                    },
                )
                self.transport.sendto(
                    encode_message(ping),
                    (bootstrap_host, bootstrap_port),
                )
                logging.info(
                    "Initial PING sent to %s:%s",
                    bootstrap_host,
                    bootstrap_port,
                )
                self.event_log.record(
                    "discovery",
                    f"Initial PING sent to bootstrap {bootstrap_host}:{bootstrap_port}",
                )

            for task_type, task_payload in self.initial_tasks:
                queued = await self.task_executor.submit_task(task_type, task_payload)
                logging.info(
                    "Enqueued initial task %s (%s)",
                    queued.task_id,
                    queued.task_type,
                )

            self.heartbeat_manager.start()
            logging.info("Heartbeat manager started.")
            self.event_log.record("heartbeat", "Heartbeat manager started")

            self._background_tasks.extend(
                [
                    asyncio.create_task(
                        app.monitor_peer_status(
                            self.peer_registry,
                            event_log=self.event_log,
                        )
                    ),
                    asyncio.create_task(
                        app.sample_cpu_loop(
                            self.resource_monitor,
                            self.cpu_state,
                            self.resource_state,
                        )
                    ),
                    asyncio.create_task(
                        app.monitor_resource_usage(
                            self.node.node_id,
                            self.peer_registry,
                            self.transport,
                            self.resource_state,
                            interval=self.config.gossip_interval_seconds,
                            dht=self.dht,
                            task_executor=self.task_executor,
                            gossip_engine=self.gossip_engine,
                            started_at=self.started_at,
                        )
                    ),
                    asyncio.create_task(
                        app.dispatch_tasks_loop(
                            self.task_executor,
                            startup_ready=self._startup_ready,
                        )
                    ),
                    asyncio.create_task(
                        app.dht_lookup_loop(
                            self.dht,
                            self.node.node_id,
                            self.config.heartbeat_interval_seconds,
                            peer_registry=self.peer_registry,
                            startup_ready=self._startup_ready,
                            startup_timeout=self.config.heartbeat_timeout_seconds,
                            event_log=self.event_log,
                        )
                    ),
                    asyncio.create_task(self._collect_metrics_loop()),
                ]
            )

            if self.config.bootstrap_peers:
                self._background_tasks.append(
                    asyncio.create_task(
                        app.probe_bootstrap_peers_loop(
                            self.node,
                            self.transport,
                            self.peer_registry,
                            self.config.bootstrap_peers,
                            self.config.heartbeat_interval_seconds,
                            tcp_port=tcp_port,
                        )
                    )
                )

            if self.enable_terminal_dashboard:
                self._background_tasks.append(
                    asyncio.create_task(
                        run_dashboard(
                            node=self.node,
                            config=self.config,
                            peer_registry=self.peer_registry,
                            cpu_state=self.cpu_state,
                            resource_state=self.resource_state,
                            dht=self.dht,
                            task_executor=self.task_executor,
                            udp_address=address,
                            tcp_server=self.tcp_server,
                            started_at=self.started_at,
                        )
                    )
                )

            self._started = True
            self.event_log.record(
                "runtime",
                f"Node {self.node.node_id} started on UDP {address}",
            )
        except Exception:
            await self.stop()
            raise

    async def _collect_metrics_loop(self, interval: float = 1.0) -> None:
        while True:
            try:
                self.record_metrics_snapshot()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Metrics collection cycle failed")
            await asyncio.sleep(interval)

    def record_metrics_snapshot(self) -> dict[str, Any]:
        """Sample current real runtime metrics into MetricsCollector."""
        peers = self.peer_registry.get_all_peers()
        active_peers = sum(1 for p in peers if p.status == PeerStatus.ACTIVE)
        snapshot = self.resource_state.get("snapshot")
        tasks = (
            self.task_executor.task_queue.get_all_tasks()
            if self.task_executor is not None
            else []
        )
        completed_durations: list[float] = []
        completed_count = 0
        failed_count = 0
        running_count = 0
        pending_count = 0
        for task in tasks:
            if task.status.value == "COMPLETED":
                completed_count += 1
                if self.task_executor is not None:
                    res = self.task_executor.get_result(task.task_id)
                    if res and isinstance(
                        res.get("execution_duration_seconds"), (int, float)
                    ):
                        completed_durations.append(
                            float(res["execution_duration_seconds"])
                        )
            elif task.status.value == "FAILED":
                failed_count += 1
            elif task.status.value == "RUNNING":
                running_count += 1
            elif task.status.value == "PENDING":
                pending_count += 1

        avg_latency = (
            round(sum(completed_durations) / len(completed_durations), 6)
            if completed_durations
            else None
        )
        rtts = (
            list(self.heartbeat_manager.response_times.values())
            if self.heartbeat_manager is not None
            else []
        )
        avg_rtt = round(sum(rtts) / len(rtts), 6) if rtts else None
        uptime_minutes = max(
            1 / 60.0,
            ((time.time() - self.started_at) / 60.0) if self.started_at else 1 / 60.0,
        )
        throughput = round(completed_count / uptime_minutes, 2)

        return self.metrics_collector.record_sample(
            cpu_percent=self.cpu_state.get("cpu_percent"),
            ram_percent=getattr(snapshot, "ram_percent", None),
            ram_available_mb=getattr(snapshot, "ram_available_mb", None),
            active_peers=active_peers,
            known_peers=len(peers),
            pending_tasks=pending_count,
            running_tasks=running_count,
            completed_tasks=completed_count,
            failed_tasks=failed_count,
            avg_execution_latency_s=avg_latency,
            avg_heartbeat_rtt_s=avg_rtt,
            gossip_updates_received=self.gossip_engine.updates_received,
            throughput_tasks_per_min=throughput,
        )

    def announce_departure(self) -> None:
        """Notify active peers via UDP NODE_LEAVE during graceful shutdown."""
        if self.transport is None or self.transport.is_closing():
            return
        leave_msg = Message(
            type=MessageType.NODE_LEAVE,
            sender_id=self.node.node_id,
            payload={"reason": "graceful_shutdown"},
        )
        encoded = encode_message(leave_msg)
        for peer in self.peer_registry.get_all_peers(status=PeerStatus.ACTIVE):
            if peer.node_id == self.node.node_id:
                continue
            try:
                self.transport.sendto(encoded, (peer.host, peer.port))
            except OSError:
                continue

    async def stop(self) -> None:
        """Gracefully stop heartbeat, background tasks, servers, and transports."""
        if self._started:
            self.announce_departure()

        if self.heartbeat_manager is not None:
            self.heartbeat_manager.stop()
            self.heartbeat_manager = None
            logging.info("Heartbeat manager stopped.")

        for task in self._background_tasks:
            task.cancel()
        for task in self._background_tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:
                logging.exception("Background task failed during shutdown.")
        self._background_tasks.clear()

        if self.web_dashboard is not None:
            try:
                await self.web_dashboard.close()
                logging.info("Browser dashboard closed.")
            except Exception:
                logging.exception("Error closing browser dashboard.")
            self.web_dashboard = None

        if self.tcp_server is not None:
            try:
                await self.tcp_server.close()
                logging.info("TCP listener closed.")
            except Exception:
                logging.exception("Error closing TCP listener.")
            self.tcp_server = None

        if self.dht is not None:
            self.dht.attach_transport(None)

        if self.transport is not None:
            self.transport.close()
            self.transport = None
            logging.info("UDP listener closed.")

        self._teardown_file_logging()
        self._started = False

    def _setup_file_logging(self) -> None:
        runtime_log_file = os.environ.get("MESHWEAVER_LOG_FILE")
        if not runtime_log_file:
            return
        self._runtime_log_handler = logging.FileHandler(
            runtime_log_file,
            encoding="utf-8",
        )
        self._runtime_log_handler.setLevel(logging.INFO)
        self._runtime_log_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s: %(message)s")
        )
        self._runtime_log_queue_handler = QueueHandler(SimpleQueue())
        self._runtime_log_queue_handler.setLevel(logging.INFO)
        self._runtime_log_listener = QueueListener(
            self._runtime_log_queue_handler.queue,
            self._runtime_log_handler,
            respect_handler_level=True,
        )
        logging.getLogger().addHandler(self._runtime_log_queue_handler)
        self._runtime_log_listener.start()

    def _teardown_file_logging(self) -> None:
        if self._runtime_log_queue_handler is not None:
            logging.getLogger().removeHandler(self._runtime_log_queue_handler)
            self._runtime_log_queue_handler = None
        if self._runtime_log_listener is not None:
            self._runtime_log_listener.stop()
            self._runtime_log_listener = None
        if self._runtime_log_handler is not None:
            self._runtime_log_handler.close()
            self._runtime_log_handler = None

    async def submit_task(
        self,
        task_type: str,
        payload: dict[str, Any],
        *,
        preferred_worker_id: str | None = None,
        name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> Task:
        if self.task_executor is None:
            raise RuntimeError("Runtime is not started")
        return await self.task_executor.submit_task(
            task_type,
            payload,
            preferred_worker_id=preferred_worker_id,
            name=name,
            timeout_seconds=timeout_seconds,
        )

    async def submit_callable(
        self,
        function: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Task:
        if self.task_executor is None:
            raise RuntimeError("Runtime is not started")
        return await self.task_executor.submit_serialized_task(
            function,
            *args,
            **kwargs,
        )
