# MeshWeaver Security Architecture

## 1. Threat Model

MeshWeaver is designed for distributed edge nodes operating over potentially untrusted or semi-trusted networks. Key threats addressed:

1. **Spoofed or unauthorized task execution requests** (especially serialized Python callables).
2. **Message tampering and eavesdropping** on TCP task transport.
3. **Replay attacks** re-submitting captured `TASK_ASSIGN` or `TASK_RESULT` frames.
4. **Malformed or oversized packets** attempting parser crashes or memory exhaustion.
5. **Browser dashboard CSRF / unauthenticated local access**.

---

## 2. Cryptographic Identity & Transport Security (Mutual TLS)

- Framed TCP task transport (`src/meshweaver/network/tcp.py`) supports optional **Mutual TLS (mTLS)** via `build_server_ssl_context` and `build_client_ssl_context`.
- Both client and server enforce:
  - Minimum TLS version `TLSv1.2`.
  - `ssl.CERT_REQUIRED` peer certificate verification against `--tls-ca-file`.
  - Server hostname/SAN verification (`check_hostname = True`).
- Local development certificate generation is automated by `scripts/dev/generate_dev_certs.py` (writes `certs/ca.crt`, `certs/ca.key`, `certs/node.crt`, `certs/node.key` with SANs `localhost`, `127.0.0.1`, `::1`).
- **Private key protection**: `certs/`, `*.key`, `*.pem`, and `.meshweaver-peer-keys.json` are excluded in `.gitignore` and excluded from wheel builds (`scripts/dev/run_release_readiness_audit.py`).

### Production Certificate Recommendations

- Use a dedicated organizational PKI / CA per deployment.
- Issue distinct leaf certificates and private keys per node with node-specific hostnames/IPs in Subject Alternative Names (SAN).
- Rotate leaf certificates before expiration and store private keys with strict filesystem permissions (`0600` on Linux).

---

## 3. Message Authentication, Integrity & Replay Protection

- **HMAC-SHA256 (`src/meshweaver/security/signatures.py`)**:
  - Serialized task assignments and results are signed with canonical JSON serialization (`sort_keys=True`, `allow_nan=False`) using per-peer shared secrets (`>= 32` UTF-8 bytes) loaded via `--peer-keys-file`.
  - Verification uses constant-time `hmac.compare_digest` and never modifies payloads prior to verification.
- **Endpoint & Peer Allowlist (`src/meshweaver/security/task_authorization.py`)**:
  - Remote serialized task execution is disabled by default (`trusted_serialized_peers = []`).
  - Incoming serialized messages are rejected unless `(sender_id, remote_host[, remote_udp_port])` matches an explicit `--trusted-serialized-peer` entry.
- **Replay Guard (`src/meshweaver/security/replay.py`)**:
  - `ReplayGuard` enforces bounded TTL (`ttl_seconds=300.0`), future clock skew bounds (`max_future_skew_seconds=30.0`), and `(sender_id, message_id)` deduplication.
- **Security Audit Telemetry (`src/meshweaver/observability.py`)**:
  - Tracks verified signatures, invalid signatures, replay rejections, and unauthorized peer rejections—surfaced live in the dashboard's **Security** page without ever exposing keys or secrets.

---

## 4. Serialized Code Risk & Trust Boundary

> **CRITICAL PRINCIPLE:** `cloudpickle` deserialization can execute arbitrary Python code. TLS protects configured TCP transport and authenticates configured peer certificates; HMAC verifies message integrity and possession of a shared secret. Neither makes untrusted serialized code safe or sandboxes its execution.

- MeshWeaver enforces a fail-closed boundary:
  1. Browser dashboard users **cannot** submit arbitrary Python code; they may only choose from validated, bounded built-in workloads (`src/meshweaver/tasks/demo_workloads.py`).
  2. `TaskExecutor.dispatch_next()` refuses to dispatch `__serialized__` tasks unless a signing key exists for the target worker.
  3. Incoming `__serialized__` messages are verified (peer registry + endpoint allowlist + HMAC-SHA256 + `ReplayGuard` + `SHA-256` payload hash) **before** `cloudpickle.loads` is ever called.

---

## 5. Known Security Limitations

1. **No OS-level container/seccomp sandbox** around worker execution of trusted `cloudpickle` callables.
2. **UDP control messages** (`PING`, `PONG`, `FIND_NODE`, `NODES`, `RESOURCE_UPDATE`) and built-in task assignments/results sent over UDP are not encrypted or authenticated. The current UDP task path does not bind these messages to an authorized peer endpoint. TCP task traffic is protected by certificate authentication and encryption only when mTLS is configured. Do not expose UDP listeners to untrusted networks; restrict access with a trusted network or firewall.
3. **Symmetric HMAC keys** require out-of-band distribution between trusted peers.
4. **Local antivirus TLS inspection** (e.g., Avast Web/Mail Shield on Windows) may intercept loopback TLS sockets if enabled by the host OS, causing `SSLCertVerificationError` against the local CA.
