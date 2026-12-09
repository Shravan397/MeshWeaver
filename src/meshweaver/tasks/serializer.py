
"""Serialize tasks and results, encode them for JSON, and verify SHA-256 hashes."""

import base64
import binascii
import hashlib
import hmac
from collections.abc import Callable
from typing import Any

try:
    import cloudpickle
except ImportError:  # pragma: no cover
    cloudpickle = None


def _get_cloudpickle() -> Any:
    """Return cloudpickle or raise an installation error."""
    if cloudpickle is None:
        raise RuntimeError(
            'Cloudpickle is required. Install it using: pip install -e ".[mid-review]"'
        )
    return cloudpickle


def serialize_task(
    function: Callable[..., Any],
    *args: Any,
    **kwargs: Any,
) -> bytes:
    """Serialize a callable and its positional and keyword arguments."""
    if not callable(function):
        raise TypeError("function must be callable")

    task_data = {
        "function": function,
        "args": args,
        "kwargs": kwargs,
    }

    try:
        return _get_cloudpickle().dumps(task_data)
    except Exception as exc:
        raise ValueError("Unable to serialize task") from exc


def deserialize_task(
    serialized_data: bytes,
) -> tuple[Callable[..., Any], tuple[Any, ...], dict[str, Any]]:
    """Reconstruct a callable and its arguments from serialized bytes."""
    if not isinstance(serialized_data, bytes):
        raise TypeError("serialized_data must be bytes")

    serializer = _get_cloudpickle()

    try:
        task_data = serializer.loads(serialized_data)
    except Exception as exc:
        raise ValueError("Invalid or malformed serialized task data") from exc

    if not isinstance(task_data, dict):
        raise ValueError("Serialized task must contain a dictionary")

    function = task_data.get("function")
    args = task_data.get("args")
    kwargs = task_data.get("kwargs")

    if not callable(function):
        raise ValueError("Serialized task does not contain a valid function")

    if not isinstance(args, tuple):
        raise ValueError("Serialized task arguments must be a tuple")

    if not isinstance(kwargs, dict):
        raise ValueError("Serialized task keyword arguments must be a dictionary")

    return function, args, kwargs


def generate_task_hash(serialized_data: bytes) -> str:
    """Generate a hexadecimal SHA-256 hash for serialized task bytes."""
    if not isinstance(serialized_data, bytes):
        raise TypeError("serialized_data must be bytes")

    return hashlib.sha256(serialized_data).hexdigest()


def verify_task_hash(serialized_data: bytes, expected_hash: str) -> bool:
    """Check whether serialized task bytes match their expected hash."""
    if not isinstance(serialized_data, bytes):
        raise TypeError("serialized_data must be bytes")

    if not isinstance(expected_hash, str):
        return False

    actual_hash = generate_task_hash(serialized_data)
    return hmac.compare_digest(actual_hash, expected_hash)


def serialize_result(result: Any) -> bytes:
    """Serialize an execution result."""
    try:
        return _get_cloudpickle().dumps(result)
    except Exception as exc:
        raise ValueError("Unable to serialize execution result") from exc


def deserialize_result(serialized_data: bytes) -> Any:
    """Deserialize an execution result."""
    if not isinstance(serialized_data, bytes):
        raise TypeError("serialized_data must be bytes")

    serializer = _get_cloudpickle()

    try:
        return serializer.loads(serialized_data)
    except Exception as exc:
        raise ValueError("Invalid or malformed serialized result") from exc


def encode_base64(data: bytes) -> str:
    """Encode bytes as a Base64 string for JSON transport."""
    if not isinstance(data, bytes):
        raise TypeError("data must be bytes")

    return base64.b64encode(data).decode("ascii")


def decode_base64(encoded_data: str) -> bytes:
    """Decode a Base64 string into bytes."""
    if not isinstance(encoded_data, str):
        raise TypeError("encoded_data must be a string")

    try:
        return base64.b64decode(encoded_data, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid Base64 data") from exc


def generate_result_hash(serialized_result: bytes) -> str:
    """Generate a SHA-256 hash for serialized result bytes."""
    return generate_task_hash(serialized_result)


def verify_result_hash(serialized_result: bytes, expected_hash: str) -> bool:
    """Verify the SHA-256 hash of serialized result bytes."""
    return verify_task_hash(serialized_result, expected_hash)
