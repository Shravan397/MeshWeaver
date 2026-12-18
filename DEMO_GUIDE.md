# MeshWeaver Final Demonstration Guide

This guide demonstrates the verified browser-based workflow: a ten-node
cluster, live peer/resource visibility, remote task submission and results,
weighted scheduling evidence, and recovery verification. Do not present
unverified terminal-dashboard refresh, active mTLS on the default demo, or
running-task cancellation as demonstrated capabilities.

## 1. Prepare and launch the ten-node cluster

From the project root, run:

```powershell
.\OPEN_MESHWEAVER_DASHBOARD.cmd
```

The launcher opens ten independent Python processes in titled CMD windows:
Node 01 is the coordinator, and Nodes 02-10 are workers. It reserves distinct
local UDP ports; each node advertises its TCP listener. The launcher prints the
dashboard URL and access token, then opens the browser. The default URL is
`http://127.0.0.1:8765`. Enter the printed token to connect. If
`MESHWEAVER_DASHBOARD_TOKEN` already contains at least 32 UTF-8 bytes, that value
is used; otherwise the launcher generates one.

One small arithmetic task per node is submitted at startup by default. To start
without those initial tasks, run:

```powershell
.\.venv\Scripts\python.exe scripts\dev\launch_10_node_dashboards.py --nodes 10 --web-dashboard --no-tasks
```

The terminal UI is enabled in the node windows, but interactive TTY refresh is
**NOT TESTED**. Use the browser Control Center for demonstrated live status.

## 2. Show discovery and resource reporting

After nodes converge:

1. In **Overview**, show the online nodes, eligible workers, resource telemetry,
   task summary, and WebSocket-connected state.
2. In **Network Topology**, show the discovered peers and routing view.
3. In **Nodes**, inspect CPU, RAM, available memory, active task counts, and
   heartbeat/resource freshness where shown.

The latest acceptance verifier started exactly ten application-node processes.
Its dashboard view showed ten nodes with live resource fields; it can also
report a verifier probe identity in the known-node total.

## 3. Submit and observe a remote task

1. Open **Submit Task** and choose a bounded built-in workload such as
   **Matrix multiplication**, **Prime sieve**, or **Fibonacci computation**.
2. Leave worker selection on automatic, submit, and open the task details.
3. Verify the returned result, submitting node, remote worker, and completed
   task state. The browser dashboard uses the authenticated REST API; the
   WebSocket publishes task state changes, including completion.
4. Open **Tasks** and **Scheduler** to inspect assignment and score history.

The latest live acceptance run verified seven browser submissions, with seven
validated remote results across four workers and seven completed task records
visible through a fresh WebSocket state frame. Actual worker distribution
depends on the current resource reports.

## 4. Inspect weighted scheduling

Open **Scheduler** and show the recorded worker-score details and decisions.
The dispatcher selects the minimum-scoring eligible worker. The score uses
reported CPU, RAM pressure and availability, worker-reported active tasks,
local outstanding assignments, resource freshness, and heartbeat RTT. The
latest acceptance JSON records all these selected-worker inputs/components for
the seven browser-submitted tasks and confirms each selected score was the
minimum among the recorded eligible scores.

## 5. Show failure recovery

The repeatable automated test below exercises process failure and task
reassignment using its own managed processes:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_automatic_heartbeat_failover_multiprocess.py -v
```

For the full ten-node acceptance run, use:

```powershell
.\.venv\Scripts\python.exe scripts\dev\verify_10_node_cluster.py --nodes 10 --timeout 90 --report-dir reports\cluster_verification
```

The latest live run terminated a worker while a task was in progress, detected
its failure, reassigned the task, and verified the result. It also stopped the
bootstrap node, confirmed 16/16 survivor probes succeeded, and verified a
late-joining node completed a remote task. Retries are at-least-once, not
exactly-once.

## 6. Explain security accurately

The default ten-node demo does **not** enable mutual TLS. The Security view
shows configured status and current counters; zero counters do not demonstrate
that a mechanism was exercised. The latest full test suite passed the real
mTLS integration test, including rejection of an unbound certificate identity
and authenticated task execution.

For a clean checkout that lacks local development certificates, generate them
once before running the targeted test:

```powershell
.\.venv\Scripts\python.exe scripts\dev\generate_dev_certs.py
.\.venv\Scripts\python.exe -m pytest tests\test_authenticated_tcp_tls_integration.py tests\test_task_authorization.py -v
```

The helper produces one local test identity. Production mTLS requires unique
certificates per node, CA and hostname validation, and a configured SHA-256
fingerprint pin for each remote node ID. UDP discovery, heartbeat, DHT, and
gossip traffic is not encrypted by TLS. See
[Security Setup](MESHWEAVER_SECURITY_SETUP.md).

## 7. Optional CLI task submission

Replace `<TOKEN>` with the token printed by the launcher. In PowerShell:

```powershell
$env:MESHWEAVER_DASHBOARD_TOKEN = "<TOKEN>"
.\.venv\Scripts\python.exe -m meshweaver version
.\.venv\Scripts\python.exe -m meshweaver node status
.\.venv\Scripts\python.exe -m meshweaver peers
.\.venv\Scripts\python.exe -m meshweaver submit sum_numbers --kwargs '{"numbers":[1,2,3]}' --name cli-demo
.\.venv\Scripts\python.exe -m meshweaver tasks
.\.venv\Scripts\python.exe -m meshweaver health
```

## 8. Stop the cluster and review evidence

While the launcher session is active, stop its recorded process tree with:

```powershell
.\STOP_MESHWEAVER_10_NODES.cmd
```

Alternatively, press Ctrl+C in the launcher window for supervised shutdown.
The latest December 18, 2026 evidence is linked from the
[Final Acceptance Report](FINAL_ACCEPTANCE_REPORT.md):
[Markdown](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.md)
and [JSON](reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.json).

## Known limitations

- Assigned/running tasks cannot be cancelled remotely; only pending,
  undispatched tasks can be cancelled.
- A worker at `max_concurrent_tasks` rejects the assignment before execution.
  The origin records failure and does not automatically retry that rejection.
- Interactive terminal-dashboard refresh is **NOT TESTED**.
- The live ten-node acceptance run was on Windows loopback. Linux and physical
  edge-device deployments have not been verified.
