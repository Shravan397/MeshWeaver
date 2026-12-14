"""Heartbeat management for MeshWeaver P2P nodes."""

from __future__ import annotations

import logging
import math
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from meshweaver.network.peer_registry import PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType, encode_message

logger = logging.getLogger(__name__)


@dataclass
class PendingHeartbeat:
    """Tracks an in-flight heartbeat PING awaiting a PONG reply."""

    peer_id: str
    message_id: str
    sent_at: float
    host: str = ""
    port: int = 0


class HeartbeatManager:
    """Continuously monitors registered peers via PING/PONG heartbeats."""

    def __init__(
        self,
        node_id: str,
        transport: Any,
        peer_registry: PeerRegistry,
        interval: float = 2.0,
        timeout: float = 5.0,
        clock: Callable[[], float] = time.time,
        cpu_provider: Callable[[], float | None] | None = None,
        probe_inactive: bool = True,
        tcp_port: int | None = None,
        active_tasks_provider: Callable[[], int] | None = None,
    ) -> None:
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("node_id must be a non-empty string")

        if interval <= 0:
            raise ValueError("interval must be greater than 0")

        if timeout <= 0:
            raise ValueError("timeout must be greater than 0")

        self.node_id = node_id
        self.transport = transport
        self.peer_registry = peer_registry
        self.interval = interval
        self.timeout = timeout
        self.clock = clock
        self.cpu_provider = cpu_provider
        self.active_tasks_provider = active_tasks_provider
        self.probe_inactive = probe_inactive
        self.tcp_port = tcp_port

        self._pending: dict[str, PendingHeartbeat] = {}
        self._response_times: dict[str, float] = {}

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        """Return True while the background heartbeat loop is active."""
        return self._thread is not None and self._thread.is_alive()

    @property
    def pending_requests(self) -> dict[str, PendingHeartbeat]:
        """Return a snapshot of currently pending heartbeat requests."""
        with self._lock:
            return dict(self._pending)

    @property
    def response_times(self) -> dict[str, float]:
        """Return a snapshot of recorded peer round-trip times in seconds."""
        with self._lock:
            return dict(self._response_times)

    def send_heartbeat(self, peer_id: str) -> str:
        """Send a PING message to a registered peer and track the request."""
        peer = self.peer_registry.get_peer(peer_id)

        if peer is None:
            raise KeyError(f"Unknown peer_id: {peer_id}")

        message_id = str(uuid.uuid4())
        sent_at = self.clock()

        ping_msg = Message(
            type=MessageType.PING,
            sender_id=self.node_id,
            message_id=message_id,
            timestamp=sent_at,
            payload={
                "target_id": peer_id,
                "tcp_port": self.tcp_port,
            },
        )

        encoded = encode_message(ping_msg)

        with self._lock:
            self._pending[message_id] = PendingHeartbeat(
                peer_id=peer_id,
                message_id=message_id,
                sent_at=sent_at,
                host=peer.host,
                port=peer.port,
            )

        send = getattr(self.transport, "sendto", None)

        if send is None:
            send = self.transport.send

        try:
            send(encoded, (peer.host, peer.port))

        except OSError as exc:
            with self._lock:
                self._pending.pop(message_id, None)

            logger.debug(
                "Heartbeat PING send to %s (%s:%s) encountered socket error: %s",
                peer_id,
                peer.host,
                peer.port,
                exc,
            )

        return message_id

    def build_pong(self, ping_message: Message) -> Message:
        """Create a PONG reply matching an incoming PING message."""
        payload: dict[str, Any] = {
            "ref_id": ping_message.message_id,
        }

        if self.tcp_port is not None:
            payload["tcp_port"] = self.tcp_port

        if self.cpu_provider is not None:
            cpu = self.cpu_provider()

            if (
                isinstance(cpu, (int, float))
                and not isinstance(cpu, bool)
                and math.isfinite(cpu)
                and 0 <= cpu <= 100
            ):
                payload["cpu_percent"] = float(cpu)

        if self.active_tasks_provider is not None:
            active_tasks = self.active_tasks_provider()
            if (
                isinstance(active_tasks, int)
                and not isinstance(active_tasks, bool)
                and active_tasks >= 0
            ):
                payload["active_tasks"] = active_tasks

        return Message(
            type=MessageType.PONG,
            sender_id=self.node_id,
            message_id=ping_message.message_id,
            timestamp=self.clock(),
            payload=payload,
        )

    def receive_pong(
        self,
        peer_id: str,
        message_id: str,
        cpu_percent: float | None = None,
        active_tasks: int | None = None,
    ) -> float | None:
        """Process a PONG and update peer status, last_seen and CPU."""
        with self._lock:
            pending = self._pending.get(message_id)

            if pending is None:
                return None

            same_peer = pending.peer_id == peer_id
            same_endpoint = False

            if not same_peer and pending.host and pending.port:
                registered = self.peer_registry.get_peer(peer_id)

                same_endpoint = (
                    registered is not None
                    and registered.host == pending.host
                    and registered.port == pending.port
                )

            if not same_peer and not same_endpoint:
                return None

            del self._pending[message_id]

            now = self.clock()
            rtt = max(0.0, now - pending.sent_at)

            if not same_peer:
                self._response_times.pop(pending.peer_id, None)

            self._response_times[peer_id] = rtt

        self.peer_registry.update_peer(
            peer_id,
            status=PeerStatus.ACTIVE,
            cpu_percent=cpu_percent,
            last_seen=now,
            refresh_last_seen=False,
            active_tasks=active_tasks,
        )

        return rtt

    def handle_message(self, message: Message) -> float | None:
        """Handle an incoming protocol Message if it is a PONG reply."""
        if message.type != MessageType.PONG:
            return None

        ref_id = message.payload.get("ref_id") or message.payload.get("message_id")

        target_msg_id = ref_id if isinstance(ref_id, str) else message.message_id

        raw_cpu = message.payload.get("cpu_percent")
        raw_active_tasks = message.payload.get("active_tasks")

        cpu_percent = (
            float(raw_cpu)
            if isinstance(raw_cpu, (int, float))
            and not isinstance(raw_cpu, bool)
            and math.isfinite(raw_cpu)
            and 0 <= raw_cpu <= 100
            else None
        )
        active_tasks = (
            raw_active_tasks
            if isinstance(raw_active_tasks, int)
            and not isinstance(raw_active_tasks, bool)
            and raw_active_tasks >= 0
            else None
        )

        return self.receive_pong(
            message.sender_id,
            target_msg_id,
            cpu_percent=cpu_percent,
            active_tasks=active_tasks,
        )

    def check_timeouts(self) -> list[str]:
        """Mark peers inactive only after their latest heartbeat expires.

        An older expired PING must never mark a peer inactive if a newer
        heartbeat is still pending or a newer successful PONG was received.
        """
        now = self.clock()
        expired: list[PendingHeartbeat] = []

        with self._lock:
            expired_ids = [
                message_id
                for message_id, pending in self._pending.items()
                if now - pending.sent_at > self.timeout
            ]

            for message_id in expired_ids:
                expired.append(self._pending.pop(message_id))

            outstanding_peers = {pending.peer_id for pending in self._pending.values()}

        timed_out_peers: list[str] = []

        for pending in expired:
            peer = self.peer_registry.get_peer(pending.peer_id)

            if peer is None:
                continue

            # A newer successful PONG proves the peer is reachable.
            if peer.last_seen > pending.sent_at:
                continue

            # Never let an older PING override a newer pending request.
            if pending.peer_id in outstanding_peers:
                continue

            self.peer_registry.update_peer(
                pending.peer_id,
                status=PeerStatus.INACTIVE,
                refresh_last_seen=False,
            )

            if pending.peer_id not in timed_out_peers:
                timed_out_peers.append(pending.peer_id)

        # Also detect peers that have not responded within the timeout,
        # even if there is no pending PING request.
        for peer in self.peer_registry.get_all_peers(status=PeerStatus.ACTIVE):
            if peer.node_id == self.node_id:
                continue

            # A pending request is still waiting for its response.
            if peer.node_id in outstanding_peers:
                continue

            if now - peer.last_seen > self.timeout:
                self.peer_registry.update_peer(
                    peer.node_id,
                    status=PeerStatus.INACTIVE,
                    refresh_last_seen=False,
                )

                if peer.node_id not in timed_out_peers:
                    timed_out_peers.append(peer.node_id)

        return timed_out_peers

    def run_cycle(self) -> None:
        """Check timeouts and probe peers without duplicate pending PINGs."""
        self.check_timeouts()

        peers = (
            self.peer_registry.get_all_peers()
            if self.probe_inactive
            else self.peer_registry.get_all_peers(status=PeerStatus.ACTIVE)
        )

        with self._lock:
            pending_peers = {pending.peer_id for pending in self._pending.values()}

        for peer in peers:
            if peer.node_id == self.node_id:
                continue

            if peer.node_id in pending_peers:
                continue

            try:
                self.send_heartbeat(peer.node_id)

            except Exception:
                logger.exception(
                    "Heartbeat failed for peer %s",
                    peer.node_id,
                )

    def _loop(self) -> None:
        """Run heartbeat cycles continuously without dying on one failure."""
        while not self._stop_event.is_set():
            try:
                self.run_cycle()

            except Exception:
                logger.exception(
                    "Heartbeat monitoring cycle failed for %s",
                    self.node_id,
                )

            self._stop_event.wait(self.interval)

    def start(self) -> None:
        """Start the background heartbeat monitoring thread."""
        with self._lock:
            if self.is_running:
                return

            self._stop_event.clear()

            self._thread = threading.Thread(
                target=self._loop,
                name=f"heartbeat-{self.node_id}",
                daemon=True,
            )

            self._thread.start()

    def stop(self, join_timeout: float = 2.0) -> None:
        """Stop the heartbeat monitoring thread cleanly."""
        with self._lock:
            thread = self._thread

            if thread is None:
                return

            self._stop_event.set()

        thread.join(timeout=join_timeout)

        with self._lock:
            if not thread.is_alive():
                self._thread = None
