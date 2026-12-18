# MeshWeaver Security

For the current security overview see the root [Security Guide](../SECURITY.md)
and [Security Setup](../MESHWEAVER_SECURITY_SETUP.md). This page is retained as
a concise summary of the relevant controls.

## Authentication

Serialized task assignment and result messages are protected with HMAC-SHA256.
HMAC is a symmetric shared-secret mechanism, not an asymmetric digital signature.
Configure keys with `--peer-keys-file`, where the JSON object maps remote node IDs
to keys of at least 32 UTF-8 bytes.

An HMAC-valid message is also checked for sender ID, timestamp, message ID, replay
history, trusted peer allowlist and observed network endpoint before deserialization.

## Authorization

Use repeated `--trusted-serialized-peer NODE_ID,HOST,UDP_PORT` options to allow
remote serialized task ingress. For UDP, the sender ID and source endpoint must match.
For TCP, the sender ID and remote host must match the allowlist entry. Empty allowlists
disable serialized task ingress.

## Replay protection

The runtime uses a bounded `ReplayGuard` to reject expired, future-dated, duplicated
and replayed message IDs. Normal messages are not protected by HMAC in the current
implementation; do not interpret replay protection as universal UDP authentication.

## Mutual TLS

Optional TCP mutual TLS is enabled by supplying all of:

- `--tls-certfile`
- `--tls-keyfile`
- `--tls-ca-file`

The server and client verify peer certificates against the supplied CA and keep
hostname verification enabled. Each remote node ID must also have a configured
SHA-256 certificate fingerprint pin; ingress rejects missing or mismatched
pins. Use a distinct leaf certificate per node. The CLI TLS paths can be
provided with a JSON `NodeConfig` file containing `tls_peer_fingerprints`.
Keep private keys outside the repository and exclude them with `.gitignore`.

TLS protects configured TCP connections only; it does not encrypt UDP. HMAC
applies to serialized task messages when configured, not general UDP control
traffic.

## Serialized-code risk

Cloudpickle deserialization can execute arbitrary code. Serialized tasks must only be
accepted from explicitly trusted processes. HMAC detects modification only when keys
remain secret; it does not provide execution isolation.

Never use default or committed shared secrets for a production deployment.
