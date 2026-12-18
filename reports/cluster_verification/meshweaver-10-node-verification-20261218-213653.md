# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T21:35:17.698312+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **FAIL**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 339 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 5 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Worker Failure | PASS | Terminated PID 23732 while task d0446ac3-3760-41c5-aa13-7d51f0459985 was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | PASS | Bootstrap PID 1524 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606} |
| Dashboard | NOT TESTED | The running application intentionally emits only one dashboard snapshot when stdout is redirected. Captured 10/10 startup identities; live refresh, fresh resource values, and state changes require the interactive launcher and were not verified by this run. |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 1524 | 63027 | 52012 | `node-af3bb639` |
| node-02-worker | 16404 | 63028 | 52015 | `node-d7d70549` |
| node-03-worker | 23732 | 63029 | 52018 | `node-585f50d4` |
| node-04-worker | 30644 | 63030 | 52021 | `node-be3427d9` |
| node-05-worker | 27228 | 63031 | 52024 | `node-4885417f` |
| node-06-worker | 22964 | 63032 | 52027 | `node-b382867e` |
| node-07-worker | 15964 | 63033 | 52030 | `node-8b5bafd1` |
| node-08-worker | 28792 | 63034 | 52033 | `node-fc79a263` |
| node-09-worker | 32356 | 63035 | 52039 | `node-928323ff` |
| node-10-worker | 14604 | 63036 | 52046 | `node-d4307831` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-af3bb639` | 9 | 3/3 | PASS |
| `node-d7d70549` | 9 | 3/3 | PASS |
| `node-585f50d4` | 9 | 3/3 | PASS |
| `node-be3427d9` | 9 | 3/3 | PASS |
| `node-4885417f` | 9 | 3/3 | PASS |
| `node-b382867e` | 9 | 3/3 | PASS |
| `node-8b5bafd1` | 9 | 3/3 | PASS |
| `node-fc79a263` | 9 | 3/3 | PASS |
| `node-928323ff` | 9 | 3/3 | PASS |
| `node-d4307831` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `b17a1836-9033-4ac1-a3e6-5acebe2bc113` | sum | `node-af3bb639` | `node-4885417f` | 1 | COMPLETED | 0.001903 | True |
| `b16661d7-a8ab-4b20-be2c-8775b3f36063` | bounded_compute | `node-af3bb639` | `node-b382867e` | 1 | COMPLETED | 0.017412 | True |
| `232d6c64-1606-4230-bfb1-aac160ea8b8e` | sum | `node-d7d70549` | `node-be3427d9` | 1 | COMPLETED | 0.001046 | True |
| `00db3bf3-826e-47f4-82c1-77b17350cf6d` | primes_up_to | `node-d7d70549` | `node-8b5bafd1` | 1 | COMPLETED | 0.002822 | True |
| `6c9cf198-eb2d-4682-89f5-378334eecfc7` | sum | `node-585f50d4` | `node-be3427d9` | 1 | COMPLETED | 0.001331 | True |
| `c79d81df-885d-4b54-a142-70f6113ab5f3` | delay | `node-585f50d4` | `node-be3427d9` | 1 | COMPLETED | 0.602354 | True |
| `3f4963e0-7c67-4265-9c16-4126067d7d0f` | sum | `node-be3427d9` | `node-af3bb639` | 1 | COMPLETED | 0.001267 | True |
| `4a02bd4d-de56-4445-893b-b391a3029657` | bounded_compute | `node-be3427d9` | `node-af3bb639` | 1 | COMPLETED | 0.018545 | True |
| `2342a3d3-1f40-4f96-99b2-e2ba42818860` | sum | `node-4885417f` | `node-af3bb639` | 1 | COMPLETED | 0.00078 | True |
| `302e23a4-a055-444e-a810-c9d991c8544d` | primes_up_to | `node-4885417f` | `node-af3bb639` | 1 | COMPLETED | 0.003081 | True |
| `86e954df-b2b7-4261-98e7-b015628fe0d1` | sum | `node-b382867e` | `node-af3bb639` | 1 | COMPLETED | 0.00106 | True |
| `a65d45af-8916-4170-a6ec-4acd436264df` | delay | `node-b382867e` | `node-af3bb639` | 1 | COMPLETED | 0.602053 | True |
| `834ad57f-3eff-4326-bca0-6e9bf062149c` | sum | `node-8b5bafd1` | `node-be3427d9` | 1 | COMPLETED | 0.001295 | True |
| `320731a6-e020-465e-b72d-a81d86b3f4fb` | bounded_compute | `node-8b5bafd1` | `node-be3427d9` | 1 | COMPLETED | 0.01071 | True |
| `68aa3e39-f724-4031-bfc9-8027131ab77f` | sum | `node-fc79a263` | `node-be3427d9` | 1 | COMPLETED | 0.001088 | True |
| `d3f72655-32d1-452d-b84b-bd659828ea98` | primes_up_to | `node-fc79a263` | `node-be3427d9` | 1 | COMPLETED | 0.001349 | True |
| `fc7c2157-e7d4-4cb1-ad73-1e4bb17ab402` | sum | `node-928323ff` | `node-4885417f` | 1 | COMPLETED | 0.001528 | True |
| `9bc7abe3-617f-4dd2-9cc9-50238ea6eeff` | delay | `node-928323ff` | `node-8b5bafd1` | 1 | COMPLETED | 0.602312 | True |
| `98f3bf60-9259-4a75-a8f4-c5a18e14a3ad` | sum | `node-d4307831` | `node-8b5bafd1` | 1 | COMPLETED | 0.001167 | True |
| `4736cd6e-1be9-47fc-b35a-a55a085a432e` | bounded_compute | `node-d4307831` | `node-af3bb639` | 1 | COMPLETED | 0.037802 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-4885417f": 2,
    "node-8b5bafd1": 3,
    "node-af3bb639": 7,
    "node-b382867e": 1,
    "node-be3427d9": 7
  },
  "distinct_workers": 5,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-af3bb639": 58.9,
    "node-d7d70549": 48.72,
    "node-585f50d4": 73.38,
    "node-be3427d9": 41.29,
    "node-4885417f": 45.51,
    "node-b382867e": 70.83,
    "node-8b5bafd1": 40.97,
    "node-fc79a263": 45.86,
    "node-928323ff": 72.37,
    "node-d4307831": 31.17
  },
  "summary": "5 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target"
}
```

## Failure and Bootstrap Observations

```json
{
  "worker_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_process": {
      "process": "node-03-worker",
      "pid": 23732,
      "node_id": "node-585f50d4",
      "during_task_id": "d0446ac3-3760-41c5-aa13-7d51f0459985"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "d0446ac3-3760-41c5-aa13-7d51f0459985",
        "assignment_history": [
          {
            "worker_id": "node-585f50d4",
            "attempt": 1
          },
          {
            "worker_id": "node-8b5bafd1",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-8b5bafd1",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.002412,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-8b5bafd1",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.002412,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-928323ff",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001674,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-b382867e",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.0025,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-fc79a263",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001383,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-be3427d9",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001925,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-8b5bafd1",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001357,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-af3bb639",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002236,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-d4307831",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001434,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 23732 while task d0446ac3-3760-41c5-aa13-7d51f0459985 was executing; heartbeat inactive=True, reassignment/result=True"
  },
  "bootstrap_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_bootstrap": {
      "process": "node-01-bootstrap",
      "pid": 1524,
      "node_id": "node-af3bb639"
    },
    "survivor_pings": [
      {
        "node_id": "node-d7d70549",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-be3427d9",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-4885417f",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-b382867e",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-8b5bafd1",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-fc79a263",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-928323ff",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-d4307831",
        "responses": 2,
        "expected_responses": 2
      }
    ],
    "survivor_ping_checks_passed": true,
    "late_joiner": {
      "node_id": "node-74254118",
      "udp_port": 63038,
      "dht_peer_count": 9,
      "task_id": "2d03a89b-9a69-4638-ba0c-9ca9bf63daf1",
      "assigned_worker": "node-be3427d9",
      "attempt": 1,
      "status": "COMPLETED",
      "result": {
        "sum": 606
      },
      "remote_execution_verified": true,
      "assignment_history": [
        {
          "worker_id": "node-be3427d9",
          "attempt": 1
        }
      ]
    },
    "summary": "Bootstrap PID 1524 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606}"
  }
}
```

## Dashboard Observations

```json
{
  "status": "NOT TESTED",
  "nodes": [
    {
      "node_id": "node-af3bb639",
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
      "expected_node_id": "node-af3bb639",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-d7d70549",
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
      "expected_node_id": "node-d7d70549",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-585f50d4",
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
      "expected_node_id": "node-585f50d4",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-be3427d9",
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
      "expected_node_id": "node-be3427d9",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-4885417f",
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
      "expected_node_id": "node-4885417f",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-b382867e",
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
      "expected_node_id": "node-b382867e",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-8b5bafd1",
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
      "expected_node_id": "node-8b5bafd1",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-fc79a263",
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
      "expected_node_id": "node-fc79a263",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-928323ff",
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
      "expected_node_id": "node-928323ff",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-d4307831",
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
      "expected_node_id": "node-d4307831",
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

- WARNING: Task retries may execute a function more than once; exactly-once execution is not claimed.
- WARNING: Dashboard dynamic refresh is NOT TESTED: verifier subprocesses use redirected stdout, which intentionally receives one startup snapshot.

## Repeat Command

```powershell
python scripts/dev/verify_10_node_cluster.py
```

The verifier records process logs and stops only child processes it started. Retries can repeat a task; exactly-once execution is not claimed.
