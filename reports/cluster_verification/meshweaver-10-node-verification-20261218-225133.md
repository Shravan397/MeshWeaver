# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T22:49:42.704690+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **PASS**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 370 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 6 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Dashboard | PASS | Browser Control Center at http://127.0.0.1:60211: auth 401/200 OK, WebSocket OK, 11 cluster nodes visible, 10 with live resources, 7/7 submitted tasks completed remotely across 3 distinct workers; weighted-score checks 7/7, WebSocket task completion True |
| Terminal Dashboard | NOT TESTED | Redirected subprocess stdout emits 1 startup snapshot (10/10 startup identities); live interactive TTY refresh remains untested. |
| Worker Failure | PASS | Terminated PID 19592 while task 294d8c57-920a-46fb-a806-90d615a6e511 was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | PASS | Bootstrap PID 15700 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606} |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 15700 | 59511 | 60210 | `node-72888023` |
| node-02-worker | 11804 | 59512 | 60214 | `node-325fe373` |
| node-03-worker | 31576 | 59513 | 60217 | `node-f4894df5` |
| node-04-worker | 4012 | 59514 | 60228 | `node-12b98718` |
| node-05-worker | 19592 | 59515 | 60233 | `node-0bb08f15` |
| node-06-worker | 4836 | 59516 | 60238 | `node-58394291` |
| node-07-worker | 6824 | 59517 | 60245 | `node-a571f0c1` |
| node-08-worker | 18828 | 59518 | 60252 | `node-1b22d437` |
| node-09-worker | 13884 | 59519 | 60257 | `node-91491d33` |
| node-10-worker | 6224 | 59520 | 60261 | `node-164acadc` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-72888023` | 9 | 3/3 | PASS |
| `node-325fe373` | 9 | 3/3 | PASS |
| `node-f4894df5` | 9 | 3/3 | PASS |
| `node-12b98718` | 9 | 3/3 | PASS |
| `node-0bb08f15` | 9 | 3/3 | PASS |
| `node-58394291` | 9 | 3/3 | PASS |
| `node-a571f0c1` | 9 | 3/3 | PASS |
| `node-1b22d437` | 9 | 3/3 | PASS |
| `node-91491d33` | 9 | 3/3 | PASS |
| `node-164acadc` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `de09a98e-a235-4367-ad7d-7840d0e78776` | sum | `node-72888023` | `node-f4894df5` | 1 | COMPLETED | 0.001115 | True |
| `f9699ab1-5f9a-4064-8806-59b912426e70` | bounded_compute | `node-72888023` | `node-f4894df5` | 1 | COMPLETED | 0.036024 | True |
| `aa164450-3f98-46b9-8913-017c16cc5788` | sum | `node-325fe373` | `node-72888023` | 1 | COMPLETED | 0.002287 | True |
| `fc75bff8-fa82-4360-a54e-d48bc8b740c5` | primes_up_to | `node-325fe373` | `node-72888023` | 1 | COMPLETED | 0.004931 | True |
| `3e665ce1-9581-461d-8007-517974974712` | sum | `node-f4894df5` | `node-72888023` | 1 | COMPLETED | 0.001356 | True |
| `dbee470a-6dd2-4934-8582-df9a9aa84bdb` | delay | `node-f4894df5` | `node-72888023` | 1 | COMPLETED | 0.602738 | True |
| `cb748dcf-fb5d-4310-9cc8-f5bfbfc35ce6` | sum | `node-12b98718` | `node-325fe373` | 1 | COMPLETED | 0.001918 | True |
| `e9cfcd73-ae48-4224-9d27-1e1e9dd85b8e` | bounded_compute | `node-12b98718` | `node-325fe373` | 1 | COMPLETED | 0.042798 | True |
| `72dc1310-1ceb-4b78-837d-010c67807ea3` | sum | `node-0bb08f15` | `node-325fe373` | 1 | COMPLETED | 0.002596 | True |
| `271d3a24-e6d8-4c7d-a8ea-8ee46c7d20d9` | primes_up_to | `node-0bb08f15` | `node-58394291` | 1 | COMPLETED | 0.004519 | True |
| `119c8ef4-abcf-4e89-9e07-3fc75bcc0d74` | sum | `node-58394291` | `node-325fe373` | 1 | COMPLETED | 0.000996 | True |
| `09ce5a9d-4b1a-4859-b98b-769f8c81964a` | delay | `node-58394291` | `node-a571f0c1` | 1 | COMPLETED | 0.601444 | True |
| `c7a90c39-62be-4099-99c3-15c6d2536c6f` | sum | `node-a571f0c1` | `node-91491d33` | 1 | COMPLETED | 0.000832 | True |
| `4750c54c-7fb5-4aa2-975b-b50efe9611d2` | bounded_compute | `node-a571f0c1` | `node-91491d33` | 1 | COMPLETED | 0.044392 | True |
| `d0e60a3d-d7d3-4403-9a61-78628c10ebe0` | sum | `node-1b22d437` | `node-91491d33` | 1 | COMPLETED | 0.010167 | True |
| `c5402b9d-8a55-40a9-99a9-8edea3d5f4e7` | primes_up_to | `node-1b22d437` | `node-91491d33` | 1 | COMPLETED | 0.001608 | True |
| `974b44be-b99f-4904-9b13-c14aaffdbf1c` | sum | `node-91491d33` | `node-58394291` | 1 | COMPLETED | 0.00085 | True |
| `b93c3ab0-642f-4a6a-85a3-e9829be6afb8` | delay | `node-91491d33` | `node-58394291` | 1 | COMPLETED | 0.601477 | True |
| `d33e3991-6948-4e0f-ba76-3d9bc3dac02c` | sum | `node-164acadc` | `node-a571f0c1` | 1 | COMPLETED | 0.001384 | True |
| `ae0c9f43-3037-4598-a55f-5d459ab12acb` | bounded_compute | `node-164acadc` | `node-a571f0c1` | 1 | COMPLETED | 0.016161 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-325fe373": 4,
    "node-58394291": 3,
    "node-72888023": 4,
    "node-91491d33": 4,
    "node-a571f0c1": 3,
    "node-f4894df5": 2
  },
  "distinct_workers": 6,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-72888023": 87.82,
    "node-325fe373": 85.9,
    "node-f4894df5": 88.82,
    "node-12b98718": 66.03,
    "node-0bb08f15": 70.78,
    "node-58394291": 74.68,
    "node-a571f0c1": 84.62,
    "node-1b22d437": 87.82,
    "node-91491d33": 71.15,
    "node-164acadc": 59.62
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
      "process": "node-05-worker",
      "pid": 19592,
      "node_id": "node-0bb08f15",
      "during_task_id": "294d8c57-920a-46fb-a806-90d615a6e511"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "294d8c57-920a-46fb-a806-90d615a6e511",
        "assignment_history": [
          {
            "worker_id": "node-0bb08f15",
            "attempt": 1
          },
          {
            "worker_id": "node-a571f0c1",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-a571f0c1",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.001536,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-a571f0c1",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.001536,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-325fe373",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.001897,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-f4894df5",
        "status": "COMPLETED",
        "attempt": 3,
        "execution_duration_seconds": 10.002187,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-a571f0c1",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001448,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-1b22d437",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.00194,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-12b98718",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001015,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-72888023",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001269,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-1b22d437",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.003559,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 19592 while task 294d8c57-920a-46fb-a806-90d615a6e511 was executing; heartbeat inactive=True, reassignment/result=True"
  },
  "bootstrap_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_bootstrap": {
      "process": "node-01-bootstrap",
      "pid": 15700,
      "node_id": "node-72888023"
    },
    "survivor_pings": [
      {
        "node_id": "node-325fe373",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-f4894df5",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-12b98718",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-58394291",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-a571f0c1",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-1b22d437",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-91491d33",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-164acadc",
        "responses": 2,
        "expected_responses": 2
      }
    ],
    "survivor_ping_checks_passed": true,
    "late_joiner": {
      "node_id": "node-3f222731",
      "udp_port": 59522,
      "dht_peer_count": 8,
      "task_id": "968fe072-8ae5-421b-aaaf-054a54a6bae7",
      "assigned_worker": "node-f4894df5",
      "attempt": 1,
      "status": "COMPLETED",
      "result": {
        "sum": 606
      },
      "remote_execution_verified": true,
      "assignment_history": [
        {
          "worker_id": "node-f4894df5",
          "attempt": 1
        }
      ]
    },
    "summary": "Bootstrap PID 15700 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606}"
  }
}
```

## Dashboard Observations (Browser & Terminal)

```json
{
  "browser_dashboard": {
    "status": "PASS",
    "dashboard_url": "http://127.0.0.1:60211",
    "auth_rejected_anonymous_401": true,
    "state_status": 200,
    "cluster_nodes_seen": 11,
    "online_nodes_seen": 11,
    "displayed_nodes_with_live_resources": 10,
    "eligible_workers_count": 9,
    "weighted_scheduling_verified": true,
    "weighted_selection_checks": [
      {
        "task_id": "b42da29b-797f-4b04-95e8-3ea5b35b4c1d",
        "selected_worker_id": "node-0bb08f15",
        "selected_score": 44.383,
        "minimum_eligible_score": 44.383,
        "eligible_score_count": 9,
        "valid": true
      },
      {
        "task_id": "fca795d2-307f-4e65-93eb-118427d9e6c6",
        "selected_worker_id": "node-0bb08f15",
        "selected_score": 44.642,
        "minimum_eligible_score": 44.642,
        "eligible_score_count": 9,
        "valid": true
      },
      {
        "task_id": "5136d3f1-ec16-4e29-aaf6-ae67fd2af90b",
        "selected_worker_id": "node-0bb08f15",
        "selected_score": 44.9,
        "minimum_eligible_score": 44.9,
        "eligible_score_count": 9,
        "valid": true
      },
      {
        "task_id": "8eeb93bb-8923-4dca-86fa-f77f022c37ed",
        "selected_worker_id": "node-0bb08f15",
        "selected_score": 45.155,
        "minimum_eligible_score": 45.155,
        "eligible_score_count": 9,
        "valid": true
      },
      {
        "task_id": "7f76d36d-e2d9-4e11-8970-4e6c1eb9d952",
        "selected_worker_id": "node-91491d33",
        "selected_score": 45.67,
        "minimum_eligible_score": 45.67,
        "eligible_score_count": 9,
        "valid": true
      },
      {
        "task_id": "a003455c-d844-439a-a39a-1716b9de3ab3",
        "selected_worker_id": "node-91491d33",
        "selected_score": 45.931,
        "minimum_eligible_score": 45.931,
        "eligible_score_count": 9,
        "valid": true
      },
      {
        "task_id": "f9ddfc79-e553-4e62-ac3e-e713a2d94bec",
        "selected_worker_id": "node-325fe373",
        "selected_score": 54.92,
        "minimum_eligible_score": 54.92,
        "eligible_score_count": 1,
        "valid": true
      }
    ],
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
    "websocket_task_completion_verified": true,
    "websocket_completed_task_ids": [
      "5136d3f1-ec16-4e29-aaf6-ae67fd2af90b",
      "7f76d36d-e2d9-4e11-8970-4e6c1eb9d952",
      "8eeb93bb-8923-4dca-86fa-f77f022c37ed",
      "a003455c-d844-439a-a39a-1716b9de3ab3",
      "b42da29b-797f-4b04-95e8-3ea5b35b4c1d",
      "de09a98e-a235-4367-ad7d-7840d0e78776",
      "f9699ab1-5f9a-4064-8806-59b912426e70",
      "f9ddfc79-e553-4e62-ac3e-e713a2d94bec",
      "fca795d2-307f-4e65-93eb-118427d9e6c6"
    ],
    "submitted_tasks": [
      {
        "task_id": "b42da29b-797f-4b04-95e8-3ea5b35b4c1d",
        "workload": "matrix_multiply",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-72888023",
        "worker_id": "node-0bb08f15",
        "scheduler_reason": "Selected node-0bb08f15 (CPU=14.29%, score=44.383)",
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
        "task_id": "fca795d2-307f-4e65-93eb-118427d9e6c6",
        "workload": "primes_up_to",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-72888023",
        "worker_id": "node-0bb08f15",
        "scheduler_reason": "Selected node-0bb08f15 (CPU=14.29%, score=44.642)",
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
        "task_id": "5136d3f1-ec16-4e29-aaf6-ae67fd2af90b",
        "workload": "fibonacci",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-72888023",
        "worker_id": "node-0bb08f15",
        "scheduler_reason": "Selected node-0bb08f15 (CPU=14.29%, score=44.9)",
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
        "task_id": "8eeb93bb-8923-4dca-86fa-f77f022c37ed",
        "workload": "data_processing",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-72888023",
        "worker_id": "node-0bb08f15",
        "scheduler_reason": "Selected node-0bb08f15 (CPU=14.29%, score=45.155)",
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
        "task_id": "7f76d36d-e2d9-4e11-8970-4e6c1eb9d952",
        "workload": "bounded_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-72888023",
        "worker_id": "node-91491d33",
        "scheduler_reason": "Selected node-91491d33 (CPU=14.29%, score=45.67)",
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
        "task_id": "a003455c-d844-439a-a39a-1716b9de3ab3",
        "workload": "batch_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-72888023",
        "worker_id": "node-91491d33",
        "scheduler_reason": "Selected node-91491d33 (CPU=14.29%, score=45.931)",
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
        "task_id": "f9ddfc79-e553-4e62-ac3e-e713a2d94bec",
        "workload": "factorial",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-72888023",
        "worker_id": "node-325fe373",
        "scheduler_reason": "Preferred worker node-325fe373",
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
      "node-0bb08f15",
      "node-325fe373",
      "node-91491d33"
    ],
    "summary": "Browser Control Center at http://127.0.0.1:60211: auth 401/200 OK, WebSocket OK, 11 cluster nodes visible, 10 with live resources, 7/7 submitted tasks completed remotely across 3 distinct workers; weighted-score checks 7/7, WebSocket task completion True"
  },
  "terminal_dashboard": {
    "status": "NOT TESTED",
    "nodes": [
      {
        "node_id": "node-72888023",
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
        "expected_node_id": "node-72888023",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-325fe373",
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
        "expected_node_id": "node-325fe373",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-f4894df5",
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
        "expected_node_id": "node-f4894df5",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-12b98718",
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
        "expected_node_id": "node-12b98718",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-0bb08f15",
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
        "expected_node_id": "node-0bb08f15",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-58394291",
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
        "expected_node_id": "node-58394291",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-a571f0c1",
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
        "expected_node_id": "node-a571f0c1",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-1b22d437",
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
        "expected_node_id": "node-1b22d437",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-91491d33",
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
        "expected_node_id": "node-91491d33",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-164acadc",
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
        "expected_node_id": "node-164acadc",
        "identity_matches": true,
        "captured_snapshot_count": 1
      }
    ],
    "mode": "non-interactive subprocess log capture",
    "dynamic_refresh_verified": false,
    "summary": "Redirected subprocess stdout emits 1 startup snapshot (10/10 startup identities); live interactive TTY refresh remains untested."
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
