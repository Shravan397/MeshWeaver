"""Shared ingress authorization for serialized task messages.

This is endpoint-based authorization, not cryptographic peer authentication.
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
    """Check whether a serialized-task sender matches a trusted endpoint.

    UDP checks sender ID, source host, and source port.
    TCP checks sender ID and remote host because the client's source port
    is ephemeral.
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

    if (
        not isinstance(host, str)
        or not host
        or not isinstance(port, int)
        or isinstance(port, bool)
        or not 1 <= port <= 65535
        or transport not in {"udp", "tcp"}
    ):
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
