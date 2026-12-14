"""Configuration and validation for MeshWeaver nodes."""

from __future__ import annotations

import ipaddress
import math
import re
from dataclasses import dataclass, field


def _validate_host(host: str, field_name: str) -> None:
    """Validate an IP address or hostname without performing DNS lookup."""
    if not isinstance(host, str) or not host or host != host.strip():
        raise ValueError(f"{field_name} must be a non-empty valid host")

    try:
        ipaddress.ip_address(host)
        return
    except ValueError:
        pass

    if len(host) > 253:
        raise ValueError(f"{field_name} must be a valid IP address or hostname")

    hostname = host[:-1] if host.endswith(".") else host
    labels = hostname.split(".")

    valid_label = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")

    if not hostname or any(not valid_label.fullmatch(label) for label in labels):
        raise ValueError(f"{field_name} must be a valid IP address or hostname")


def _validate_port(port: int, field_name: str) -> None:
    """Validate a TCP/UDP port number."""
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError(f"{field_name} must be an integer between 1 and 65535")


def _validate_positive_number(value: float, field_name: str) -> None:
    """Validate a positive, finite numeric setting."""
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(f"{field_name} must be a positive finite number")


@dataclass
class NodeConfig:
    """Runtime configuration for a MeshWeaver node.

    Bootstrap peers are represented as (host, port) pairs.

    Trusted serialized peers are represented as
    (node_id, host, UDP port) triples.
    """

    listen_host: str = "127.0.0.1"
    listen_port: int = 9000
    tcp_listen_port: int = 0
    heartbeat_interval_seconds: float = 5.0
    heartbeat_timeout_seconds: float = 15.0

    bootstrap_peers: list[tuple[str, int]] = field(default_factory=list)

    # Explicit allowlist for remote serialized task execution.
    # Entries are (node_id, host, UDP port).
    # An empty list disables remote serialized task ingress.
    trusted_serialized_peers: list[tuple[str, str, int]] = field(default_factory=list)

    # HMAC-SHA256 shared secrets indexed by remote node ID.
    peer_signing_keys: dict[str, str] = field(default_factory=dict)

    # Mutual TLS configuration.
    # All three paths must be provided together.
    tls_certfile: str | None = None
    tls_keyfile: str | None = None
    tls_ca_file: str | None = None

    role: str = "worker"
    task_result_timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        """Validate all configuration values after initialization."""
        if not isinstance(self.role, str) or self.role not in {"coordinator", "worker"}:
            raise ValueError("role must be 'coordinator' or 'worker'")
        _validate_host(self.listen_host, "listen_host")
        _validate_port(self.listen_port, "listen_port")

        if (
            not isinstance(self.tcp_listen_port, int)
            or isinstance(self.tcp_listen_port, bool)
            or not 0 <= self.tcp_listen_port <= 65535
        ):
            raise ValueError("tcp_listen_port must be an integer between 0 and 65535")

        _validate_positive_number(
            self.heartbeat_interval_seconds,
            "heartbeat_interval_seconds",
        )
        _validate_positive_number(
            self.heartbeat_timeout_seconds,
            "heartbeat_timeout_seconds",
        )
        _validate_positive_number(
            self.task_result_timeout_seconds,
            "task_result_timeout_seconds",
        )

        if not isinstance(self.bootstrap_peers, (list, tuple)):
            raise ValueError("bootstrap_peers must be a list of (host, port) pairs")

        for index, peer in enumerate(self.bootstrap_peers):
            if not isinstance(peer, (list, tuple)) or len(peer) != 2:
                raise ValueError(
                    f"bootstrap_peers[{index}] must be a (host, port) pair"
                )

            host, port = peer
            _validate_host(host, f"bootstrap_peers[{index}].host")
            _validate_port(port, f"bootstrap_peers[{index}].port")

        # Validate the explicit serialized-task peer allowlist.
        if not isinstance(self.trusted_serialized_peers, list):
            raise ValueError("trusted_serialized_peers must be a list")

        trusted_ids: set[str] = set()

        for index, entry in enumerate(self.trusted_serialized_peers):
            if not isinstance(entry, (tuple, list)) or len(entry) != 3:
                raise ValueError(
                    "Each trusted_serialized_peers entry must contain "
                    "(node_id, host, udp_port)"
                )

            node_id, host, udp_port = entry

            if (
                not isinstance(node_id, str)
                or not node_id
                or node_id != node_id.strip()
            ):
                raise ValueError(
                    "trusted_serialized_peers node IDs must be "
                    "non-empty strings without surrounding whitespace"
                )

            if node_id in trusted_ids:
                raise ValueError(
                    "trusted_serialized_peers must not contain duplicate node IDs"
                )

            _validate_host(
                host,
                f"trusted_serialized_peers[{index}].host",
            )

            if (
                not isinstance(udp_port, int)
                or isinstance(udp_port, bool)
                or not 1 <= udp_port <= 65535
            ):
                raise ValueError(
                    "trusted_serialized_peers UDP ports must be "
                    "integers between 1 and 65535"
                )

            trusted_ids.add(node_id)

        self.trusted_serialized_peers = [
            (node_id, host, udp_port)
            for node_id, host, udp_port in self.trusted_serialized_peers
        ]

        if not isinstance(self.peer_signing_keys, dict):
            raise ValueError("peer_signing_keys must be a mapping of node IDs to keys")
        normalized_keys: dict[str, str] = {}
        for peer_id, signing_key in self.peer_signing_keys.items():
            if (
                not isinstance(peer_id, str)
                or not peer_id
                or peer_id != peer_id.strip()
            ):
                raise ValueError("peer_signing_keys contains an invalid node ID")
            if (
                not isinstance(signing_key, str)
                or len(signing_key.encode("utf-8")) < 32
            ):
                raise ValueError(
                    f"Signing key for {peer_id!r} must contain at least 32 UTF-8 bytes"
                )
            normalized_keys[peer_id] = signing_key
        self.peer_signing_keys = normalized_keys

        # TLS paths must either all be configured or all be omitted.
        tls_paths = (
            self.tls_certfile,
            self.tls_keyfile,
            self.tls_ca_file,
        )

        if any(path is not None for path in tls_paths):
            if not all(isinstance(path, str) and path.strip() for path in tls_paths):
                raise ValueError(
                    "tls_certfile, tls_keyfile, and tls_ca_file "
                    "must all be provided together"
                )
