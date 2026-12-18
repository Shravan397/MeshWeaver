# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T21:54:29.804045+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **PASS**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 338 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 7 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Dashboard | PASS | Browser Control Center at http://127.0.0.1:55176: auth 401/200 OK, WebSocket OK, 11 cluster nodes visible, 7/7 submitted tasks completed remotely across 3 distinct workers |
| Terminal Dashboard | NOT TESTED | Redirected subprocess stdout emits 1 startup snapshot (10/10 startup identities); live interactive TTY refresh is verified separately. |
| Worker Failure | PASS | Terminated PID 8600 while task 9694a242-b658-48cb-9782-7877a49b131d was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | PASS | Bootstrap PID 5048 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606} |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 5048 | 58144 | 55175 | `node-7a1367dc` |
| node-02-worker | 8600 | 58145 | 53489 | `node-c8d9fc7a` |
| node-03-worker | 34328 | 58146 | 53492 | `node-2e8a4d4d` |
| node-04-worker | 5052 | 58147 | 53495 | `node-8ef377de` |
| node-05-worker | 32464 | 58148 | 53498 | `node-40d4703a` |
| node-06-worker | 4012 | 58149 | 53501 | `node-38b78c9a` |
| node-07-worker | 18152 | 58150 | 53505 | `node-a41ac9c8` |
| node-08-worker | 34624 | 58151 | 53508 | `node-30de77e3` |
| node-09-worker | 22628 | 58152 | 53515 | `node-ef8760a0` |
| node-10-worker | 3056 | 58153 | 53520 | `node-c2b3d280` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-7a1367dc` | 9 | 3/3 | PASS |
| `node-c8d9fc7a` | 9 | 3/3 | PASS |
| `node-2e8a4d4d` | 9 | 3/3 | PASS |
| `node-8ef377de` | 9 | 3/3 | PASS |
| `node-40d4703a` | 9 | 3/3 | PASS |
| `node-38b78c9a` | 9 | 3/3 | PASS |
| `node-a41ac9c8` | 9 | 3/3 | PASS |
| `node-30de77e3` | 9 | 3/3 | PASS |
| `node-ef8760a0` | 9 | 3/3 | PASS |
| `node-c2b3d280` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `a4234176-274c-488d-bd8d-be175a67db36` | sum | `node-7a1367dc` | `node-c8d9fc7a` | 1 | COMPLETED | 0.001377 | True |
| `5ee02507-1624-4328-a53a-f1fec8d1c336` | bounded_compute | `node-7a1367dc` | `node-c8d9fc7a` | 1 | COMPLETED | 0.013146 | True |
| `3d541f56-58a3-4aa4-bd1f-059f47c9eeaf` | sum | `node-c8d9fc7a` | `node-7a1367dc` | 1 | COMPLETED | 0.001018 | True |
| `2744f145-a0da-437e-9321-afae450cbf41` | primes_up_to | `node-c8d9fc7a` | `node-7a1367dc` | 1 | COMPLETED | 0.002575 | True |
| `0a0ffc9a-e041-469e-96fd-7bb9d64853a8` | sum | `node-2e8a4d4d` | `node-7a1367dc` | 1 | COMPLETED | 0.001635 | True |
| `c8774d85-4ad8-4b2b-8ea8-9ed1d9227dab` | delay | `node-2e8a4d4d` | `node-7a1367dc` | 1 | COMPLETED | 0.602287 | True |
| `e63836e6-4b5d-4ad8-9e21-d378d4afce1c` | sum | `node-8ef377de` | `node-7a1367dc` | 1 | COMPLETED | 0.000865 | True |
| `d8c388d5-931a-4f31-9063-79d986d7f4a1` | bounded_compute | `node-8ef377de` | `node-7a1367dc` | 1 | COMPLETED | 0.01754 | True |
| `2e855083-ab20-40af-8712-d1e72e4831fa` | sum | `node-40d4703a` | `node-8ef377de` | 1 | COMPLETED | 0.002185 | True |
| `2de9a1fb-ac15-4bf0-aea9-80e7834b32d6` | primes_up_to | `node-40d4703a` | `node-8ef377de` | 1 | COMPLETED | 0.003786 | True |
| `de2f6a35-8752-44cf-9385-706d91ac6b7d` | sum | `node-38b78c9a` | `node-40d4703a` | 1 | COMPLETED | 0.001668 | True |
| `ae5f8cc3-5690-4ec1-87a7-fd9b1f0f7b68` | delay | `node-38b78c9a` | `node-40d4703a` | 1 | COMPLETED | 0.602407 | True |
| `3bba1260-7f80-4cbc-aa21-e2afdd593f09` | sum | `node-a41ac9c8` | `node-2e8a4d4d` | 1 | COMPLETED | 0.001831 | True |
| `2ef27e2b-db8a-4709-9b6a-35b84f891017` | bounded_compute | `node-a41ac9c8` | `node-2e8a4d4d` | 1 | COMPLETED | 0.038624 | True |
| `9f1b82bc-78ad-43b7-a13c-404c484f5f0d` | sum | `node-30de77e3` | `node-2e8a4d4d` | 1 | COMPLETED | 0.001111 | True |
| `14f765c3-0848-4041-80f2-7bd950ea5739` | primes_up_to | `node-30de77e3` | `node-38b78c9a` | 1 | COMPLETED | 0.00343 | True |
| `04399991-b531-4c33-b7d4-6d41fd9d5474` | sum | `node-ef8760a0` | `node-30de77e3` | 1 | COMPLETED | 0.002353 | True |
| `08848522-8721-4d8b-88dc-21b01c848423` | delay | `node-ef8760a0` | `node-30de77e3` | 1 | COMPLETED | 0.607978 | True |
| `dfd5f827-cd9b-4a39-8238-bd3355707e94` | sum | `node-c2b3d280` | `node-30de77e3` | 1 | COMPLETED | 0.00209 | True |
| `4607574c-7c3c-461c-b686-bdd0dc942aed` | bounded_compute | `node-c2b3d280` | `node-30de77e3` | 1 | COMPLETED | 0.017095 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-2e8a4d4d": 3,
    "node-30de77e3": 4,
    "node-38b78c9a": 1,
    "node-40d4703a": 2,
    "node-7a1367dc": 6,
    "node-8ef377de": 2,
    "node-c8d9fc7a": 2
  },
  "distinct_workers": 7,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-7a1367dc": 34.01,
    "node-c8d9fc7a": 37.5,
    "node-2e8a4d4d": 53.85,
    "node-8ef377de": 30.07,
    "node-40d4703a": 53.29,
    "node-38b78c9a": 49.65,
    "node-a41ac9c8": 26.32,
    "node-30de77e3": 48.39,
    "node-ef8760a0": 34.42,
    "node-c2b3d280": 26.28
  },
  "summary": "7 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target"
}
```

## Failure and Bootstrap Observations

```json
{
  "worker_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_process": {
      "process": "node-02-worker",
      "pid": 8600,
      "node_id": "node-c8d9fc7a",
      "during_task_id": "9694a242-b658-48cb-9782-7877a49b131d"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "9694a242-b658-48cb-9782-7877a49b131d",
        "assignment_history": [
          {
            "worker_id": "node-c8d9fc7a",
            "attempt": 1
          },
          {
            "worker_id": "node-8ef377de",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-8ef377de",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.002188,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-8ef377de",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.002188,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-2e8a4d4d",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001303,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-40d4703a",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002171,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-a41ac9c8",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.002276,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-ef8760a0",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002058,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-8ef377de",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001426,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-a41ac9c8",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002776,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-30de77e3",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002206,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 8600 while task 9694a242-b658-48cb-9782-7877a49b131d was executing; heartbeat inactive=True, reassignment/result=True"
  },
  "bootstrap_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_bootstrap": {
      "process": "node-01-bootstrap",
      "pid": 5048,
      "node_id": "node-7a1367dc"
    },
    "survivor_pings": [
      {
        "node_id": "node-2e8a4d4d",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-8ef377de",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-40d4703a",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-38b78c9a",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-a41ac9c8",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-30de77e3",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-ef8760a0",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-c2b3d280",
        "responses": 2,
        "expected_responses": 2
      }
    ],
    "survivor_ping_checks_passed": true,
    "late_joiner": {
      "node_id": "node-b7634e68",
      "udp_port": 58155,
      "dht_peer_count": 8,
      "task_id": "68fc6bdb-57b2-47fe-853e-9c4dac1f36d3",
      "assigned_worker": "node-38b78c9a",
      "attempt": 1,
      "status": "COMPLETED",
      "result": {
        "sum": 606
      },
      "remote_execution_verified": true,
      "assignment_history": [
        {
          "worker_id": "node-38b78c9a",
          "attempt": 1
        }
      ]
    },
    "summary": "Bootstrap PID 5048 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606}"
  }
}
```

## Dashboard Observations (Browser & Terminal)

```json
{
  "browser_dashboard": {
    "status": "PASS",
    "dashboard_url": "http://127.0.0.1:55176",
    "auth_rejected_anonymous_401": true,
    "state_status": 200,
    "cluster_nodes_seen": 11,
    "online_nodes_seen": 11,
    "eligible_workers_count": 9,
    "live_resources_ok": true,
    "endpoint_checks": {
      "/api/nodes": true,
      "/api/scheduler": true,
      "/api/metrics": true,
      "/api/security": true,
      "/api/events": true,
      "/api/config": true,
      "/api/system": true
    },
    "websocket_verified": true,
    "submitted_tasks": [
      {
        "task_id": "63d0a756-dd2d-4656-bf18-6241964f4e1d",
        "workload": "matrix_multiply",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-7a1367dc",
        "worker_id": "node-2e8a4d4d",
        "scheduler_reason": "Selected node-2e8a4d4d (CPU=31.37%, score=46.253)",
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "rows": 2,
          "columns": 2,
          "product": [
            [
              19,
              22
            ],
            [
              43,
              50
            ]
          ]
        },
        "valid": true
      },
      {
        "task_id": "6cfe45ac-7aa7-488d-b135-abdbddfd8f1c",
        "workload": "primes_up_to",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-7a1367dc",
        "worker_id": "node-2e8a4d4d",
        "scheduler_reason": "Selected node-2e8a4d4d (CPU=31.37%, score=46.51)",
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "limit": 100,
          "count": 25,
          "primes": [
            2,
            3,
            5,
            7,
            11,
            13,
            17,
            19,
            23,
            29,
            31,
            37,
            41,
            43,
            47,
            53,
            59,
            61,
            67,
            71,
            73,
            79,
            83,
            89,
            97
          ]
        },
        "valid": true
      },
      {
        "task_id": "c394bfb9-a5ad-44b4-96b3-c4d20b750bf6",
        "workload": "fibonacci",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-7a1367dc",
        "worker_id": "node-2e8a4d4d",
        "scheduler_reason": "Selected node-2e8a4d4d (CPU=31.37%, score=46.768)",
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "n": 20,
          "fibonacci": 6765,
          "digits": 4
        },
        "valid": true
      },
      {
        "task_id": "55cc7b07-4147-4d5c-8656-504f4ccff8ea",
        "workload": "data_processing",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-7a1367dc",
        "worker_id": "node-2e8a4d4d",
        "scheduler_reason": "Selected node-2e8a4d4d (CPU=31.37%, score=47.027)",
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "operation": "summary",
          "count": 4,
          "min": 10,
          "max": 40,
          "sum": 100,
          "mean": 25.0,
          "stddev": 11.18034
        },
        "valid": true
      },
      {
        "task_id": "0be7a98b-e5a3-4d17-83c7-b7979c902302",
        "workload": "bounded_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-7a1367dc",
        "worker_id": "node-2e8a4d4d",
        "scheduler_reason": "Selected node-2e8a4d4d (CPU=31.37%, score=47.283)",
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "start": 0,
          "end": 100000,
          "sum_of_squares_plus_n": 333343333400000
        },
        "valid": true
      },
      {
        "task_id": "d448f1c4-781f-457e-bef8-ca6386bdda3e",
        "workload": "batch_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-7a1367dc",
        "worker_id": "node-8ef377de",
        "scheduler_reason": "Selected node-8ef377de (CPU=38.56%, score=54.573)",
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "operation": "square",
          "count": 4,
          "results": [
            4,
            9,
            16,
            25
          ]
        },
        "valid": true
      },
      {
        "task_id": "655384e0-2957-4678-80e5-eae3938c63fb",
        "workload": "factorial",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-7a1367dc",
        "worker_id": "node-c8d9fc7a",
        "scheduler_reason": "Preferred worker node-c8d9fc7a",
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "factorial": 3628800
        },
        "valid": true
      }
    ],
    "distinct_remote_workers": [
      "node-2e8a4d4d",
      "node-8ef377de",
      "node-c8d9fc7a"
    ],
    "summary": "Browser Control Center at http://127.0.0.1:55176: auth 401/200 OK, WebSocket OK, 11 cluster nodes visible, 7/7 submitted tasks completed remotely across 3 distinct workers"
  },
  "terminal_dashboard": {
    "status": "NOT TESTED",
    "nodes": [
      {
        "node_id": "node-7a1367dc",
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
        "expected_node_id": "node-7a1367dc",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-c8d9fc7a",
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
        "expected_node_id": "node-c8d9fc7a",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-2e8a4d4d",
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
        "expected_node_id": "node-2e8a4d4d",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-8ef377de",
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
        "expected_node_id": "node-8ef377de",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-40d4703a",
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
        "expected_node_id": "node-40d4703a",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-38b78c9a",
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
        "expected_node_id": "node-38b78c9a",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-a41ac9c8",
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
        "expected_node_id": "node-a41ac9c8",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-30de77e3",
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
        "expected_node_id": "node-30de77e3",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-ef8760a0",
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
        "expected_node_id": "node-ef8760a0",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-c2b3d280",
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
        "expected_node_id": "node-c2b3d280",
        "identity_matches": true,
        "captured_snapshot_count": 1
      }
    ],
    "mode": "non-interactive subprocess log capture",
    "dynamic_refresh_verified": false,
    "summary": "Redirected subprocess stdout emits 1 startup snapshot (10/10 startup identities); live interactive TTY refresh is verified separately."
  }
}
```

## Errors and Warnings

- WARNING: Task retries may execute a function more than once; exactly-once execution is not claimed.
- WARNING: Terminal dashboard live refresh is NOT TESTED under redirected subprocess stdout (intentionally emits 1 startup snapshot).

## Repeat Command

```powershell
python scripts/dev/verify_10_node_cluster.py
```

The verifier records process logs and stops only child processes it started. Retries can repeat a task; exactly-once execution is not claimed.
