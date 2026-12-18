from __future__ import annotations

import json
import math
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

PROTOCOL_VERSION = 1
MAX_PACKET_SIZE = 65507
MAX_NODE_ID_INT = (1 << 160) - 1


class MessageType(str, Enum):
    """Supported MeshWeaver message types."""

    PING = "PING"
    PONG = "PONG"
    TASK_ASSIGN = "TASK_ASSIGN"
    TASK_ACCEPT = "TASK_ACCEPT"
    TASK_RESULT = "TASK_RESULT"
    TASK_CANCEL = "TASK_CANCEL"
    NODE_LEAVE = "NODE_LEAVE"
    PEER_ANNOUNCE = "PEER_ANNOUNCE"
    ERROR = "ERROR"
    RESOURCE_UPDATE = "RESOURCE_UPDATE"
    FIND_NODE = "FIND_NODE"
    NODES = "NODES"


class ErrorCode(str, Enum):
    """Stable error codes for protocol validation failures."""

    INVALID_ENCODING = "INVALID_ENCODING"
    INVALID_JSON = "INVALID_JSON"
    PACKET_TOO_LARGE = "PACKET_TOO_LARGE"
    MISSING_FIELD = "MISSING_FIELD"
    INVALID_FIELD_TYPE = "INVALID_FIELD_TYPE"
    UNSUPPORTED_VERSION = "UNSUPPORTED_VERSION"
    UNKNOWN_MESSAGE_TYPE = "UNKNOWN_MESSAGE_TYPE"
    INVALID_PAYLOAD = "INVALID_PAYLOAD"


class ProtocolValidationError(ValueError):
    """Raised when a network message is invalid."""

    def __init__(
        self,
        code: ErrorCode | str,
        reason: str | None = None,
        ref_id: str | None = None,
    ) -> None:
        if reason is None:
            reason = str(code)
            code = ErrorCode.INVALID_PAYLOAD

        self.code = code.value if isinstance(code, ErrorCode) else str(code)
        self.reason = reason
        self.ref_id = ref_id

        super().__init__(f"[{self.code}] {self.reason}")


SUPPORTED_MESSAGE_TYPES = {item.value for item in MessageType}


@dataclass
class Message:
    """Represents one MeshWeaver network message."""

    type: MessageType | str
    sender_id: str
    payload: dict[str, Any] = field(default_factory=dict)
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=time.time)
    version: int = PROTOCOL_VERSION
    correlation_id: str | None = None
    recipient_id: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.type, str) and not isinstance(self.type, MessageType):
            try:
                self.type = MessageType(self.type)
            except ValueError as exc:
                raise ProtocolValidationError(
                    ErrorCode.UNKNOWN_MESSAGE_TYPE,
                    f"Unsupported message type: {self.type!r}",
                    (self.message_id if isinstance(self.message_id, str) else None),
                ) from exc

        validate_message(self)

    def to_dict(self) -> dict[str, Any]:
        """Convert the message into a JSON-compatible dictionary."""
        data: dict[str, Any] = {
            "version": self.version,
            "type": (
                self.type.value if isinstance(self.type, MessageType) else self.type
            ),
            "message_id": self.message_id,
            "sender_id": self.sender_id,
            "timestamp": self.timestamp,
            "payload": self.payload,
        }
        if self.correlation_id is not None:
            data["correlation_id"] = self.correlation_id
        if self.recipient_id is not None:
            data["recipient_id"] = self.recipient_id
        return data


def _validate_dht_node_id(value: Any, field_name: str) -> None:
    """Validate a DHT node ID (non-empty str or 160-bit non-negative int)."""
    if isinstance(value, bool) or value is None:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            f"{field_name} must be a non-empty string or 160-bit integer",
        )
    if isinstance(value, int):
        if not 0 <= value <= MAX_NODE_ID_INT:
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"{field_name} integer must be between 0 and {MAX_NODE_ID_INT}",
            )
        return
    if isinstance(value, str):
        if not value.strip():
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"{field_name} must be a non-empty string",
            )
        return
    raise ProtocolValidationError(
        ErrorCode.INVALID_PAYLOAD,
        f"{field_name} must be a string or integer",
    )


def _validate_find_node_payload(payload: dict[str, Any]) -> None:
    """Validate payload fields for a DHT FIND_NODE request."""
    required_fields = {"target_id", "sender_id", "request_id"}
    missing_fields = required_fields - payload.keys()
    if missing_fields:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            f"FIND_NODE is missing fields: {', '.join(sorted(missing_fields))}",
        )

    _validate_dht_node_id(payload["target_id"], "target_id")
    _validate_dht_node_id(payload["sender_id"], "sender_id")

    request_id = payload["request_id"]
    if not isinstance(request_id, str) or not request_id.strip():
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "request_id must be a non-empty string",
        )


def _validate_nodes_payload(payload: dict[str, Any]) -> None:
    """Validate payload fields for a DHT NODES response."""
    required_fields = {"request_id", "nodes"}
    missing_fields = required_fields - payload.keys()
    if missing_fields:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            f"NODES is missing fields: {', '.join(sorted(missing_fields))}",
        )

    request_id = payload["request_id"]
    if not isinstance(request_id, str) or not request_id.strip():
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "request_id must be a non-empty string",
        )

    nodes = payload["nodes"]
    if not isinstance(nodes, list):
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "nodes must be a list",
        )

    for index, entry in enumerate(nodes):
        if not isinstance(entry, dict):
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"nodes[{index}] must be a dictionary",
            )
        missing_peer_fields = {"node_id", "host", "port"} - entry.keys()
        if missing_peer_fields:
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                (
                    f"nodes[{index}] is missing fields: "
                    f"{', '.join(sorted(missing_peer_fields))}"
                ),
            )
        _validate_dht_node_id(entry["node_id"], f"nodes[{index}].node_id")

        host = entry["host"]
        if not isinstance(host, str) or not host.strip():
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"nodes[{index}].host must be a non-empty string",
            )

        port = entry["port"]
        if (
            isinstance(port, bool)
            or not isinstance(port, int)
            or not 1 <= port <= 65535
        ):
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"nodes[{index}].port must be an integer between 1 and 65535",
            )


def _validate_resource_update_payload(payload: dict[str, Any]) -> None:
    """Validate CPU and RAM metrics received in a resource update."""

    required_fields = {
        "cpu_percent",
        "ram_percent",
        "ram_total_mb",
        "ram_available_mb",
        "timestamp",
    }

    missing_fields = required_fields - payload.keys()

    if missing_fields:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            f"RESOURCE_UPDATE is missing fields: {', '.join(sorted(missing_fields))}",
        )

    numeric_fields = (
        "cpu_percent",
        "ram_percent",
        "ram_total_mb",
        "ram_available_mb",
    )

    for field_name in numeric_fields:
        value = payload[field_name]

        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"{field_name} must be a finite number",
            )

    cpu_percent = payload["cpu_percent"]
    ram_percent = payload["ram_percent"]
    ram_total_mb = payload["ram_total_mb"]
    ram_available_mb = payload["ram_available_mb"]

    if not 0 <= cpu_percent <= 100:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "cpu_percent must be between 0 and 100",
        )

    if not 0 <= ram_percent <= 100:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "ram_percent must be between 0 and 100",
        )

    if ram_total_mb <= 0:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "ram_total_mb must be greater than zero",
        )

    if not 0 <= ram_available_mb <= ram_total_mb:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "ram_available_mb must be between zero and ram_total_mb",
        )

    active_tasks = payload.get("active_tasks")
    if active_tasks is not None and (
        isinstance(active_tasks, bool)
        or not isinstance(active_tasks, int)
        or active_tasks < 0
    ):
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "active_tasks must be a non-negative integer",
        )

    timestamp = payload["timestamp"]

    if not isinstance(timestamp, str) or not timestamp.strip():
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "timestamp must be a non-empty ISO 8601 string",
        )

    try:
        parsed_timestamp = datetime.fromisoformat(timestamp.replace("z", "+00:00"))
    except ValueError as exc:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "timestamp must be a valid ISO 8601 timestamp",
        ) from exc

    if parsed_timestamp.tzinfo is None or parsed_timestamp.utcoffset() is None:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "timestamp must include a timezone",
        )


def _validate_peer_telemetry_payload(payload: dict[str, Any]) -> None:
    """Validate optional peer telemetry carried by PING and PONG messages."""
    tcp_port = payload.get("tcp_port")
    if tcp_port is not None and (
        isinstance(tcp_port, bool)
        or not isinstance(tcp_port, int)
        or not 1 <= tcp_port <= 65535
    ):
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "tcp_port must be an integer between 1 and 65535",
        )

    cpu_percent = payload.get("cpu_percent")
    if cpu_percent is not None and (
        not isinstance(cpu_percent, (int, float))
        or isinstance(cpu_percent, bool)
        or not math.isfinite(cpu_percent)
        or not 0 <= cpu_percent <= 100
    ):
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "cpu_percent must be a finite number between 0 and 100",
        )

    active_tasks = payload.get("active_tasks")
    if active_tasks is not None and (
        isinstance(active_tasks, bool)
        or not isinstance(active_tasks, int)
        or active_tasks < 0
    ):
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "active_tasks must be a non-negative integer",
        )


def validate_message(message: Message) -> None:
    """Validate the structure and values of a MeshWeaver message."""

    if not isinstance(message.version, int) or isinstance(message.version, bool):
        raise ProtocolValidationError(
            ErrorCode.INVALID_FIELD_TYPE,
            "version must be an integer",
        )

    if message.version != PROTOCOL_VERSION:
        raise ProtocolValidationError(
            ErrorCode.UNSUPPORTED_VERSION,
            f"Unsupported protocol version: {message.version}",
            message.message_id,
        )

    message_type = (
        message.type.value if isinstance(message.type, MessageType) else message.type
    )

    if not isinstance(message_type, str) or message_type not in SUPPORTED_MESSAGE_TYPES:
        raise ProtocolValidationError(
            ErrorCode.UNKNOWN_MESSAGE_TYPE,
            f"Unsupported message type: {message_type!r}",
        )

    if not isinstance(message.sender_id, str) or not message.sender_id.strip():
        raise ProtocolValidationError(
            ErrorCode.INVALID_FIELD_TYPE,
            "sender_id must be a non-empty string",
        )

    if not isinstance(message.message_id, str) or not message.message_id.strip():
        raise ProtocolValidationError(
            ErrorCode.INVALID_FIELD_TYPE,
            "message_id must be a non-empty string",
        )

    if (
        not isinstance(message.timestamp, (int, float))
        or isinstance(message.timestamp, bool)
        or not math.isfinite(message.timestamp)
    ):
        raise ProtocolValidationError(
            ErrorCode.INVALID_FIELD_TYPE,
            "timestamp must be a finite number",
        )

    if not isinstance(message.payload, dict):
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            "payload must be a dictionary",
        )

    if message_type == MessageType.RESOURCE_UPDATE.value:
        _validate_resource_update_payload(message.payload)
    elif message_type in (MessageType.PING.value, MessageType.PONG.value):
        _validate_peer_telemetry_payload(message.payload)
    elif message_type == MessageType.FIND_NODE.value:
        _validate_find_node_payload(message.payload)
    elif message_type == MessageType.NODES.value:
        _validate_nodes_payload(message.payload)


def create_find_node_message(
    sender_id: str,
    target_id: str | int,
    request_id: str | None = None,
) -> Message:
    """Build a validated DHT FIND_NODE request message."""
    req_id = request_id if request_id is not None else str(uuid.uuid4())
    return Message(
        type=MessageType.FIND_NODE,
        sender_id=sender_id,
        message_id=req_id,
        payload={
            "target_id": target_id,
            "sender_id": sender_id,
            "request_id": req_id,
        },
    )


def create_nodes_message(
    sender_id: str,
    request_id: str,
    nodes: list[dict[str, Any]],
) -> Message:
    """Build a validated DHT NODES response message."""
    return Message(
        type=MessageType.NODES,
        sender_id=sender_id,
        payload={
            "request_id": request_id,
            "nodes": nodes,
        },
    )


def encode_message(message: Message) -> bytes:
    """Validate a message and encode it as UTF-8 JSON bytes."""

    validate_message(message)

    try:
        encoded = json.dumps(
            message.to_dict(),
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")

    except (TypeError, ValueError) as exc:
        raise ProtocolValidationError(
            ErrorCode.INVALID_PAYLOAD,
            f"Could not encode message: {exc}",
        ) from exc

    if len(encoded) > MAX_PACKET_SIZE:
        raise ProtocolValidationError(
            ErrorCode.PACKET_TOO_LARGE,
            "Message exceeds maximum UDP packet size",
        )

    return encoded


def decode_message(data: bytes) -> Message:
    """Decode UTF-8 JSON bytes and validate the resulting message."""

    if not isinstance(data, bytes):
        raise ProtocolValidationError(
            ErrorCode.INVALID_ENCODING,
            "Incoming data must be bytes",
        )

    if len(data) > MAX_PACKET_SIZE:
        raise ProtocolValidationError(
            ErrorCode.PACKET_TOO_LARGE,
            "Incoming packet is too large",
        )

    try:
        decoded = data.decode("utf-8")

    except UnicodeDecodeError as exc:
        raise ProtocolValidationError(
            ErrorCode.INVALID_ENCODING,
            "Message is not valid UTF-8",
        ) from exc

    try:
        content = json.loads(decoded)

    except json.JSONDecodeError as exc:
        raise ProtocolValidationError(
            ErrorCode.INVALID_JSON,
            "Message is not valid JSON",
        ) from exc

    if not isinstance(content, dict):
        raise ProtocolValidationError(
            ErrorCode.INVALID_JSON,
            "Message must be a JSON object",
        )

    required_fields = {
        "version",
        "type",
        "message_id",
        "sender_id",
        "timestamp",
        "payload",
    }

    missing_fields = required_fields - content.keys()

    if missing_fields:
        raise ProtocolValidationError(
            ErrorCode.MISSING_FIELD,
            f"Missing fields: {', '.join(sorted(missing_fields))}",
        )

    if not isinstance(content["type"], str):
        raise ProtocolValidationError(
            ErrorCode.INVALID_FIELD_TYPE,
            "type must be a string",
        )

    correlation_id = content.get("correlation_id")
    if correlation_id is not None and not isinstance(correlation_id, str):
        raise ProtocolValidationError(
            ErrorCode.INVALID_FIELD_TYPE,
            "correlation_id must be a string",
        )

    recipient_id = content.get("recipient_id")
    if recipient_id is not None and not isinstance(recipient_id, str):
        raise ProtocolValidationError(
            ErrorCode.INVALID_FIELD_TYPE,
            "recipient_id must be a string",
        )

    return Message(
        version=content["version"],
        type=content["type"],
        message_id=content["message_id"],
        sender_id=content["sender_id"],
        timestamp=content["timestamp"],
        payload=content["payload"],
        correlation_id=correlation_id,
        recipient_id=recipient_id,
    )
