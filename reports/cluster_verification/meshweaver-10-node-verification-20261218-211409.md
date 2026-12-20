# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T21:12:08.467223+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **FAIL**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 332 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 5 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Worker Failure | NOT TESTED | No observation recorded |
| Bootstrap Failure | NOT TESTED | No observation recorded |
| Dashboard | NOT TESTED | The running application intentionally emits only one dashboard snapshot when stdout is redirected. Captured 10/10 startup identities; live refresh, fresh resource values, and state changes require the interactive launcher and were not verified by this run. |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 18088 | 56533 | 54087 | `node-0ffb5c39` |
| node-02-worker | 31276 | 56534 | 54093 | `node-b9cfda7d` |
| node-03-worker | 31508 | 56535 | 54098 | `node-ff0a00c7` |
| node-04-worker | 36724 | 56536 | 54101 | `node-1cdae025` |
| node-05-worker | 32288 | 56537 | 54106 | `node-815573d5` |
| node-06-worker | 24360 | 56538 | 54109 | `node-3c8ffa31` |
| node-07-worker | 7084 | 56539 | 54112 | `node-fd6606b1` |
| node-08-worker | 19116 | 56540 | 54115 | `node-5db3d5ea` |
| node-09-worker | 22360 | 56541 | 54118 | `node-7a1222b0` |
| node-10-worker | 22920 | 56542 | 54123 | `node-02ccbd33` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-0ffb5c39` | 9 | 3/3 | PASS |
| `node-b9cfda7d` | 9 | 3/3 | PASS |
| `node-ff0a00c7` | 9 | 3/3 | PASS |
| `node-1cdae025` | 9 | 3/3 | PASS |
| `node-815573d5` | 9 | 3/3 | PASS |
| `node-3c8ffa31` | 9 | 3/3 | PASS |
| `node-fd6606b1` | 9 | 3/3 | PASS |
| `node-5db3d5ea` | 9 | 3/3 | PASS |
| `node-7a1222b0` | 9 | 3/3 | PASS |
| `node-02ccbd33` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `6933eafe-4bd4-4121-ada7-43b9c1dde2f0` | sum | `node-0ffb5c39` | `node-b9cfda7d` | 1 | COMPLETED | 0.001465 | True |
| `8c336b27-b5f9-4aff-8e36-8c748fcf1e8d` | bounded_compute | `node-0ffb5c39` | `node-b9cfda7d` | 1 | COMPLETED | 0.008646 | True |
| `6479b8fb-aef5-4ac5-bc3d-12b0ec69cc97` | sum | `node-b9cfda7d` | `node-0ffb5c39` | 1 | COMPLETED | 0.000833 | True |
| `e72a6432-8012-4e7f-8c68-7b5101f992fb` | primes_up_to | `node-b9cfda7d` | `node-0ffb5c39` | 1 | COMPLETED | 0.002569 | True |
| `e47070a5-9bed-4e09-8c82-7469f8bc2cb7` | sum | `node-ff0a00c7` | `node-0ffb5c39` | 1 | COMPLETED | 0.001346 | True |
| `ff51cb09-0008-4066-88bd-23700ecf33d9` | delay | `node-ff0a00c7` | `node-0ffb5c39` | 1 | COMPLETED | 0.616262 | True |
| `cc7cb4e6-3926-4058-938c-c1cb62f43876` | sum | `node-1cdae025` | `node-0ffb5c39` | 1 | COMPLETED | 0.001399 | True |
| `1eb4c385-7479-449f-9534-e833d659f205` | bounded_compute | `node-1cdae025` | `node-0ffb5c39` | 1 | COMPLETED | 0.018088 | True |
| `54cd4236-e809-4307-9bc1-250d6cdbf3e8` | sum | `node-815573d5` | `node-0ffb5c39` | 1 | COMPLETED | 0.001174 | True |
| `ea41e28f-e4ce-43d7-9223-85090d6b7e2e` | primes_up_to | `node-815573d5` | `node-0ffb5c39` | 1 | COMPLETED | 0.002172 | True |
| `a856a9a7-f6d5-4201-b102-db04073ce9ee` | sum | `node-3c8ffa31` | `node-fd6606b1` | 1 | COMPLETED | 0.001467 | True |
| `60aa693a-5716-4f9d-abb2-f5c755025f81` | delay | `node-3c8ffa31` | `node-fd6606b1` | 1 | COMPLETED | 0.601696 | True |
| `8b102f39-dcc3-406f-801c-e6ac99de2fda` | sum | `node-fd6606b1` | `node-0ffb5c39` | 1 | COMPLETED | 0.000698 | True |
| `ec0d8a8a-c574-4534-b410-53512c134585` | bounded_compute | `node-fd6606b1` | `node-b9cfda7d` | 1 | COMPLETED | 0.022354 | True |
| `825517c4-148b-47b0-9491-3d80e0c0832f` | sum | `node-5db3d5ea` | `node-815573d5` | 1 | COMPLETED | 0.001247 | True |
| `b51a49f0-25bd-4da3-94d8-f464a277fe1a` | primes_up_to | `node-5db3d5ea` | `node-b9cfda7d` | 1 | COMPLETED | 0.002689 | True |
| `8c99d4b7-46ff-46b6-84b7-d14b5162579c` | sum | `node-7a1222b0` | `node-02ccbd33` | 1 | COMPLETED | 0.001591 | True |
| `800ee36b-10f8-403b-869b-724c73d819a1` | delay | `node-7a1222b0` | `node-02ccbd33` | 1 | COMPLETED | 0.601864 | True |
| `e9fcce42-1b9d-4f72-bc14-42b760a6e259` | sum | `node-02ccbd33` | `node-b9cfda7d` | 1 | COMPLETED | 0.001501 | True |
| `175f8754-9f28-4063-aaea-bd9c39f67df2` | bounded_compute | `node-02ccbd33` | `node-b9cfda7d` | 1 | COMPLETED | 0.016443 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-02ccbd33": 2,
    "node-0ffb5c39": 9,
    "node-815573d5": 1,
    "node-b9cfda7d": 6,
    "node-fd6606b1": 2
  },
  "distinct_workers": 5,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-0ffb5c39": 21.48,
    "node-b9cfda7d": 28.97,
    "node-ff0a00c7": 16.55,
    "node-1cdae025": 25.31,
    "node-815573d5": 45.51,
    "node-3c8ffa31": 23.6,
    "node-fd6606b1": 30.38,
    "node-5db3d5ea": 23.23,
    "node-7a1222b0": 16.35,
    "node-02ccbd33": null
  },
  "summary": "5 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target"
}
```

## Failure and Bootstrap Observations

```json
{
  "worker_failure": {
    "status": "NOT TESTED"
  },
  "bootstrap_failure": {
    "status": "NOT TESTED"
  }
}
```

## Dashboard Observations

```json
{
  "status": "NOT TESTED",
  "nodes": [
    {
      "node_id": "node-0ffb5c39",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-01-bootstrap",
      "expected_node_id": "node-0ffb5c39",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-b9cfda7d",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-02-worker",
      "expected_node_id": "node-b9cfda7d",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-ff0a00c7",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-03-worker",
      "expected_node_id": "node-ff0a00c7",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-1cdae025",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-04-worker",
      "expected_node_id": "node-1cdae025",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-815573d5",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-05-worker",
      "expected_node_id": "node-815573d5",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-3c8ffa31",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-06-worker",
      "expected_node_id": "node-3c8ffa31",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-fd6606b1",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-07-worker",
      "expected_node_id": "node-fd6606b1",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-5db3d5ea",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-08-worker",
      "expected_node_id": "node-5db3d5ea",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-7a1222b0",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-09-worker",
      "expected_node_id": "node-7a1222b0",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-02ccbd33",
      "peers": {
        "active": "0",
        "known": "0",
        "inactive": "0"
      },
      "tasks": {
        "pending": "2",
        "running": "0",
        "completed": "0",
        "failed": "0"
      },
      "resources": {
        "cpu_percent": null,
        "ram_percent": null
      },
      "process": "node-10-worker",
      "expected_node_id": "node-02ccbd33",
      "identity_matches": true,
      "captured_snapshot_count": 1
    }
  ],
  "mode": "non-interactive subprocess log capture",
  "dynamic_refresh_verified": false,
  "summary": "The running application intentionally emits only one dashboard snapshot when stdout is redirected. Captured 10/10 startup identities; live refresh, fresh resource values, and state changes require the interactive launcher and were not verified by this run."
}
```

## Errors and Warnings

- ERROR: TimeoutError: Timed out waiting for in-flight task reassignment and result return
- WARNING: Task retries may execute a function more than once; exactly-once execution is not claimed.
- WARNING: Dashboard dynamic refresh is NOT TESTED: verifier subprocesses use redirected stdout, which intentionally receives one startup snapshot.

## Repeat Command

```powershell
python scripts/dev/verify_10_node_cluster.py
```

The verifier records process logs and stops only child processes it started. Retries can repeat a task; exactly-once execution is not claimed.
