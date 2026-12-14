"""Bounded replay protection for authenticated MeshWeaver messages."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any


class ReplayGuard:
    """Reject duplicate, expired, and future-dated messages per running node."""

    def __init__(
        self,
        *,
        ttl_seconds: float = 300.0,
        max_entries: int = 10_000,
        max_future_skew_seconds: float = 30.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        if (
            not isinstance(max_entries, int)
            or isinstance(max_entries, bool)
            or max_entries < 1
        ):
            raise ValueError("max_entries must be a positive integer")
        if max_future_skew_seconds < 0:
            raise ValueError("max_future_skew_seconds must be non-negative")
        self.ttl_seconds = float(ttl_seconds)
        self.max_entries = max_entries
        self.max_future_skew_seconds = float(max_future_skew_seconds)
        self._clock = clock
        self._seen: OrderedDict[tuple[str, str], float] = OrderedDict()

    def accept(self, message: Any) -> bool:
        """Return True once for a fresh sender/message ID pair."""
        sender_id = getattr(message, "sender_id", None)
        message_id = getattr(message, "message_id", None)
        timestamp = getattr(message, "timestamp", None)
        if (
            not isinstance(sender_id, str)
            or not sender_id
            or not isinstance(message_id, str)
            or not message_id
            or isinstance(timestamp, bool)
            or not isinstance(timestamp, (int, float))
        ):
            return False
        now = self._clock()
        age = now - float(timestamp)
        if age > self.ttl_seconds or age < -self.max_future_skew_seconds:
            return False
        cutoff = now - self.ttl_seconds
        while self._seen:
            _key, received_at = next(iter(self._seen.items()))
            if received_at >= cutoff:
                break
            self._seen.popitem(last=False)
        key = (sender_id, message_id)
        if key in self._seen:
            return False
        self._seen[key] = now
        while len(self._seen) > self.max_entries:
            self._seen.popitem(last=False)
        return True

    def __len__(self) -> int:
        return len(self._seen)
