"""Runtime observability: structured event log, metrics history, and security audit."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class RuntimeEvent:
    """One categorized event emitted by a live MeshWeaver node."""

    event_id: int
    timestamp: str
    epoch: float
    category: str
    level: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EventLog:
    """Thread-safe bounded ring buffer of categorized MeshWeaver events."""

    VALID_CATEGORIES = frozenset(
        {
            "runtime",
            "discovery",
            "dht",
            "gossip",
            "heartbeat",
            "task",
            "scheduler",
            "execution",
            "reliability",
            "security",
            "network",
        }
    )

    def __init__(self, maxlen: int = 500) -> None:
        if maxlen < 1:
            raise ValueError("maxlen must be positive")
        self._events: deque[RuntimeEvent] = deque(maxlen=maxlen)
        self._counter = 0
        self._lock = threading.RLock()

    def record(
        self,
        category: str,
        message: str,
        *,
        level: str = "INFO",
        details: dict[str, Any] | None = None,
    ) -> RuntimeEvent:
        normalized_category = (
            category if category in self.VALID_CATEGORIES else "runtime"
        )
        normalized_level = str(level).upper()
        with self._lock:
            self._counter += 1
            event = RuntimeEvent(
                event_id=self._counter,
                timestamp=datetime.now(timezone.utc).isoformat(),
                epoch=time.time(),
                category=normalized_category,
                level=normalized_level,
                message=str(message),
                details=dict(details) if details else {},
            )
            self._events.append(event)
            return event

    def list_events(
        self,
        *,
        category: str | None = None,
        level: str | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        needle = search.strip().lower() if isinstance(search, str) else ""
        cat_filter = category.strip().lower() if isinstance(category, str) else ""
        lvl_filter = level.strip().upper() if isinstance(level, str) else ""
        with self._lock:
            items = list(self._events)

        filtered: list[dict[str, Any]] = []
        for item in reversed(items):
            if cat_filter and item.category != cat_filter:
                continue
            if lvl_filter and item.level != lvl_filter:
                continue
            if (
                needle
                and needle not in item.message.lower()
                and needle not in str(item.details).lower()
            ):
                continue
            filtered.append(item.to_dict())
            if len(filtered) >= limit:
                break
        return filtered


class SecurityAuditTracker:
    """Track non-secret security verification and rejection telemetry."""

    def __init__(self, event_log: EventLog | None = None) -> None:
        self._event_log = event_log
        self._lock = threading.RLock()
        self.signatures_verified: int = 0
        self.signatures_rejected: int = 0
        self.replay_rejected: int = 0
        self.unauthorized_rejected: int = 0
        self.malformed_rejected: int = 0
        self.recent_security_events: deque[dict[str, Any]] = deque(maxlen=100)

    def _push(self, kind: str, detail: str, sender_id: str | None = None) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "kind": kind,
            "sender_id": sender_id,
            "detail": detail,
        }
        with self._lock:
            self.recent_security_events.append(entry)
        if self._event_log is not None:
            level = "INFO" if kind == "signature_verified" else "WARNING"
            self._event_log.record(
                "security",
                detail,
                level=level,
                details={"kind": kind, "sender_id": sender_id},
            )

    def record_signature_verified(self, sender_id: str, message_type: str) -> None:
        with self._lock:
            self.signatures_verified += 1
        self._push(
            "signature_verified",
            f"Verified HMAC-SHA256 signature on {message_type} from {sender_id}",
            sender_id,
        )

    def record_signature_rejected(self, sender_id: str, message_type: str) -> None:
        with self._lock:
            self.signatures_rejected += 1
        self._push(
            "signature_rejected",
            f"Rejected {message_type} with invalid signature from {sender_id}",
            sender_id,
        )

    def record_replay_rejected(self, sender_id: str, message_type: str) -> None:
        with self._lock:
            self.replay_rejected += 1
        self._push(
            "replay_rejected",
            f"Rejected stale or replayed {message_type} from {sender_id}",
            sender_id,
        )

    def record_unauthorized_rejected(self, sender_id: str, reason: str) -> None:
        with self._lock:
            self.unauthorized_rejected += 1
        self._push("unauthorized_rejected", reason, sender_id)

    def record_malformed_rejected(self, detail: str) -> None:
        with self._lock:
            self.malformed_rejected += 1
        self._push("malformed_rejected", detail, None)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "signatures_verified": self.signatures_verified,
                "signatures_rejected": self.signatures_rejected,
                "replay_rejected": self.replay_rejected,
                "unauthorized_rejected": self.unauthorized_rejected,
                "malformed_rejected": self.malformed_rejected,
                "total_rejected": (
                    self.signatures_rejected
                    + self.replay_rejected
                    + self.unauthorized_rejected
                    + self.malformed_rejected
                ),
                "recent_events": list(reversed(self.recent_security_events)),
            }


class MetricsCollector:
    """Record real-time resource, peer, and task metrics snapshots."""

    def __init__(self, maxlen: int = 180) -> None:
        if maxlen < 1:
            raise ValueError("maxlen must be positive")
        self._samples: deque[dict[str, Any]] = deque(maxlen=maxlen)
        self._lock = threading.RLock()

    def record_sample(
        self,
        *,
        cpu_percent: float | None,
        ram_percent: float | None,
        ram_available_mb: float | None,
        active_peers: int,
        known_peers: int,
        pending_tasks: int,
        running_tasks: int,
        completed_tasks: int,
        failed_tasks: int,
        avg_execution_latency_s: float | None,
        avg_heartbeat_rtt_s: float | None,
        gossip_updates_received: int = 0,
        throughput_tasks_per_min: float = 0.0,
    ) -> dict[str, Any]:
        sample = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "epoch": time.time(),
            "cpu_percent": cpu_percent,
            "ram_percent": ram_percent,
            "ram_available_mb": ram_available_mb,
            "active_peers": active_peers,
            "known_peers": known_peers,
            "pending_tasks": pending_tasks,
            "running_tasks": running_tasks,
            "completed_tasks": completed_tasks,
            "failed_tasks": failed_tasks,
            "avg_execution_latency_s": avg_execution_latency_s,
            "avg_heartbeat_rtt_s": avg_heartbeat_rtt_s,
            "gossip_updates_received": gossip_updates_received,
            "throughput_tasks_per_min": throughput_tasks_per_min,
        }
        with self._lock:
            self._samples.append(sample)
        return sample

    def history(self, limit: int = 120) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._samples)
        return items[-limit:]
