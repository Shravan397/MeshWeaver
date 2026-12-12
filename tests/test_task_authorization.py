import pytest

from meshweaver.config import NodeConfig
from meshweaver.security.task_authorization import authorize_serialized_peer

TRUSTED = [("node-a", "127.0.0.1", 9001)]


@pytest.mark.parametrize(
    ("sender", "endpoint", "transport"),
    [
        ("node-a", ("127.0.0.1", 9001), "udp"),
        ("node-a", ("127.0.0.1", 49152), "tcp"),
    ],
)
def test_trusted_peer_is_authorized(sender, endpoint, transport):
    assert authorize_serialized_peer(
        sender, endpoint, TRUSTED, transport=transport
    )


@pytest.mark.parametrize(
    ("sender", "endpoint", "transport"),
    [
        ("unknown", ("127.0.0.1", 9001), "udp"),
        ("node-a", ("127.0.0.2", 9001), "udp"),
        ("node-a", ("127.0.0.1", 9002), "udp"),
        ("node-a", ("127.0.0.2", 49152), "tcp"),
        ("node-a", None, "udp"),
        ("node-a", ("127.0.0.1", 0), "udp"),
        ("node-a", ("127.0.0.1", True), "udp"),
        (None, ("127.0.0.1", 9001), "udp"),
    ],
)
def test_untrusted_or_malformed_peer_is_rejected(
    sender, endpoint, transport
):
    assert not authorize_serialized_peer(
        sender, endpoint, TRUSTED, transport=transport
    )


def test_empty_allowlist_disables_serialized_ingress():
    assert not authorize_serialized_peer(
        "node-a", ("127.0.0.1", 9001), [], transport="udp"
    )
    assert NodeConfig().trusted_serialized_peers == []


def test_node_config_validates_trusted_peer_entries():
    config = NodeConfig(
        trusted_serialized_peers=[("node-a", "127.0.0.1", 9001)]
    )
    assert config.trusted_serialized_peers == [("node-a", "127.0.0.1", 9001)]

    with pytest.raises(ValueError, match="trusted_serialized_peers"):
        NodeConfig(trusted_serialized_peers=[("node-a", "127.0.0.1", True)])


def test_non_sequence_allowlist_fails_closed():
    assert not authorize_serialized_peer(
        "node-a", ("127.0.0.1", 9001), None, transport="udp"
    )


def test_malformed_allowlist_entry_fails_closed():
    assert not authorize_serialized_peer(
        "node-a",
        ("127.0.0.1", 9001),
        [("node-a", "127.0.0.1")],
        transport="udp",
    )
