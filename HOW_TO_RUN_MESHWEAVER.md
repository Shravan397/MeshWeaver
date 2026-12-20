# How to Run MeshWeaver

This guide covers a clean Windows setup, the ten-node browser demonstration,
task submission, shutdown, and repeatable acceptance checks. The browser
demonstration is the recommended delivery path. Interactive terminal-dashboard
refresh has not been verified.

## Requirements and installation

- Windows 10 or later for the supplied CMD launchers.
- Python 3.10 or later and `pip`.
- Allow local loopback UDP/TCP traffic. The launcher reserves UDP ports and
  nodes bind their TCP listeners to OS-assigned ports. The browser dashboard
  defaults to `127.0.0.1:8765`.

From the checked-out project root, in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

The `dev` extra installs pytest, Ruff, and `cryptography` for local TLS test
certificate generation. Core runtime dependencies are declared separately.
To run the mTLS integration test in a fresh checkout, generate test certificates:

```powershell
.\.venv\Scripts\python.exe scripts\dev\generate_dev_certs.py
```

This development helper creates one local certificate identity. Do not reuse
that leaf certificate for multiple TLS node identities; configure distinct
certificates and peer fingerprint pins for a multi-node mTLS deployment. The
generated `certs/` directory and private keys are ignored by Git.

## Start the ten-node demonstration

Recommended: launch ten independent node processes and the authenticated
Browser Control Center:

```powershell
.\OPEN_MESHWEAVER_DASHBOARD.cmd
```

The launcher opens one CMD window per node, starts Node 01 as coordinator and
Nodes 02-10 as workers, prints the dashboard URL and token, and opens the default
browser. It submits a small arithmetic task per node by default. Enter the
printed token in the dashboard. The URL is `http://127.0.0.1:8765` unless
overridden; the browser dashboard binds to loopback.

The interactive terminal UI is enabled in the node windows, but its live TTY
refresh is **NOT TESTED**. Use the browser dashboard for the demonstrated live
node/task status.

Equivalent direct launch:

```powershell
.\.venv\Scripts\python.exe scripts\dev\launch_10_node_dashboards.py --nodes 10 --web-dashboard
```

To omit startup tasks:

```powershell
.\.venv\Scripts\python.exe scripts\dev\launch_10_node_dashboards.py --nodes 10 --web-dashboard --no-tasks
```

To launch ten node windows without the browser dashboard, use
`LAUNCH_MESHWEAVER_10_NODES.cmd`. `RUN_MESHWEAVER_DEMO.cmd` starts the same
interactive cluster launcher without enabling the browser dashboard.

## Demonstrate browser task submission

1. In the browser, connect using the token printed by the launcher.
2. Show the discovered nodes, resource telemetry, task list, and scheduler
   decision information after peers have converged.
3. Open **Submit Task**, choose a bounded built-in workload (for example
   **Matrix multiplication** or **Fibonacci computation**), and submit it.
4. Confirm the returned task result and remote worker identity. The authenticated
   WebSocket publishes task state updates, including completion.

The default launcher does not enable mutual TLS. The Security view reports the
actual configured state; zero HMAC/TLS counters in this demo do not demonstrate
that those mechanisms were exercised. See
[Security Setup](MESHWEAVER_SECURITY_SETUP.md) for a separately configured
secure transport.

## Submit a task from the CLI

Use the token printed by the launcher. In PowerShell:

```powershell
$env:MESHWEAVER_DASHBOARD_TOKEN = "<TOKEN>"
.\.venv\Scripts\python.exe -m meshweaver submit sum_numbers --kwargs '{"numbers":[1,2,3]}' --name final-demo
.\.venv\Scripts\python.exe -m meshweaver tasks
.\.venv\Scripts\python.exe -m meshweaver peers
.\.venv\Scripts\python.exe -m meshweaver health
```

The CLI workload interface accepts only the validated dashboard workload
catalog. A token can also be supplied with `--token`.

## Stop the demo

```powershell
.\STOP_MESHWEAVER_10_NODES.cmd
```

The stop script uses the process IDs recorded by the launcher session. Use it
while that session is active, or press Ctrl+C in the launcher window for
supervised shutdown. Closing an individual node window stops that node; it does
not stop the remaining nodes.

## Reproduce the acceptance verification

Run the complete suite and quality checks:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\ruff.exe format --check src tests scripts launch_10_node_dashboards.py
.\.venv\Scripts\python.exe -m compileall -q src tests scripts launch_10_node_dashboards.py
```

Run the independent-process ten-node verifier (it manages and stops only the
processes it starts, and retains its log directory):

```powershell
.\.venv\Scripts\python.exe scripts\dev\verify_10_node_cluster.py --nodes 10 --timeout 90 --report-dir reports\cluster_verification
```

The latest recorded complete suite was **411 passed**. The latest live
ten-node verification on December 18, 2026 passed. See the
[latest cluster report](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.md),
[JSON evidence](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.json),
and [Final Acceptance Report](FINAL_ACCEPTANCE_REPORT.md).

## Important limitations

- Assigned/running tasks cannot be cancelled remotely. Only pending,
  undispatched tasks can be cancelled.
- A worker at `max_concurrent_tasks` rejects an assignment before execution;
  the origin records the rejection as failure and does not automatically retry
  it.
- Retries are at-least-once; tasks may run more than once after worker failure.
- UDP control traffic is not encrypted. TLS applies to TCP and requires
  CA/hostname validation plus a certificate fingerprint pin for each remote
  node identity.
- The interactive terminal dashboard's live TTY refresh is **NOT TESTED**.
- The live ten-node acceptance run was on Windows loopback. Linux and physical
  edge-device deployment instructions are provided but were not hardware tested.
