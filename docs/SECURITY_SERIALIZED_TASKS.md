# Serialized task trust policy

MeshWeaver's serialized task path uses cloudpickle. Deserializing an untrusted
payload can execute attacker-controlled Python behavior. A task hash checks
payload integrity; it does not authenticate the sender.

## Default behavior

Serialized task ingress is disabled unless the node is explicitly configured
with trusted serialized peers through NodeConfig.trusted_serialized_peers:

    NodeConfig(
        listen_host="127.0.0.1",
        listen_port=9000,
        trusted_serialized_peers=[
            ("<trusted-node-id>", "127.0.0.1", 9001),
        ],
    )

Each entry is (node_id, host, udp_port). The sender identity must match the
configured node ID and the observed source endpoint must match the configured
host. UDP additionally requires an exact source-port match. The CLI accepts
repeatable entries, for example:

    python -m meshweaver --host 127.0.0.1 --port 9000 ^
      --trusted-serialized-peer node-a,127.0.0.1,9001 ^
      --trusted-serialized-peer node-b,127.0.0.1,9002


For TCP, the observed remote source port is ephemeral and is not the server's
listening port. TCP authorization therefore checks the observed remote host
against the configured host, while still requiring the configured sender ID.
Address information inside a message payload is never trusted as endpoint
evidence.

## Scope and limitations

The shared authorization helper is used at UDP and TCP ingress for serialized
task assignments and results belonging to serialized tasks. Rejected messages
are stopped before task execution or result deserialization. Ordinary
registered task handlers retain their existing behavior.

This is an operator-managed endpoint allowlist, not cryptographic peer
authentication. It does not protect against a compromised trusted node, host
takeover, or an attacker able to impersonate traffic from an allowed endpoint.
Use an authenticated secure tunnel or implement cryptographic peer
authentication for hostile networks.

Keep the allowlist empty on nodes that must not accept serialized tasks. Do
not populate it automatically from DHT discovery or peer discovery.
