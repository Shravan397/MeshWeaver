# Final Live Demonstration and Submission Readiness

> **Historical report — superseded.** This report documents an earlier
> degraded demonstration and its partial results. It is retained as historical
> evidence, not as the current acceptance status. See the [latest Final
> Acceptance Report](../FINAL_ACCEPTANCE_REPORT.md) and [December 18, 2026
> cluster verification](../reports/cluster_verification/meshweaver-10-node-verification-20261218-230117.md)
> for the current passing evidence.

## Outcome

**Partial demonstration; final decentralized-network objective not met.** The
official Windows launcher created ten live node processes and external probes
confirmed ten distinct node identities and complete DHT peer views. Three of
five concurrent CLI tasks returned real remote results, but all three were
assigned to one worker. Two tasks stayed pending, and a later PING sweep got no
responses from any node although the node processes still owned their UDP and
TCP sockets. Do not treat this run as proof of sustained live operation,
multi-worker scheduling, or live failure recovery.

Branch: `shravan-work`. No commit or push was made during this historical run.
Existing modifications were preserved.

## Actual Visible Windows Demonstration

Started the corrected official launcher with:

```powershell
python .\launch_10_node_dashboards.py --nodes 10 --no-tasks
```

The launcher reported ten CMD dashboards open and ten UDP endpoints bound.
Windows process inspection found ten launcher-owned CMD processes and ten
independent Python runtime processes. The launcher initially selected UDP
`50174` through `50183`. Runtime PID is the Python child that owned the
network sockets; the adjacent launcher PID is its CMD window.

| UDP | Node ID | TCP | CMD PID | Runtime PID | CPU in PONG |
|---:|---|---:|---:|---:|---:|
| 50174 | node-408f6ab8 | 65074 | 7504 | 15536 | 89.74% |
| 50175 | node-3b2080d4 | 65078 | 1768 | 24696 | 70.59% |
| 50176 | node-7592223a | 65081 | 15576 | 3732 | 24.83% |
| 50177 | node-a49b3af8 | 65084 | 19124 | 5208 | 41.94% |
| 50178 | node-cade176d | 65087 | 37476 | 5236 | 39.35% |
| 50179 | node-c3dc13ed | 65090 | 25672 | 15740 | 60.26% |
| 50180 | node-27133478 | 65093 | 26172 | 30476 | 27.04% |
| 50181 | node-81679a64 | 65096 | 20736 | 16356 | 59.74% |
| 50182 | node-53c6d44d | 65099 | 20952 | 15712 | 71.43% |
| 50183 | node-7f9db6e1 | 65102 | 19804 | 25692 | 48.00% |

Direct UDP PINGs received ten distinct PONG identities, with advertised TCP
ports and runtime CPU readings. A DHT `FIND_NODE` query to each of the ten nodes
returned nine other peers; the union of those responses contained all ten node
IDs. This is stronger evidence than ten isolated PONGs and confirms DHT peer
views at probe time.

The PONG CPU values were observed, but this live run did not capture peer-to-peer
heartbeat logs or full resource-gossip messages. The Windows UI automation
engine rejected observation of the CMD/Terminal app under its built-in safety
policy. I did not bypass that restriction; no screenshot or visual dashboard
verification is claimed.

## Concurrent CLI Task Submissions

Five independent CLI origins were started concurrently with the requested
workloads. The launcher nodes remained separate from these task-origin
processes. Times below are external dispatch-to-result observations polled at
10 ms intervals, not isolated worker CPU execution times. For successful tasks,
the returned payload records `assignment_attempt: 1`; the origin accepts a
result only from its currently assigned peer and matching attempt.

| Task ID | Origin node | Assigned worker | Attempts | Final status | Actual returned result | Observed dispatch-to-result |
|---|---|---|---:|---|---|---:|
| `9afa5ee2-9989-46ef-8bec-d2a5c86d7788` | `node-e164cc0f` | `node-408f6ab8` | 1 | COMPLETED | `factorial(20) = 2432902008176640000` | about 12 ms |
| `a878be67-b2b0-441e-bce7-b3cb91776589` | `node-7a05fadc` | `node-408f6ab8` | 1 | COMPLETED | 168 primes through 1000, from 2 to 997; full array omitted from this report | under 10 ms observed |
| `65b8dd60-8978-4722-9b59-5c6b86cdddbb` | `node-37128c6e` | `node-408f6ab8` | 1 | COMPLETED | bounded computation for 1–5000: `41691670000` | about 16 ms |
| `37e73d45-8bc0-478b-a29f-a9da3c42d7f7` | `node-203b34c0` | none | 0 observed | PENDING; no result | `MESHWEAVER` → `meshweaver` was enqueued but never dispatched | N/A |
| `fd740816-45b9-4aef-b1ca-9675d9ff8390` | `node-8faa8822` | none | 0 observed | PENDING; no result | `sum([10,20,30])` was enqueued but never dispatched | N/A |

The three completed tasks were remote: each dispatch named
`node-408f6ab8`, and the origin accepted the matching result. **They all ran on
the same worker**, so the requested distribution across multiple workers was
not demonstrated. The other two origins logged zero known peers and waited for
an eligible peer. Per-origin process logs were retained outside the repository
and are not included.

After the three completions, another PING sweep received no PONG from any of
the ten original endpoints. Process inspection still found their UDP and TCP
listeners bound. The observation establishes a live-cluster degradation, not
its root cause. The launcher-owned node trees were then stopped using the
recorded session. One of ten CMD trees had already exited; the launcher
reported closing all ten windows and removed its session record. An unrelated,
pre-existing orphaned CMD PID `17332` was left untouched.

## Failure Tolerance Evidence

### A. Stop one idle worker

**Not verified as requested in the visible live cluster.** The ten-node
headless acceptance below stopped a worker after its startup tasks completed
and confirmed nine of nine remaining processes stayed alive. It did not submit
and complete new work after that stop, so it proves process survival only.

### B. Stop a worker during an in-flight task

**Automated multi-process test passed; not demonstrated in the visible
ten-node cluster.** `tests/test_automatic_heartbeat_failover_multiprocess.py`
terminated `worker-a` while its task was executing. Heartbeat detection marked
it inactive, the normal dispatcher reassigned the same task to `worker-b`, and
the authenticated result completed on attempt 2:

- Task: `55ab89c6-bd7a-4d1a-b752-c9a9b4d384b5`
- Result: `42`
- Retry attempt: `2`

This is real process-level fault injection, but it is not evidence that the
visible ten-node cluster recovered in this run.

### C. Stop the original bootstrap

**Not verified.** No bootstrap-stop experiment was performed. DHT peer views
were confirmed before degradation, but bootstrap-independent discovery and new
task execution after bootstrap loss remain unproven here.

## Dashboard Evidence

Ten separate CMD launch processes were created by the official launcher.
Runtime dashboard output was visible in captured CLI-origin logs and showed
live task state (including pending work), but I could not inspect the actual
CMD windows or capture screenshots because Computer Use access to that app was
blocked by policy. Node resources, full topology, worker assignment, and result
presentation in the visible dashboard therefore remain unverified.

## Automated and Headless Validation

Final validation on this worktree:

- `python -m pytest -q`: **356 passed** (third-party pytest deprecation
  warnings only).
- `python -m ruff check .`: **passed**.
- `python -m ruff format --check .`: **82 files already formatted**.
- `python -m compileall -q src tests scripts launch_10_node_dashboards.py`:
  **passed**.
- Ten-node headless acceptance: **passed** — 10 processes, 10 task result
  acceptances, 10 dispatches, 100 peer-discovery observations, 15 DHT lookups,
  41 resource updates, and 9/9 processes alive after stopping one worker.
  This acceptance checks survival after termination, not post-failure work or
  in-flight retry.
- `python scripts/dev/run_release_readiness_audit.py`: **passed** — CLI,
  dependency consistency, secret exclusions, wheel contents, and entry point.
  The wheel was built in a temporary directory outside the repository and is
  not included.

Headless acceptance logs were retained outside the repository and are not
included.

## Submission Readiness

Automated tests, packaging, and headless ten-process acceptance pass. The
visible run confirmed initial ten-node PING/PONG identities and DHT convergence
and completed three remote tasks, but it failed sustained liveness, task
completion for two workloads, and multi-worker distribution. Failure scenarios
A and C and visual dashboard inspection also remain unverified. Therefore this
is **not** an honest basis to claim the final decentralized live-demonstration
objective is complete; another stable interactive run is required before
submission claims those outcomes.
