"""Shared ingress authorization for serialized task messages.

The allowlist is an operator-managed endpoint restriction, not cryptographic
peer authentication. Use authenticated network tunnels or a future
cryptographic handshake when hostile network participants are in scope.
"""

from __future__ import annotations

from collections.abc import Sequence


def authorize_serialized_peer(
    sender_id: object,
    observed_endpoint: tuple[str, int] | None,
    trusted_peers: Sequence[tuple[str, str, int]],
    *,
    transport: str,
) -> bool:
    """Return whether an observed sender matches an explicit trust entry.

    UDP validates both source host and source port. TCP validates the observed
    remote host only: a TCP client's source port is ephemeral and cannot be
    compared with the server's listening port.
    """
    if not isinstance(trusted_peers, (list, tuple)):
        return False

    if (
        not isinstance(sender_id, str)
        or not sender_id
        or observed_endpoint is None
        or not isinstance(observed_endpoint, tuple)
        or len(observed_endpoint) != 2
    ):
        return False

    host, port = observed_endpoint
    if not isinstance(host, str) or not host:
        return False
    if (
        not isinstance(port, int)
        or isinstance(port, bool)
        or not 1 <= port <= 65535
    ):
        return False
    if transport not in {"udp", "tcp"}:
        return False

    for entry in trusted_peers:
        if not isinstance(entry, (tuple, list)) or len(entry) != 3:
            continue
        trusted_id, trusted_host, trusted_udp_port = entry
        if (
            not isinstance(trusted_id, str)
            or not trusted_id
            or not isinstance(trusted_host, str)
            or not trusted_host
            or not isinstance(trusted_udp_port, int)
            or isinstance(trusted_udp_port, bool)
            or not 1 <= trusted_udp_port <= 65535
        ):
            continue
        if sender_id != trusted_id or host != trusted_host:
            continue
        if transport == "tcp":
            return True
        return port == trusted_udp_port

    return False
