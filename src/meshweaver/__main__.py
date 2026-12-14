import argparse
import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone
from logging.handlers import QueueHandler, QueueListener
from queue import SimpleQueue

from .cli.dashboard import run_dashboard
from .config import NodeConfig
from .monitoring.resource_monitor import (
    ResourceMonitor,
    ResourceMonitorError,
    ResourceSnapshot,
)
from .network.dht import KademliaDHT
from .network.discovery import PeerDiscovery
from .network.heartbeat import HeartbeatManager
from .network.peer_registry import PeerRegistry, PeerStatus
from .network.protocol import Message, decode_message, encode_message
from .network.tcp import (
    MeshWeaverTCPClient,
    MeshWeaverTCPConnection,
    MeshWeaverTCPServer,
    build_client_ssl_context,
    build_server_ssl_context,
)
from .network.udp import start_udp_listener
from .node import Node
from .security.replay import ReplayGuard
from .security.signatures import sign_message, verify_message_signature
from .security.task_authorization import authorize_serialized_peer
from .tasks.executor import SERIALIZED_TASK_TYPE, TaskExecutor

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)


class ThreadSafeUDPTransport:
    """Allow background threads to send through an asyncio UDP transport."""

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        transport: asyncio.DatagramTransport,
    ) -> None:
        self.loop = loop
        self.transport = transport

    def send(self, data: bytes, address: tuple[str, int]) -> None:
        """Schedule UDP sending safely on the asyncio event loop."""
        self.loop.call_soon_threadsafe(
            self.transport.sendto,
            data,
            address,
        )


async def sample_cpu_loop(
    monitor: ResourceMonitor,
    cpu_state: dict[str, float | None],
    resource_state: dict[str, ResourceSnapshot | None],
    interval: float = 2.0,
) -> None:
    """Refresh CPU and RAM snapshots without blocking the event loop."""
    while True:
        try:
            snapshot = await monitor.collect()
            cpu_state["cpu_percent"] = snapshot.cpu_percent
            resource_state["snapshot"] = snapshot

        except ResourceMonitorError as exc:
            logging.debug("Resource sample skipped: %s", exc)

        except asyncio.CancelledError:
            raise

        except Exception:
            logging.exception("CPU/RAM sampling cycle failed.")

        await asyncio.sleep(interval)


async def monitor_resource_usage(
    node_id: str,
    peer_registry: PeerRegistry,
    transport: asyncio.DatagramTransport,
    resource_state: dict[str, ResourceSnapshot | None],
    interval: float = 5.0,
    dht: KademliaDHT | None = None,
    task_executor: TaskExecutor | None = None,
) -> None:
    """Send the latest CPU and RAM snapshot to every active peer."""
    while True:
        try:
            snapshot = resource_state["snapshot"]

            if snapshot is not None:
                payload = {
                    "cpu_percent": snapshot.cpu_percent,
                    "ram_percent": snapshot.ram_percent,
                    "ram_total_mb": snapshot.ram_total_mb,
                    "ram_available_mb": snapshot.ram_available_mb,
                    "timestamp": snapshot.timestamp,
                }
                if task_executor is not None:
                    payload["active_tasks"] = task_executor.active_task_count

                message = Message(
                    type="RESOURCE_UPDATE",
                    sender_id=node_id,
                    payload=payload,
                )

                encoded_message = encode_message(message)
                active_peers = [
                    peer
                    for peer in peer_registry.get_all_peers(status=PeerStatus.ACTIVE)
                    if peer.node_id != node_id
                ]
                target_peers = []
                dht_peer_ids: set[str] = set()

                if dht is not None:
                    dht_neighbours = dht.get_closest_local_peers(
                        target_id=node_id,
                    )
                    dht_peer_ids = {peer.node_id for peer in dht_neighbours}

                target_peers = sorted(
                    active_peers,
                    key=lambda peer: (
                        peer.node_id not in dht_peer_ids,
                        peer.node_id,
                    ),
                )

                for peer in target_peers:
                    transport.sendto(
                        encoded_message,
                        (peer.host, peer.port),
                    )

        except asyncio.CancelledError:
            raise

        except Exception:
            logging.exception("Resource monitoring cycle failed.")

        await asyncio.sleep(interval)


async def dispatch_tasks_loop(
    task_executor: TaskExecutor,
    interval: float = 0.5,
    startup_ready: asyncio.Event | None = None,
) -> None:
    """Continuously requeue orphaned tasks and dispatch pending tasks."""
    if startup_ready is not None:
        await startup_ready.wait()

    while True:
        try:
            requeued = await task_executor.requeue_orphaned_tasks()

            for task_id in requeued:
                logging.warning(
                    "Requeued orphaned task as %s",
                    task_id,
                )

            dispatched = await task_executor.dispatch_next()

            if dispatched is not None:
                task, target_peer_id = dispatched

                logging.info(
                    "Dispatched task %s (%s) to peer %s on assignment attempt %d",
                    task.task_id,
                    task.task_type,
                    target_peer_id,
                    task_executor._assignment_attempts.get(task.task_id, 0),
                )

        except asyncio.CancelledError:
            raise

        except Exception:
            logging.exception("Task dispatch cycle failed.")

        await asyncio.sleep(interval)


async def probe_bootstrap_peers_loop(
    node: Node,
    transport: asyncio.DatagramTransport,
    peer_registry: PeerRegistry,
    bootstrap_peers: list[tuple[str, int]],
    interval: float,
    tcp_port: int | None = None,
) -> None:
    """Ensure bootstrap peers without an ACTIVE registry record are probed."""
    while True:
        await asyncio.sleep(interval)

        for host, port in bootstrap_peers:
            existing = peer_registry.get_peer_by_address(host, port)

            if existing is not None and existing.status == PeerStatus.ACTIVE:
                continue

            ping = Message(
                type="PING",
                sender_id=node.node_id,
                payload={
                    "target": f"{host}:{port}",
                    **({"tcp_port": tcp_port} if tcp_port is not None else {}),
                },
            )

            transport.sendto(
                encode_message(ping),
                (host, port),
            )

            logging.debug(
                "Bootstrap probe PING sent to %s:%s",
                host,
                port,
            )


async def dht_lookup_loop(
    dht: KademliaDHT,
    node_id: str,
    interval: float,
    peer_registry: PeerRegistry | None = None,
    startup_ready: asyncio.Event | None = None,
    startup_timeout: float = 15.0,
) -> None:
    """Periodically synchronize peers and perform network-level DHT lookups."""
    first_pass = True

    while True:
        is_startup_pass = first_pass

        if first_pass:
            await asyncio.sleep(min(1.0, interval))
            first_pass = False

        try:
            dht.sync_from_registry()

            if dht.routing_table.peer_count() > 0:
                result = await dht.lookup_peers(target_id=node_id)

                if peer_registry is not None:
                    for candidate in result.peers:
                        if candidate.node_id == node_id:
                            continue

                        if peer_registry.get_peer(candidate.node_id) is None:
                            peer_registry.register_peer(
                                node_id=candidate.node_id,
                                host=candidate.host,
                                port=candidate.port,
                                status=PeerStatus.INACTIVE,
                            )

                    if is_startup_pass and startup_ready is not None:
                        expected_peer_ids = {
                            peer.node_id
                            for peer in result.peers
                            if peer.node_id != node_id
                        }
                        deadline = asyncio.get_running_loop().time() + startup_timeout

                        while expected_peer_ids:
                            ready_peer_ids = set()
                            for peer_id in expected_peer_ids:
                                peer = peer_registry.get_peer(peer_id)
                                if (
                                    peer is None
                                    or peer.status != PeerStatus.ACTIVE
                                    or peer.cpu_percent is None
                                    or peer.ram_available_mb is None
                                    or peer.resource_timestamp is None
                                ):
                                    continue

                                try:
                                    resource_timestamp = datetime.fromisoformat(
                                        peer.resource_timestamp.replace(
                                            "Z", "+00:00"
                                        ).replace("z", "+00:00")
                                    )
                                except ValueError:
                                    continue

                                if (
                                    resource_timestamp.tzinfo is None
                                    or resource_timestamp.utcoffset() is None
                                ):
                                    continue

                                resource_age = (
                                    datetime.now(timezone.utc)
                                    - resource_timestamp.astimezone(timezone.utc)
                                ).total_seconds()
                                if -5.0 <= resource_age <= startup_timeout:
                                    ready_peer_ids.add(peer_id)

                            if ready_peer_ids == expected_peer_ids:
                                logging.info(
                                    "DHT startup convergence complete: %d "
                                    "discovered peers have fresh health and "
                                    "resource telemetry.",
                                    len(expected_peer_ids),
                                )
                                break

                            remaining = deadline - asyncio.get_running_loop().time()
                            if remaining <= 0:
                                logging.warning(
                                    "DHT startup convergence timed out: %d/%d "
                                    "discovered peers have fresh health and "
                                    "resource telemetry.",
                                    len(ready_peer_ids),
                                    len(expected_peer_ids),
                                )
                                break

                            await asyncio.sleep(min(0.1, remaining))
                        if not expected_peer_ids:
                            logging.info(
                                "DHT startup convergence complete: no remote "
                                "peers were returned by the first DHT lookup."
                            )

                logging.info(
                    "DHT lookup completed: %d peers, %d queried, "
                    "%d failed, %d newly discovered, %d iterations",
                    len(result.peers),
                    len(result.queried_peer_ids),
                    len(result.failed_peer_ids),
                    result.discovered_count,
                    result.iterations,
                )

        except asyncio.CancelledError:
            raise

        except Exception:
            logging.exception("DHT lookup cycle failed.")

        finally:
            if startup_ready is not None and not startup_ready.is_set():
                startup_ready.set()

        await asyncio.sleep(interval)


async def monitor_peer_status(
    peer_registry: PeerRegistry,
) -> None:
    """Log peer status changes detected in the registry."""
    previous_statuses: dict[str, str] = {}

    while True:
        peers = peer_registry.get_all_peers()
        active_ids = {peer.node_id for peer in peers}

        for stale_id in list(previous_statuses):
            if stale_id not in active_ids:
                del previous_statuses[stale_id]

        for peer in peers:
            current_status = getattr(
                peer.status,
                "value",
                str(peer.status),
            )

            if peer.node_id not in previous_statuses:
                previous_statuses[peer.node_id] = current_status
                continue

            previous_status = previous_statuses[peer.node_id]

            if previous_status != current_status:
                logging.warning(
                    "Peer %s status changed: %s -> %s",
                    peer.node_id,
                    previous_status,
                    current_status,
                )

                previous_statuses[peer.node_id] = current_status

        await asyncio.sleep(1)


def _verify_serialized_message(
    message: Message,
    config: NodeConfig | None,
    replay_guard: ReplayGuard | None,
) -> bool:
    """Require a valid peer HMAC and reject stale/replayed serialized messages."""
    if config is None:
        return False
    signing_key = config.peer_signing_keys.get(message.sender_id)
    if signing_key is None or not verify_message_signature(message, signing_key):
        logging.warning(
            "Rejected serialized %s with missing/invalid HMAC from %s",
            message.type,
            message.sender_id,
        )
        return False
    if replay_guard is not None and not replay_guard.accept(message):
        logging.warning(
            "Rejected stale or replayed serialized %s from %s",
            message.type,
            message.sender_id,
        )
        return False
    return True


def _sign_serialized_result(
    request: Message,
    result: Message,
    config: NodeConfig | None,
) -> None:
    """Sign a serialized-task result using the requester's shared key."""
    if (
        request.type != "TASK_ASSIGN"
        or request.payload.get("task_type") != SERIALIZED_TASK_TYPE
    ):
        return
    if config is None:
        raise RuntimeError("Cannot sign serialized TASK_RESULT without runtime config")
    signing_key = config.peer_signing_keys.get(request.sender_id)
    if signing_key is None:
        raise RuntimeError(
            f"No shared signing key configured for peer {request.sender_id!r}"
        )
    sign_message(result, signing_key)


async def _run_and_reply_task(
    message: Message,
    addr: tuple[str, int],
    transport: asyncio.DatagramTransport,
    task_executor: TaskExecutor,
    config: NodeConfig | None = None,
) -> None:
    """Execute an incoming TASK_ASSIGN and send back TASK_RESULT."""
    try:
        result_msg = await task_executor.execute_assigned_task(message)
        _sign_serialized_result(message, result_msg, config)

        transport.sendto(
            encode_message(result_msg),
            addr,
        )

        logging.info(
            "TASK_RESULT sent for task %s (%s, execution %.6fs) to %s:%s",
            result_msg.payload.get("task_id"),
            result_msg.payload.get("status"),
            result_msg.payload.get("execution_duration_seconds", 0.0),
            addr[0],
            addr[1],
        )
    except asyncio.CancelledError:
        raise
    except Exception:
        logging.exception(
            "Failed to execute or return task %s to %s:%s",
            message.payload.get("task_id"),
            addr[0],
            addr[1],
        )


async def handle_tcp_message(
    message: Message,
    connection: MeshWeaverTCPConnection,
    node: Node,
    peer_registry: PeerRegistry,
    task_executor: TaskExecutor,
    tcp_client: MeshWeaverTCPClient,
    udp_transport: asyncio.DatagramTransport,
    config: NodeConfig | None = None,
    replay_guard: ReplayGuard | None = None,
) -> None:
    """Validate and handle task messages received over TCP."""
    if message.sender_id == node.node_id:
        logging.debug("Ignoring TCP message from this node.")
        return

    peer = peer_registry.get_peer(message.sender_id)
    remote_address = connection.peer_address

    if peer is None:
        logging.warning(
            "Ignoring TCP message from unknown peer %s",
            message.sender_id,
        )
        return

    if remote_address is None or remote_address[0] != peer.host:
        logging.warning(
            "Ignoring TCP message from unexpected address for %s",
            message.sender_id,
        )
        return

    if (
        message.type == "TASK_ASSIGN"
        and message.payload.get("task_type") == SERIALIZED_TASK_TYPE
    ):
        trusted = authorize_serialized_peer(
            message.sender_id,
            remote_address,
            config.trusted_serialized_peers if config is not None else (),
            transport="tcp",
        )
        if not trusted:
            logging.warning(
                "Rejected serialized TASK_ASSIGN from unauthorized TCP peer %s",
                message.sender_id,
            )
            return
        if not _verify_serialized_message(message, config, replay_guard):
            return

    if message.type == "TASK_RESULT" and task_executor.expects_serialized_result(
        message
    ):
        trusted = authorize_serialized_peer(
            message.sender_id,
            remote_address,
            config.trusted_serialized_peers if config is not None else (),
            transport="tcp",
        )
        if not trusted:
            logging.warning(
                "Rejected serialized TASK_RESULT from unauthorized TCP peer %s",
                message.sender_id,
            )
            return
        if not _verify_serialized_message(message, config, replay_guard):
            return

    if message.type == "TASK_ASSIGN":
        logging.info(
            "TCP TASK_ASSIGN received from %s for task %s",
            message.sender_id,
            message.payload.get("task_id"),
        )

        result_msg = await task_executor.execute_assigned_task(message)
        _sign_serialized_result(message, result_msg, config)

        if peer.tcp_port is not None:
            await tcp_client.send_message(
                peer.host,
                peer.tcp_port,
                result_msg,
            )

            logging.info(
                "TCP TASK_RESULT sent for task %s to %s",
                result_msg.payload.get("task_id"),
                message.sender_id,
            )

        else:
            udp_transport.sendto(
                encode_message(result_msg),
                (peer.host, peer.port),
            )

            logging.info(
                "UDP fallback TASK_RESULT sent for task %s to %s",
                result_msg.payload.get("task_id"),
                message.sender_id,
            )

    elif message.type == "TASK_RESULT":
        accepted = task_executor.handle_result_message(message)

        if accepted:
            result = task_executor.get_result(message.payload["task_id"])
            result_text = repr(result.get("output")) if result is not None else "N/A"
            task = task_executor.task_queue.get_task(message.payload["task_id"])
            output = result.get("output") if result is not None else None
            if (
                task is not None
                and task.task_type == "primes_up_to"
                and isinstance(output, dict)
                and isinstance(output.get("primes"), list)
            ):
                primes = output["primes"]
                result_text = (
                    f"limit={output.get('limit')}, count={len(primes)}, "
                    f"first={primes[0] if primes else None}, "
                    f"last={primes[-1] if primes else None}"
                )
            elif len(result_text) > 240:
                result_text = result_text[:237] + "..."
            logging.info(
                "TCP TASK_RESULT accepted for task %s from %s on assignment "
                "attempt %d (execution %.6fs): %s",
                message.payload.get("task_id"),
                message.sender_id,
                message.payload.get("assignment_attempt", 0),
                message.payload.get("execution_duration_seconds", 0.0),
                result_text,
            )
        else:
            logging.warning(
                "TCP TASK_RESULT rejected for task %s from %s",
                message.payload.get("task_id"),
                message.sender_id,
            )

    else:
        logging.warning(
            "Ignoring unsupported TCP message type %s from %s",
            message.type,
            message.sender_id,
        )


def handle_message(
    message: Message,
    addr: tuple[str, int],
    transport: asyncio.DatagramTransport,
    node: Node,
    discovery: PeerDiscovery,
    heartbeat_manager: HeartbeatManager,
    peer_registry: PeerRegistry,
    task_executor: TaskExecutor | None = None,
    dht: KademliaDHT | None = None,
    config: NodeConfig | None = None,
    replay_guard: ReplayGuard | None = None,
) -> None:
    """Handle incoming MeshWeaver messages."""
    if message.sender_id == node.node_id:
        logging.debug("Ignoring message from this node.")
        return

    serialized_assignment = (
        message.type == "TASK_ASSIGN"
        and message.payload.get("task_type") == SERIALIZED_TASK_TYPE
    )
    serialized_result = (
        message.type == "TASK_RESULT"
        and task_executor is not None
        and task_executor.expects_serialized_result(message)
    )

    if serialized_assignment or serialized_result:
        peer = peer_registry.get_peer(message.sender_id)
        if peer is None or (peer.host, peer.port) != addr:
            logging.warning(
                "Rejected serialized %s from %s at unexpected UDP endpoint %s:%s",
                message.type,
                message.sender_id,
                addr[0],
                addr[1],
            )
            return

        if not authorize_serialized_peer(
            message.sender_id,
            addr,
            config.trusted_serialized_peers if config is not None else (),
            transport="udp",
        ):
            logging.warning(
                "Rejected serialized %s from unauthorized UDP peer %s",
                message.type,
                message.sender_id,
            )
            return

        if not _verify_serialized_message(message, config, replay_guard):
            return

    if message.type in ("FIND_NODE", "NODES"):
        if dht is not None:
            dht.handle_message(
                message,
                addr,
                transport,
            )
        else:
            logging.warning("Ignoring DHT message because DHT is not initialized.")

        return

    if message.type in ("PING", "PONG"):
        peer = discovery.handle_discovery_message(
            message,
            addr,
        )

        if dht is not None:
            dht.sync_from_registry()

        logging.info(
            "Peer discovered/updated: %s at %s:%s",
            peer.node_id,
            peer.host,
            peer.port,
        )

    if message.type == "PING":
        logging.info(
            "PING received from node: %s",
            message.sender_id,
        )

        response = heartbeat_manager.build_pong(message)

        transport.sendto(
            encode_message(response),
            addr,
        )

        logging.info(
            "PONG sent to %s:%s",
            addr[0],
            addr[1],
        )

    elif message.type == "PONG":
        logging.info(
            "PONG received from node: %s",
            message.sender_id,
        )

        rtt = heartbeat_manager.handle_message(message)

        if rtt is not None:
            logging.info(
                "Heartbeat successful with %s (RTT: %.4f seconds)",
                message.sender_id,
                rtt,
            )
        else:
            logging.info("PONG received; no matching heartbeat request was pending.")

    elif message.type == "RESOURCE_UPDATE":
        peer = peer_registry.get_peer(message.sender_id)

        if peer is None:
            logging.warning(
                "Ignoring RESOURCE_UPDATE from unknown peer %s",
                message.sender_id,
            )
            return

        if (peer.host, peer.port) != addr:
            logging.warning(
                "Ignoring RESOURCE_UPDATE from unexpected address for %s",
                message.sender_id,
            )
            return

        raw_ts = message.payload["timestamp"]

        parsed_ts = datetime.fromisoformat(
            raw_ts.replace("Z", "+00:00").replace(
                "z",
                "+00:00",
            )
        ).astimezone(timezone.utc)

        now_utc = datetime.now(timezone.utc)
        age_seconds = (now_utc - parsed_ts).total_seconds()

        if age_seconds < -5.0 or age_seconds > 15.0:
            logging.warning(
                "Ignoring stale/skewed RESOURCE_UPDATE from %s (age=%.2fs)",
                message.sender_id,
                age_seconds,
            )
            return

        if peer.resource_timestamp is not None:
            try:
                existing_ts = datetime.fromisoformat(
                    peer.resource_timestamp.replace(
                        "Z",
                        "+00:00",
                    ).replace(
                        "z",
                        "+00:00",
                    )
                ).astimezone(timezone.utc)

                if parsed_ts <= existing_ts:
                    logging.debug(
                        "Ignoring out-of-order RESOURCE_UPDATE from %s",
                        message.sender_id,
                    )
                    return

            except ValueError:
                pass

        peer_registry.update_peer(
            message.sender_id,
            cpu_percent=message.payload["cpu_percent"],
            ram_percent=message.payload["ram_percent"],
            ram_total_mb=message.payload["ram_total_mb"],
            ram_available_mb=message.payload["ram_available_mb"],
            resource_timestamp=raw_ts,
            refresh_last_seen=False,
            active_tasks=message.payload.get("active_tasks"),
        )

        logging.info(
            "Resource update from %s: CPU %.2f%%, RAM %.2f%%",
            message.sender_id,
            message.payload["cpu_percent"],
            message.payload["ram_percent"],
        )

    elif message.type == "TASK_ASSIGN" and task_executor is not None:
        logging.info(
            "TASK_ASSIGN received from %s for task %s",
            message.sender_id,
            message.payload.get("task_id"),
        )

        asyncio.create_task(
            _run_and_reply_task(
                message,
                addr,
                transport,
                task_executor,
                config,
            )
        )

    elif message.type == "TASK_RESULT" and task_executor is not None:
        accepted = task_executor.handle_result_message(message)

        if accepted:
            logging.info(
                "TASK_RESULT received for task %s: %s",
                message.payload.get("task_id"),
                message.payload,
            )

    elif message.type == "ERROR":
        logging.error(
            "ERROR received from node %s: %s",
            message.sender_id,
            message.payload,
        )


async def run_node(
    config: NodeConfig,
    send_ping: bool,
    initial_task: tuple[str, dict] | None = None,
    initial_tasks: list[tuple[str, dict]] | None = None,
) -> None:
    """Start a MeshWeaver node with discovery, monitoring, and task execution."""
    started_at = time.time()
    startup_ready = asyncio.Event()
    runtime_log_file = os.environ.get("MESHWEAVER_LOG_FILE")
    runtime_log_handler = None
    runtime_log_listener = None
    runtime_log_queue_handler = None
    if runtime_log_file:
        runtime_log_handler = logging.FileHandler(
            runtime_log_file,
            encoding="utf-8",
        )
        runtime_log_handler.setLevel(logging.INFO)
        runtime_log_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s: %(message)s")
        )
        runtime_log_queue_handler = QueueHandler(SimpleQueue())
        runtime_log_queue_handler.setLevel(logging.INFO)
        runtime_log_listener = QueueListener(
            runtime_log_queue_handler.queue,
            runtime_log_handler,
            respect_handler_level=True,
        )
        logging.getLogger().addHandler(runtime_log_queue_handler)
        runtime_log_listener.start()

    node = Node()
    peer_registry = PeerRegistry()
    discovery = PeerDiscovery(peer_registry)

    resource_monitor = ResourceMonitor()

    cpu_state: dict[str, float | None] = {"cpu_percent": None}

    resource_state: dict[str, ResourceSnapshot | None] = {"snapshot": None}

    transport = None
    heartbeat_manager = None
    task_executor = None

    tcp_server: MeshWeaverTCPServer | None = None

    # TLS is optional. NodeConfig validates that the certificate, private
    # key, and CA file are either all supplied or all omitted.
    tcp_server_ssl_context = None
    tcp_client_ssl_context = None

    if config.tls_certfile is not None:
        tcp_server_ssl_context = build_server_ssl_context(
            certfile=config.tls_certfile,
            keyfile=config.tls_keyfile,
            ca_file=config.tls_ca_file,
        )
        tcp_client_ssl_context = build_client_ssl_context(
            certfile=config.tls_certfile,
            keyfile=config.tls_keyfile,
            ca_file=config.tls_ca_file,
        )
        logging.info("Mutual TLS is enabled for TCP task transport.")

    # Preserve the original no-argument construction when TLS is disabled.
    tcp_client = (
        MeshWeaverTCPClient(ssl_context=tcp_client_ssl_context)
        if tcp_client_ssl_context is not None
        else MeshWeaverTCPClient()
    )
    dht: KademliaDHT | None = None

    background_tasks: list[asyncio.Task] = []
    replay_guard = ReplayGuard()

    try:
        transport, _protocol = await start_udp_listener(
            config.listen_host,
            config.listen_port,
            decoder=decode_message,
            message_handler=lambda message, addr, udp_transport: (
                handle_message(
                    message,
                    addr,
                    udp_transport,
                    node,
                    discovery,
                    heartbeat_manager,
                    peer_registry,
                    task_executor,
                    dht,
                    config,
                    replay_guard,
                )
                if heartbeat_manager is not None
                else None
            ),
        )

        address = transport.get_extra_info("sockname")

        loop = asyncio.get_running_loop()

        heartbeat_transport = ThreadSafeUDPTransport(
            loop,
            transport,
        )

        dht = KademliaDHT(
            local_node_id=node.node_id,
            registry=peer_registry,
            transport=transport,
        )

        discovery.attach_dht(dht)

        logging.info("Kademlia DHT initialized.")

        task_executor = TaskExecutor(
            node_id=node.node_id,
            transport=transport,
            peer_registry=peer_registry,
            config=config,
            tcp_client=tcp_client,
        )

        tcp_server_options = {}
        if tcp_server_ssl_context is not None:
            tcp_server_options["ssl_context"] = tcp_server_ssl_context

        tcp_server = MeshWeaverTCPServer(
            config.listen_host,
            config.tcp_listen_port,
            lambda message, connection: handle_tcp_message(
                message,
                connection,
                node,
                peer_registry,
                task_executor,
                tcp_client,
                transport,
                config,
                replay_guard,
            ),
            **tcp_server_options,
        )

        await tcp_server.start()

        tcp_address = tcp_server.address
        tcp_port = tcp_address[1]

        logging.info(
            "TCP task transport listening on %s:%s",
            tcp_address[0],
            tcp_port,
        )

        heartbeat_manager = HeartbeatManager(
            node_id=node.node_id,
            transport=heartbeat_transport,
            peer_registry=peer_registry,
            interval=config.heartbeat_interval_seconds,
            timeout=config.heartbeat_timeout_seconds,
            cpu_provider=lambda: cpu_state["cpu_percent"],
            tcp_port=tcp_port,
            active_tasks_provider=lambda: (
                task_executor.active_task_count if task_executor is not None else 0
            ),
        )

        if send_ping:
            if not config.bootstrap_peers:
                raise ValueError("A bootstrap peer is required when --ping is enabled.")

            bootstrap_host, bootstrap_port = config.bootstrap_peers[0]

            ping = Message(
                type="PING",
                sender_id=node.node_id,
                payload={
                    "target": f"{bootstrap_host}:{bootstrap_port}",
                    "tcp_port": tcp_port,
                },
            )

            transport.sendto(
                encode_message(ping),
                (bootstrap_host, bootstrap_port),
            )

            logging.info(
                "Initial PING sent to %s:%s",
                bootstrap_host,
                bootstrap_port,
            )

        if initial_task is not None:
            task_type, task_payload = initial_task

            queued = await task_executor.submit_task(
                task_type,
                task_payload,
            )

            logging.info(
                "Enqueued initial task %s (%s)",
                queued.task_id,
                queued.task_type,
            )

        if initial_tasks:
            for task_type, task_payload in initial_tasks:
                queued = await task_executor.submit_task(
                    task_type,
                    task_payload,
                )
                logging.info(
                    "Enqueued initial task %s (%s)",
                    queued.task_id,
                    queued.task_type,
                )

        heartbeat_manager.start()

        logging.info("Heartbeat manager started.")

        background_tasks.extend(
            [
                asyncio.create_task(monitor_peer_status(peer_registry)),
                asyncio.create_task(
                    sample_cpu_loop(
                        resource_monitor,
                        cpu_state,
                        resource_state,
                    )
                ),
                asyncio.create_task(
                    monitor_resource_usage(
                        node.node_id,
                        peer_registry,
                        transport,
                        resource_state,
                        interval=config.heartbeat_interval_seconds,
                        dht=dht,
                        task_executor=task_executor,
                    )
                ),
                asyncio.create_task(
                    dispatch_tasks_loop(
                        task_executor,
                        startup_ready=startup_ready,
                    )
                ),
            ]
        )

        background_tasks.append(
            asyncio.create_task(
                dht_lookup_loop(
                    dht,
                    node.node_id,
                    config.heartbeat_interval_seconds,
                    peer_registry=peer_registry,
                    startup_ready=startup_ready,
                    startup_timeout=config.heartbeat_timeout_seconds,
                )
            )
        )

        if config.bootstrap_peers:
            background_tasks.append(
                asyncio.create_task(
                    probe_bootstrap_peers_loop(
                        node,
                        transport,
                        peer_registry,
                        config.bootstrap_peers,
                        config.heartbeat_interval_seconds,
                        tcp_port=tcp_port,
                    )
                )
            )

        logging.info(
            "Peer status, CPU/RAM monitoring, task dispatcher, and DHT lookup started."
        )

        background_tasks.append(
            asyncio.create_task(
                run_dashboard(
                    node=node,
                    config=config,
                    peer_registry=peer_registry,
                    cpu_state=cpu_state,
                    resource_state=resource_state,
                    dht=dht,
                    task_executor=task_executor,
                    udp_address=address,
                    tcp_server=tcp_server,
                    started_at=started_at,
                )
            )
        )

        await asyncio.Event().wait()

    finally:
        if heartbeat_manager is not None:
            heartbeat_manager.stop()
            logging.info("Heartbeat manager stopped.")

        for task in background_tasks:
            task.cancel()

        for task in background_tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:
                logging.exception("Background task failed during shutdown.")

        if tcp_server is not None:
            try:
                await tcp_server.close()
                logging.info("TCP listener closed.")
            except Exception:
                logging.exception("Error closing TCP listener.")

        if dht is not None:
            dht.attach_transport(None)

        if transport is not None:
            transport.close()
            logging.info("UDP listener closed.")

        if runtime_log_queue_handler is not None:
            logging.getLogger().removeHandler(runtime_log_queue_handler)
        if runtime_log_listener is not None:
            runtime_log_listener.stop()
        if runtime_log_handler is not None:
            runtime_log_handler.close()

        print("\nMeshWeaver node stopped.")


def main() -> None:
    """Start the application."""
    parser = argparse.ArgumentParser(description="Start a MeshWeaver network node.")

    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="IP address to listen on.",
    )

    parser.add_argument(
        "--port",
        type=int,
        default=9000,
        help="UDP listening port.",
    )

    parser.add_argument(
        "--peer-host",
        help="IP address of the bootstrap peer.",
    )

    parser.add_argument(
        "--peer-port",
        type=int,
        help="Port of the bootstrap peer.",
    )

    parser.add_argument(
        "--ping",
        action="store_true",
        help="Send an initial PING to the bootstrap peer.",
    )

    parser.add_argument(
        "--submit-task",
        action="append",
        default=[],
        help=(
            "Submit a task on startup as "
            "'<type>:<json_payload>' "
            "(repeatable; e.g. 'sum:{\"numbers\":[1,2,3]}')."
        ),
    )
    parser.add_argument(
        "--role",
        choices=("coordinator", "worker"),
        default="worker",
        help="Display role for this node (coordinator or worker).",
    )

    parser.add_argument(
        "--trusted-serialized-peer",
        action="append",
        default=[],
        metavar="NODE_ID,HOST,UDP_PORT",
        help=(
            "Authorize a peer for serialized task messages. "
            "May be specified multiple times."
        ),
    )

    parser.add_argument(
        "--peer-keys-file",
        help="JSON file mapping remote node IDs to shared HMAC keys.",
    )

    parser.add_argument(
        "--tls-certfile",
        help="PEM certificate file for mutual TLS on TCP connections.",
    )

    parser.add_argument(
        "--tls-keyfile",
        help="PEM private key file matching --tls-certfile.",
    )

    parser.add_argument(
        "--tls-ca-file",
        help="PEM CA bundle used to verify peer certificates.",
    )

    args = parser.parse_args()

    trusted_serialized_peers: list[tuple[str, str, int]] = []

    for entry in args.trusted_serialized_peer:
        parts = entry.split(",")

        if len(parts) != 3:
            parser.error(
                "--trusted-serialized-peer must follow 'NODE_ID,HOST,UDP_PORT'."
            )

        node_id, host, raw_port = (part.strip() for part in parts)

        if not node_id or not host or not raw_port:
            parser.error(
                "--trusted-serialized-peer requires "
                "non-empty NODE_ID, HOST, and UDP_PORT."
            )

        try:
            udp_port = int(raw_port)
        except ValueError:
            parser.error("--trusted-serialized-peer UDP_PORT must be an integer.")

        trusted_serialized_peers.append((node_id, host, udp_port))

    if (args.peer_host is None) != (args.peer_port is None):
        parser.error("--peer-host and --peer-port must be provided together.")

    if args.ping and args.peer_host is None:
        parser.error("--ping requires --peer-host and --peer-port.")

    initial_tasks: list[tuple[str, dict]] = []

    for submit_task in args.submit_task:
        if ":" not in submit_task:
            parser.error("--submit-task must follow '<task_type>:<json_payload>'.")

        task_type, raw_json = submit_task.split(":", maxsplit=1)

        try:
            parsed_payload = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            parser.error(f"Invalid JSON payload in --submit-task: {exc}")

        if not isinstance(parsed_payload, dict):
            parser.error("--submit-task JSON payload must be a JSON object.")
        if not task_type.strip():
            parser.error("--submit-task requires a non-empty task type.")

        initial_tasks.append((task_type.strip(), parsed_payload))

    peer_signing_keys: dict[str, str] = {}
    if args.peer_keys_file:
        try:
            with open(args.peer_keys_file, encoding="utf-8") as key_file:
                loaded_keys = json.load(key_file)
        except (OSError, json.JSONDecodeError) as exc:
            parser.error(f"Could not load --peer-keys-file: {exc}")
        if not isinstance(loaded_keys, dict) or not all(
            isinstance(peer_id, str) and isinstance(key, str)
            for peer_id, key in loaded_keys.items()
        ):
            parser.error("--peer-keys-file must map string node IDs to string keys")
        peer_signing_keys = loaded_keys

    try:
        config = NodeConfig(
            listen_host=args.host,
            listen_port=args.port,
            bootstrap_peers=(
                [(args.peer_host, args.peer_port)]
                if (args.peer_host is not None and args.peer_port is not None)
                else []
            ),
            trusted_serialized_peers=trusted_serialized_peers,
            peer_signing_keys=peer_signing_keys,
            tls_certfile=args.tls_certfile,
            tls_keyfile=args.tls_keyfile,
            tls_ca_file=args.tls_ca_file,
            role=args.role,
        )

    except ValueError as exc:
        parser.error(str(exc))

    try:
        asyncio.run(
            run_node(
                config,
                args.ping,
                initial_tasks=initial_tasks,
            )
        )

    except KeyboardInterrupt:
        print("\nShutdown requested by user.")


if __name__ == "__main__":
    main()
