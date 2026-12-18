# MeshWeaver Deployment Guide

MeshWeaver is designed to run without external broker infrastructure (no Redis
or RabbitMQ) on Windows, Linux, and edge devices such as Raspberry Pi. The
latest acceptance run was on Windows loopback; Linux and physical edge-device
deployments have not been verified.

---

## 1. Prerequisites

- Python 3.10 or newer (tested on Python 3.13.5).
- `pip` and `venv`.

---

## 2. Installation (Windows & Linux)

### Windows (PowerShell / CMD)
```powershell
git clone https://github.com/Shravan397/MeshWeaver.git
cd MeshWeaver
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### Linux / Raspberry Pi OS (Debian / Ubuntu)
```bash
git clone https://github.com/Shravan397/MeshWeaver.git
cd MeshWeaver
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
```
The development extra installs pytest, Ruff, and `cryptography` (used only by
the local certificate-generation helper). Core runtime dependencies are listed
separately in `pyproject.toml`.

### Wheel Installation
```bash
python -m pip wheel --no-deps --wheel-dir dist .
python -m pip install dist/meshweaver-0.1.0-py3-none-any.whl
```

---

## 3. Configuration Profiles

Select a profile with `--profile <name>` or `NodeConfig.from_profile("<name>")`:

| Profile | Heartbeat Interval | Heartbeat Timeout | Gossip Interval | Task Timeout | Max Concurrent | Target Environment |
|---|---:|---:|---:|---:|---:|---|
| `development` | 5.0s | 15.0s | 5.0s | 30.0s | 8 | Default local development |
| `cluster-demo` | 2.5s | 8.0s | 3.0s | 20.0s | 8 | Fast local 10-node demos |
| `edge-small` | 5.0s | 18.0s | 6.0s | 45.0s | 4 | Small edge VMs / gateways |
| `constrained` | 8.0s | 25.0s | 10.0s | 60.0s | 2 | Raspberry Pi / low-RAM nodes |

You can also pass `--config-file node.json` containing JSON overrides.

---

## 4. Multi-Node & Edge Deployment

1. **Coordinator / Entry Node** (e.g., `192.168.1.10`):
   ```bash
   meshweaver start --host 0.0.0.0 --port 9000 --role coordinator --profile edge-small --web-dashboard
   ```
   *(Note: The browser dashboard always binds to `127.0.0.1` loopback for security; use an SSH tunnel such as `ssh -L 8765:127.0.0.1:8765 pi@192.168.1.10` to view it remotely.)*

2. **Edge Worker Nodes** (e.g., Raspberry Pi `192.168.1.11`, `192.168.1.12`):
   ```bash
   meshweaver start --host 0.0.0.0 --port 9000 --peer-host 192.168.1.10 --peer-port 9000 --ping --profile constrained
   ```

3. **Firewall Rules**:
   - Allow inbound UDP on the configured `--port` (e.g., `9000`).
   - Allow inbound TCP on the node's advertised TCP port (or pin `--tcp-listen-port` if configuring static firewall rules via `NodeConfig`).

---

## 5. Mutual TLS Certificate Setup

TLS is optional and applies to TCP only. UDP discovery, heartbeat, DHT, and
resource gossip are not encrypted by TLS. Generate a local development
certificate only when needed for the single-node integration test:
```bash
python scripts/dev/generate_dev_certs.py
```
That helper creates one local test identity and must not be used as the leaf
certificate for multiple production nodes. For a multi-node mTLS deployment,
issue a distinct certificate/key for each node from the trusted CA, maintain
normal CA/hostname validation, and map each remote node ID to its certificate's
SHA-256 DER fingerprint in that node's `NodeConfig` JSON. For example:
```bash
{
  "listen_host": "0.0.0.0",
  "listen_port": 9000,
  "tls_certfile": "certs/node-a.crt",
  "tls_keyfile": "certs/node-a.key",
  "tls_ca_file": "certs/ca.crt",
  "tls_peer_fingerprints": {
    "node-b": "REPLACE_WITH_NODE_B_CERT_SHA256_FINGERPRINT"
  }
}
```
Save this as `node-a.json` and start it with:
```bash
meshweaver start --config-file node-a.json
```
Configure the reciprocal fingerprint and each node's bootstrap peer separately.
TLS flags without the peer fingerprint mapping are insufficient: TCP messages
from an unpinned node identity are rejected. See
[MESHWEAVER_SECURITY_SETUP.md](MESHWEAVER_SECURITY_SETUP.md) for the complete
provisioning and serialized-task authorization guidance.

---

## 6. Raspberry Pi Notes

- Core runtime dependencies are Python's standard library and `cloudpickle`; no idle-node memory measurement is claimed here.
- Use `--profile constrained` to reduce heartbeat/gossip frequency on slow Wi-Fi or low-bandwidth links and cap concurrent tasks at `2`.
- Use `--no-terminal-dashboard` when running as a `systemd` background service.

---

## 7. Operational Troubleshooting

- **Address already in use**: Select a free `--port` or stop an existing session with `STOP_MESHWEAVER_10_NODES.cmd` / `meshweaver cluster stop`.
- **No eligible workers in dashboard**: Wait 2–5 seconds after startup for initial `PING`/`PONG` and `RESOURCE_UPDATE` telemetry to arrive.
- **Browser dashboard token rejected**: Ensure `MESHWEAVER_DASHBOARD_TOKEN` is at least 32 UTF-8 bytes and matches the token printed at startup.
- **TLS handshake error on Windows**: Check whether host antivirus TLS/HTTPS scanning (e.g., Avast Web Shield) intercepts `127.0.0.1` loopback traffic.
