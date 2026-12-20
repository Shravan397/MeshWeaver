# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T21:20:28.311647+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **FAIL**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 320 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 6 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Worker Failure | PASS | Terminated PID 31004 while task 853567b7-606f-4b51-bcaa-7ef4e3a6328f was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | NOT TESTED | No observation recorded |
| Dashboard | NOT TESTED | The running application intentionally emits only one dashboard snapshot when stdout is redirected. Captured 10/10 startup identities; live refresh, fresh resource values, and state changes require the interactive launcher and were not verified by this run. |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 9720 | 53028 | 61098 | `node-533fdae8` |
| node-02-worker | 33208 | 53029 | 61101 | `node-70f8880c` |
| node-03-worker | 30220 | 53030 | 61104 | `node-3b1d475e` |
| node-04-worker | 21000 | 53031 | 61107 | `node-5b9281ee` |
| node-05-worker | 36644 | 53032 | 61110 | `node-ae355536` |
| node-06-worker | 2592 | 53033 | 61113 | `node-e997925a` |
| node-07-worker | 27036 | 53034 | 61116 | `node-a7a81ab0` |
| node-08-worker | 31004 | 53035 | 61119 | `node-ba4a0316` |
| node-09-worker | 23128 | 53036 | 61122 | `node-7a7fcd09` |
| node-10-worker | 35764 | 53037 | 61127 | `node-39c72317` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-533fdae8` | 9 | 3/3 | PASS |
| `node-70f8880c` | 9 | 3/3 | PASS |
| `node-3b1d475e` | 9 | 3/3 | PASS |
| `node-5b9281ee` | 9 | 3/3 | PASS |
| `node-ae355536` | 9 | 3/3 | PASS |
| `node-e997925a` | 9 | 3/3 | PASS |
| `node-a7a81ab0` | 9 | 3/3 | PASS |
| `node-ba4a0316` | 9 | 3/3 | PASS |
| `node-7a7fcd09` | 9 | 3/3 | PASS |
| `node-39c72317` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `b4aecd32-0ee8-4cde-bf52-5aa4edd38cd3` | sum | `node-533fdae8` | `node-70f8880c` | 1 | COMPLETED | 0.000801 | True |
| `ebdeeb2d-228e-4abe-be69-099a3577aafb` | bounded_compute | `node-533fdae8` | `node-70f8880c` | 1 | COMPLETED | 0.014359 | True |
| `948339ac-43fa-4882-bdf1-735f7f9b8894` | sum | `node-70f8880c` | `node-533fdae8` | 1 | COMPLETED | 0.002152 | True |
| `7f0d938b-38c8-427c-ba45-bbe5903bcdaa` | primes_up_to | `node-70f8880c` | `node-533fdae8` | 1 | COMPLETED | 0.002567 | True |
| `1420abe8-4570-4035-9eb5-5bafebae153f` | sum | `node-3b1d475e` | `node-533fdae8` | 1 | COMPLETED | 0.000953 | True |
| `9d7a7474-7e79-4dd7-a48a-19881a8e42b1` | delay | `node-3b1d475e` | `node-533fdae8` | 1 | COMPLETED | 0.601778 | True |
| `9c9b4a5e-6314-42d6-a43c-eed620c60c79` | sum | `node-5b9281ee` | `node-533fdae8` | 1 | COMPLETED | 0.001912 | True |
| `580b51df-c07e-4819-b4a3-19af27d157c0` | bounded_compute | `node-5b9281ee` | `node-533fdae8` | 1 | COMPLETED | 0.014251 | True |
| `af66d409-d721-4bde-90ba-3861844b52e5` | sum | `node-ae355536` | `node-e997925a` | 1 | COMPLETED | 0.001214 | True |
| `a54837d1-f79c-4000-b1a6-a42e81353f5f` | primes_up_to | `node-ae355536` | `node-e997925a` | 1 | COMPLETED | 0.002588 | True |
| `f28f88af-cf18-49ab-86b6-9b86c795e1a9` | sum | `node-e997925a` | `node-a7a81ab0` | 1 | COMPLETED | 0.001346 | True |
| `424dda0c-35c4-4295-a912-f77c9bae850c` | delay | `node-e997925a` | `node-a7a81ab0` | 1 | COMPLETED | 0.60586 | True |
| `e4de04db-1f04-4dbe-9f08-fff005cb6e75` | sum | `node-a7a81ab0` | `node-533fdae8` | 1 | COMPLETED | 0.001466 | True |
| `62beede7-590b-4825-97ef-258fb0740aaa` | bounded_compute | `node-a7a81ab0` | `node-533fdae8` | 1 | COMPLETED | 0.018978 | True |
| `798b8571-bdfa-4f03-825b-40bd4f4cbc15` | sum | `node-ba4a0316` | `node-533fdae8` | 1 | COMPLETED | 0.002003 | True |
| `783626db-a4b6-489a-9d5e-0a2a6e4a6ae8` | primes_up_to | `node-ba4a0316` | `node-533fdae8` | 1 | COMPLETED | 0.002206 | True |
| `6cf7c04e-6c2b-4e3c-9da8-598df58bb1c3` | sum | `node-7a7fcd09` | `node-70f8880c` | 1 | COMPLETED | 0.001124 | True |
| `8611d4e4-dc8e-4326-9bfd-4c86cd81af0f` | delay | `node-7a7fcd09` | `node-70f8880c` | 1 | COMPLETED | 0.603155 | True |
| `d41b1ea6-7537-4d8d-a10c-f6c9dc84a181` | sum | `node-39c72317` | `node-ba4a0316` | 1 | COMPLETED | 0.001588 | True |
| `3391b5e7-4d32-4d1d-837d-d9c6e4d25c5e` | bounded_compute | `node-39c72317` | `node-7a7fcd09` | 1 | COMPLETED | 0.020484 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-533fdae8": 10,
    "node-70f8880c": 4,
    "node-7a7fcd09": 1,
    "node-a7a81ab0": 2,
    "node-ba4a0316": 1,
    "node-e997925a": 2
  },
  "distinct_workers": 6,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-533fdae8": 17.14,
    "node-70f8880c": 15.58,
    "node-3b1d475e": 19.44,
    "node-5b9281ee": 9.02,
    "node-ae355536": 19.69,
    "node-e997925a": 23.24,
    "node-a7a81ab0": 11.11,
    "node-ba4a0316": 20.33,
    "node-7a7fcd09": 28.17,
    "node-39c72317": 25.28
  },
  "summary": "6 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target"
}
```

## Failure and Bootstrap Observations

```json
{
  "worker_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_process": {
      "process": "node-08-worker",
      "pid": 31004,
      "node_id": "node-ba4a0316",
      "during_task_id": "853567b7-606f-4b51-bcaa-7ef4e3a6328f"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "853567b7-606f-4b51-bcaa-7ef4e3a6328f",
        "assignment_history": [
          {
            "worker_id": "node-ba4a0316",
            "attempt": 1
          },
          {
            "worker_id": "node-7a7fcd09",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-7a7fcd09",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.003018,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-7a7fcd09",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.003018,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-39c72317",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001405,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-ae355536",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002803,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-a7a81ab0",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001663,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-7a7fcd09",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002317,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-70f8880c",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002786,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-533fdae8",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002841,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-3b1d475e",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001673,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 31004 while task 853567b7-606f-4b51-bcaa-7ef4e3a6328f was executing; heartbeat inactive=True, reassignment/result=True"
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
      "node_id": "node-533fdae8",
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
      "expected_node_id": "node-533fdae8",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-70f8880c",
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
      "expected_node_id": "node-70f8880c",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-3b1d475e",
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
      "expected_node_id": "node-3b1d475e",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-5b9281ee",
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
      "expected_node_id": "node-5b9281ee",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-ae355536",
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
      "expected_node_id": "node-ae355536",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-e997925a",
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
      "expected_node_id": "node-e997925a",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-a7a81ab0",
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
      "expected_node_id": "node-a7a81ab0",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-ba4a0316",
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
      "expected_node_id": "node-ba4a0316",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-7a7fcd09",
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
      "expected_node_id": "node-7a7fcd09",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-39c72317",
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
      "expected_node_id": "node-39c72317",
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

- ERROR: RuntimeError: A node exited while waiting for post-bootstrap late joiner startup: node-01-bootstrap (exit 1), node-08-worker (exit 1)
- WARNING: Task retries may execute a function more than once; exactly-once execution is not claimed.
- WARNING: Dashboard dynamic refresh is NOT TESTED: verifier subprocesses use redirected stdout, which intentionally receives one startup snapshot.

## Repeat Command

```powershell
python scripts/dev/verify_10_node_cluster.py
```

The verifier records process logs and stops only child processes it started. Retries can repeat a task; exactly-once execution is not claimed.
