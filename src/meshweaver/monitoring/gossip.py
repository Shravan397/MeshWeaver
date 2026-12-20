"""Gossip-based resource state propagation and stale-report detection."""

from __future__ import annotations

import logging
import random
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any

from meshweaver.monitoring.resource_monitor import ResourceSnapshot
from meshweaver.network.peer_registry import PeerRecord, PeerRegistry, PeerStatus
from meshweaver.network.protocol import Message, MessageType, encode_message

logger = logging.getLogger(__name__)


class ResourceGossipEngine:
    """Propagate and validate peer resource telemetry via bounded gossip."""

    def __init__(
        self,
        node_id: str,
        peer_registry: PeerRegistry,
        *,
        gossip_interval_seconds: float = 5.0,
        stale_threshold_seconds: float = 15.0,
        fanout: int = 3,
        max_ttl: int = 2,
        max_seen_updates: int = 2048,
    ) -> None:
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("node_id must be a non-empty string")
        if gossip_interval_seconds <= 0:
            raise ValueError("gossip_interval_seconds must be positive")
        if stale_threshold_seconds <= 0:
            raise ValueError("stale_threshold_seconds must be positive")
        if fanout < 1:
            raise ValueError("fanout must be at least 1")
        if max_ttl < 0:
            raise ValueError("max_ttl must be non-negative")

        self.node_id = node_id
        self.peer_registry = peer_registry
        self.gossip_interval_seconds = float(gossip_interval_seconds)
        self.stale_threshold_seconds = float(stale_threshold_seconds)
        self.fanout = fanout
        self.max_ttl = max_ttl
        self.max_seen_updates = max_seen_updates

        self._lock = threading.RLock()
        self._local_sequence = 0
        self._seen_updates: OrderedDict[tuple[str, str], float] = OrderedDict()
        self._latest_versions: dict[str, int] = {}
        self.updates_sent = 0
        self.updates_received = 0
        self.updates_forwarded = 0
        self.duplicates_suppressed = 0
        self.stale_rejected = 0
        self.last_gossip_at: float | None = None

    def select_neighbors(
        self,
        *,
        dht: Any | None = None,
        exclude_node_ids: set[str] | None = None,
    ) -> list[PeerRecord]:
        """Select active neighbors combining DHT proximity with random sampling."""
        excluded = set(exclude_node_ids or ()) | {self.node_id}
        candidates: dict[str, PeerRecord] = {}

        if dht is not None and hasattr(dht, "get_closest_local_peers"):
            for candidate in dht.get_closest_local_peers(target_id=self.node_id):
                reg_peer = self.peer_registry.get_peer(str(candidate.node_id))
                if (
                    reg_peer is not None
                    and reg_peer.status == PeerStatus.ACTIVE
                    and reg_peer.node_id not in excluded
                ):
                    candidates[reg_peer.node_id] = reg_peer

        all_active = [
            peer
            for peer in self.peer_registry.get_all_peers(status=PeerStatus.ACTIVE)
            if peer.node_id not in excluded
        ]
        for peer in all_active:
            candidates.setdefault(peer.node_id, peer)

        pool = list(candidates.values())
        if len(pool) <= self.fanout:
            return pool

        # Preserve closest DHT peers while rotating remaining active peers.
        head = pool[: max(1, self.fanout - 1)]
        tail = [p for p in pool if p not in head]
        extra = random.sample(tail, min(len(tail), self.fanout - len(head)))
        return head + extra

    def build_local_update_message(
        self,
        snapshot: ResourceSnapshot,
        *,
        active_tasks: int = 0,
        queued_tasks: int = 0,
        uptime_seconds: float = 0.0,
    ) -> Message:
        """Build a versioned RESOURCE_UPDATE message from a real local snapshot."""
        with self._lock:
            self._local_sequence += 1
            sequence = self._local_sequence
            self.last_gossip_at = time.time()

        payload: dict[str, Any] = {
            "origin_id": self.node_id,
            "cpu_percent": snapshot.cpu_percent,
            "ram_percent": snapshot.ram_percent,
            "ram_total_mb": snapshot.ram_total_mb,
            "ram_available_mb": snapshot.ram_available_mb,
            "timestamp": snapshot.timestamp,
            "active_tasks": max(0, int(active_tasks)),
            "queued_tasks": max(0, int(queued_tasks)),
            "uptime_seconds": round(max(0.0, float(uptime_seconds)), 2),
            "version": sequence,
            "ttl": self.max_ttl,
        }
        return Message(
            type=MessageType.RESOURCE_UPDATE,
            sender_id=self.node_id,
            payload=payload,
        )

    def broadcast_local_snapshot(
        self,
        snapshot: ResourceSnapshot,
        transport: Any,
        *,
        dht: Any | None = None,
        active_tasks: int = 0,
        queued_tasks: int = 0,
        uptime_seconds: float = 0.0,
    ) -> int:
        """Send local resource telemetry to selected active neighbors."""
        if transport is None:
            return 0
        neighbors = self.select_neighbors(dht=dht)
        if not neighbors:
            return 0

        message = self.build_local_update_message(
            snapshot,
            active_tasks=active_tasks,
            queued_tasks=queued_tasks,
            uptime_seconds=uptime_seconds,
        )
        encoded = encode_message(message)
        send = getattr(transport, "sendto", None) or getattr(transport, "send", None)
        if send is None:
            return 0

        sent_count = 0
        for peer in neighbors:
            try:
                send(encoded, (peer.host, peer.port))
                sent_count += 1
            except OSError as exc:
                logger.debug(
                    "Gossip send to %s (%s:%s) failed: %s",
                    peer.node_id,
                    peer.host,
                    peer.port,
                    exc,
                )
        with self._lock:
            self.updates_sent += sent_count
        return sent_count

    def handle_resource_update(
        self,
        message: Message,
        addr: tuple[str, int],
        *,
        transport: Any | None = None,
        dht: Any | None = None,
    ) -> dict[str, Any]:
        """Validate, deduplicate, apply, and optionally forward a RESOURCE_UPDATE."""
        sender_peer = self.peer_registry.get_peer(message.sender_id)
        if sender_peer is None:
            return {"accepted": False, "reason": "unknown_sender"}
        if (sender_peer.host, sender_peer.port) != addr:
            return {"accepted": False, "reason": "unexpected_sender_endpoint"}

        origin_id = str(message.payload.get("origin_id") or message.sender_id)
        if origin_id == self.node_id:
            with self._lock:
                self.duplicates_suppressed += 1
            return {"accepted": False, "reason": "self_origin_suppressed"}

        # For forwarded multi-hop gossip, the origin must already be a known peer.
        origin_peer = self.peer_registry.get_peer(origin_id)
        if origin_peer is None:
            return {"accepted": False, "reason": "unknown_origin"}

        raw_ts = message.payload["timestamp"]
        try:
            parsed_ts = datetime.fromisoformat(
                raw_ts.replace("Z", "+00:00").replace("z", "+00:00")
            ).astimezone(timezone.utc)
        except ValueError:
            return {"accepted": False, "reason": "invalid_timestamp"}

        age_seconds = (datetime.now(timezone.utc) - parsed_ts).total_seconds()
        if age_seconds < -5.0 or age_seconds > self.stale_threshold_seconds:
            with self._lock:
                self.stale_rejected += 1
            return {"accepted": False, "reason": "stale_or_skewed", "age": age_seconds}

        dedup_key = (origin_id, raw_ts)
        with self._lock:
            if dedup_key in self._seen_updates:
                self.duplicates_suppressed += 1
                return {"accepted": False, "reason": "duplicate_suppressed"}

            version = message.payload.get("version")
            if isinstance(version, int) and not isinstance(version, bool):
                prev_version = self._latest_versions.get(origin_id, -1)
                if origin_id == message.sender_id and version <= prev_version:
                    # Handle node restart where sequence resets if timestamp is newer.
                    if origin_peer.resource_timestamp is not None:
                        try:
                            existing_ts = datetime.fromisoformat(
                                origin_peer.resource_timestamp.replace(
                                    "Z", "+00:00"
                                ).replace("z", "+00:00")
                            ).astimezone(timezone.utc)
                            if parsed_ts <= existing_ts:
                                self.duplicates_suppressed += 1
                                return {"accepted": False, "reason": "older_version"}
                        except ValueError:
                            pass
                self._latest_versions[origin_id] = max(prev_version, version)

            if origin_peer.resource_timestamp is not None:
                try:
                    existing_ts = datetime.fromisoformat(
                        origin_peer.resource_timestamp.replace("Z", "+00:00").replace(
                            "z", "+00:00"
                        )
                    ).astimezone(timezone.utc)
                    if parsed_ts <= existing_ts:
                        self.duplicates_suppressed += 1
                        return {"accepted": False, "reason": "out_of_order"}
                except ValueError:
                    pass

            self._seen_updates[dedup_key] = time.monotonic()
            while len(self._seen_updates) > self.max_seen_updates:
                self._seen_updates.popitem(last=False)

        self.peer_registry.update_peer(
            origin_id,
            cpu_percent=message.payload["cpu_percent"],
            ram_percent=message.payload["ram_percent"],
            ram_total_mb=message.payload["ram_total_mb"],
            ram_available_mb=message.payload["ram_available_mb"],
            resource_timestamp=raw_ts,
            refresh_last_seen=False,
            active_tasks=message.payload.get("active_tasks"),
        )
        with self._lock:
            self.updates_received += 1
            self.last_gossip_at = time.time()

        raw_ttl = message.payload.get("ttl", 0)
        forwarded = 0
        if (
            transport is not None
            and isinstance(raw_ttl, int)
            and not isinstance(raw_ttl, bool)
            and raw_ttl > 0
        ):
            forwarded = self._forward_update(
                message.payload,
                origin_id=origin_id,
                sender_id=message.sender_id,
                ttl=raw_ttl - 1,
                transport=transport,
                dht=dht,
            )

        return {
            "accepted": True,
            "origin_id": origin_id,
            "forwarded": forwarded,
            "age_seconds": age_seconds,
        }

    def _forward_update(
        self,
        payload: dict[str, Any],
        *,
        origin_id: str,
        sender_id: str,
        ttl: int,
        transport: Any,
        dht: Any | None,
    ) -> int:
        neighbors = self.select_neighbors(
            dht=dht,
            exclude_node_ids={origin_id, sender_id},
        )
        if not neighbors:
            return 0
        fwd_payload = dict(payload)
        fwd_payload["origin_id"] = origin_id
        fwd_payload["ttl"] = ttl
        fwd_msg = Message(
            type=MessageType.RESOURCE_UPDATE,
            sender_id=self.node_id,
            payload=fwd_payload,
        )
        encoded = encode_message(fwd_msg)
        send = getattr(transport, "sendto", None) or getattr(transport, "send", None)
        if send is None:
            return 0
        count = 0
        for peer in neighbors:
            try:
                send(encoded, (peer.host, peer.port))
                count += 1
            except OSError:
                continue
        with self._lock:
            self.updates_forwarded += count
        return count

    def is_peer_telemetry_fresh(self, peer: PeerRecord) -> bool:
        """Return True when peer telemetry is within stale_threshold_seconds."""
        if not peer.resource_timestamp:
            return False
        try:
            parsed = datetime.fromisoformat(
                peer.resource_timestamp.replace("Z", "+00:00").replace("z", "+00:00")
            ).astimezone(timezone.utc)
        except ValueError:
            return False
        age = (datetime.now(timezone.utc) - parsed).total_seconds()
        return -5.0 <= age <= self.stale_threshold_seconds

    def status_summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "gossip_interval_seconds": self.gossip_interval_seconds,
                "stale_threshold_seconds": self.stale_threshold_seconds,
                "fanout": self.fanout,
                "updates_sent": self.updates_sent,
                "updates_received": self.updates_received,
                "updates_forwarded": self.updates_forwarded,
                "duplicates_suppressed": self.duplicates_suppressed,
                "stale_rejected": self.stale_rejected,
                "last_gossip_at": self.last_gossip_at,
            }
