# MeshWeaver authenticated task setup

The runtime security integration adds HMAC-SHA256 authentication to serialized `TASK_ASSIGN` and `TASK_RESULT` messages, plus bounded replay protection. The endpoint allowlist remains in force. Serialized tasks are not dispatched unless the coordinator has a shared key configured for the selected worker.

## 1. Create a shared secret for each peer pair

Generate a 256-bit key on a trusted machine:

```cmd
python -c "import secrets; print(secrets.token_hex(32))"
```

Use the same generated value on both peers, exchanged through a secure channel. For example, if node `node-a` communicates with `node-b`, node A maps `node-b` to the shared value and node B maps `node-a` to that same value.

## 2. Create each node's key file

Create `.meshweaver-peer-keys.json` in the project root. Example only — replace IDs and value with your actual peer ID and secret:

```json
{
  "node-b": "REPLACE_WITH_THE_SAME_64_CHARACTER_HEX_SECRET"
}
```

Do not commit this file. Add this line to `.gitignore` if it is not already present:

```gitignore
.meshweaver-peer-keys.json
```

## 3. Configure the trusted serialized peer allowlist

The peer ID, host, and UDP port must match the peer record used by MeshWeaver. Launch a node with both the endpoint allowlist and key file configured:

```cmd
python -m meshweaver --host 127.0.0.1 --port 9000 --trusted-serialized-peer node-b,127.0.0.1,9001 --peer-keys-file .meshweaver-peer-keys.json
```

Use the corresponding remote node ID, host, and UDP port on the other node. For TCP ingress the runtime matches the peer ID and remote host because the TCP source port is ephemeral.

## 4. Mutual TLS remains a separate TCP transport setting

When certificates are provisioned for both peers, also provide all three options:

```cmd
--tls-certfile certs\node.crt --tls-keyfile certs\node.key --tls-ca-file certs\ca.crt
```

The three TLS arguments must be supplied together. TLS applies to TCP only; UDP discovery, heartbeat, DHT, and resource messages are not encrypted by TLS.

## Security boundaries

- HMAC uses a shared secret per peer pair. It authenticates message integrity and possession of that shared secret; it is not a public-key signature scheme.
- Endpoint authorization and HMAC verification are both required for serialized task messages received by the application runtime.
- Replay protection is in-memory, per running node, and retains message IDs for five minutes by default. Restarting a node clears that replay cache.
- `cloudpickle` payloads can execute arbitrary Python code. HMAC and an allowlist restrict who may submit such work; they do not sandbox the submitted code. Only authorize peers you fully trust, and run workers with least-privilege OS permissions.
- Do not expose UDP listeners to untrusted networks. Use a protected network/VPN/firewall policy in addition to application-level authentication.
