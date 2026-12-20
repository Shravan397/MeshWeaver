"""Cryptographic message signatures for MeshWeaver task requests."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

SIGNATURE_FIELD = "_meshweaver_signature"
MINIMUM_KEY_LENGTH = 32


def _message_type(message: Any) -> str:
    """Return a normalized message type."""
    value = message.type
    return value.value if hasattr(value, "value") else str(value)


def _canonical_message(message: Any) -> bytes:
    """Build deterministic bytes for signing a MeshWeaver message."""
    payload = dict(message.payload)
    payload.pop(SIGNATURE_FIELD, None)

    envelope = {
        "version": message.version,
        "type": _message_type(message),
        "message_id": message.message_id,
        "sender_id": message.sender_id,
        "timestamp": message.timestamp,
        "payload": payload,
    }

    return json.dumps(
        envelope,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _validate_key(key: bytes | str) -> bytes:
    """Validate and normalize a peer's shared signing key."""
    if isinstance(key, str):
        key = key.encode("utf-8")

    if not isinstance(key, bytes):
        raise TypeError("Signing key must be bytes or a string")

    if len(key) < MINIMUM_KEY_LENGTH:
        raise ValueError(
            f"Signing keys must contain at least {MINIMUM_KEY_LENGTH} bytes"
        )

    return key


def sign_message(message: Any, key: bytes | str) -> Any:
    """Attach an HMAC-SHA256 signature to a message."""
    signing_key = _validate_key(key)

    signature = hmac.new(
        signing_key,
        _canonical_message(message),
        hashlib.sha256,
    ).hexdigest()

    message.payload[SIGNATURE_FIELD] = signature
    return message


def verify_message_signature(
    message: Any,
    key: bytes | str,
) -> bool:
    """Verify a message signature without modifying its payload."""
    try:
        signing_key = _validate_key(key)
        supplied_signature = message.payload.get(SIGNATURE_FIELD)

        if not isinstance(supplied_signature, str):
            return False

        if len(supplied_signature) != 64:
            return False

        expected_signature = hmac.new(
            signing_key,
            _canonical_message(message),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(
            supplied_signature,
            expected_signature,
        )

    except (TypeError, ValueError, AttributeError, KeyError):
        return False
