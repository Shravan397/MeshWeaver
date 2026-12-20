# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T22:59:31.389201+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **PASS**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 351 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 7 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Dashboard | PASS | Browser Control Center at http://127.0.0.1:50171: auth 401/200 OK, WebSocket OK, 11 cluster nodes visible, 10 with live resources, 7/7 submitted tasks completed remotely across 4 distinct workers; weighted-score checks 7/7, WebSocket task completion True |
| Terminal Dashboard | NOT TESTED | Redirected subprocess stdout emits 1 startup snapshot (10/10 startup identities); live interactive TTY refresh remains untested. |
| Worker Failure | PASS | Terminated PID 6224 while task 16dbab74-71be-427f-8027-fe3a7ad98e06 was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | PASS | Bootstrap PID 37080 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606} |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 37080 | 57787 | 50170 | `node-cee653fe` |
| node-02-worker | 28432 | 57788 | 57855 | `node-bcc0adad` |
| node-03-worker | 24344 | 57789 | 62577 | `node-d715bdb0` |
| node-04-worker | 33008 | 57790 | 63242 | `node-ede43495` |
| node-05-worker | 3140 | 57791 | 63246 | `node-f13464e8` |
| node-06-worker | 34932 | 57792 | 63249 | `node-4b297647` |
| node-07-worker | 6224 | 57793 | 63256 | `node-32cb818b` |
| node-08-worker | 28184 | 57794 | 63259 | `node-6296b9c0` |
| node-09-worker | 31308 | 57795 | 63266 | `node-eb5eb9d0` |
| node-10-worker | 35284 | 57796 | 63275 | `node-af39ead5` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-cee653fe` | 9 | 3/3 | PASS |
| `node-bcc0adad` | 9 | 3/3 | PASS |
| `node-d715bdb0` | 9 | 3/3 | PASS |
| `node-ede43495` | 9 | 3/3 | PASS |
| `node-f13464e8` | 9 | 3/3 | PASS |
| `node-4b297647` | 9 | 3/3 | PASS |
| `node-32cb818b` | 9 | 3/3 | PASS |
| `node-6296b9c0` | 9 | 3/3 | PASS |
| `node-eb5eb9d0` | 9 | 3/3 | PASS |
| `node-af39ead5` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `8aaf7b31-878e-480d-964d-f188f343f391` | sum | `node-cee653fe` | `node-bcc0adad` | 1 | COMPLETED | 0.001104 | True |
| `a336e3b7-7b7d-4566-b881-0e9940ca247b` | bounded_compute | `node-cee653fe` | `node-bcc0adad` | 1 | COMPLETED | 0.011816 | True |
| `66d4770e-f3ca-4233-9ef9-1c4c152e6078` | sum | `node-bcc0adad` | `node-ede43495` | 1 | COMPLETED | 0.001559 | True |
| `8d0f352f-f135-442b-ad39-676fb5704ca8` | primes_up_to | `node-bcc0adad` | `node-ede43495` | 1 | COMPLETED | 0.002128 | True |
| `f059b918-7e26-4c1d-9b1b-21134a6e70aa` | sum | `node-d715bdb0` | `node-f13464e8` | 1 | COMPLETED | 0.000718 | True |
| `9b2be091-00b1-421d-b096-bf5be1b949bc` | delay | `node-d715bdb0` | `node-f13464e8` | 1 | COMPLETED | 0.625638 | True |
| `e9cf55cb-db84-4727-bd2d-ca84008f0a2b` | sum | `node-ede43495` | `node-d715bdb0` | 1 | COMPLETED | 0.000689 | True |
| `8c525852-8308-4f5e-860d-9c9d3e993ef6` | bounded_compute | `node-ede43495` | `node-d715bdb0` | 1 | COMPLETED | 0.013541 | True |
| `4a02b77c-9bf0-4351-82c1-a00ad798ca1f` | sum | `node-f13464e8` | `node-6296b9c0` | 1 | COMPLETED | 0.000677 | True |
| `d29fa092-2373-464a-b437-1a46afc9bf2b` | primes_up_to | `node-f13464e8` | `node-6296b9c0` | 1 | COMPLETED | 0.002198 | True |
| `d2a485e2-c678-4aef-a880-f7c0f0575b9c` | sum | `node-4b297647` | `node-6296b9c0` | 1 | COMPLETED | 0.001465 | True |
| `e842cbcf-ea66-4d37-bffa-f539003f0082` | delay | `node-4b297647` | `node-6296b9c0` | 1 | COMPLETED | 0.602056 | True |
| `7afdd016-5a8b-45c2-a225-0d67d241db53` | sum | `node-32cb818b` | `node-eb5eb9d0` | 1 | COMPLETED | 0.000778 | True |
| `3421ddec-13da-42c3-96c0-3820cfc21807` | bounded_compute | `node-32cb818b` | `node-eb5eb9d0` | 1 | COMPLETED | 0.010744 | True |
| `815b04af-de44-4bdc-9510-27a071c5143f` | sum | `node-6296b9c0` | `node-cee653fe` | 1 | COMPLETED | 0.000617 | True |
| `ca6903c0-9d40-4593-9e4d-e2a061e797f1` | primes_up_to | `node-6296b9c0` | `node-cee653fe` | 1 | COMPLETED | 0.004385 | True |
| `94b5058b-6ffb-4f7c-8476-104f9c105ff6` | sum | `node-eb5eb9d0` | `node-cee653fe` | 1 | COMPLETED | 0.002277 | True |
| `f41d84cd-5a48-47f3-ae8a-b4e25a078b01` | delay | `node-eb5eb9d0` | `node-cee653fe` | 1 | COMPLETED | 0.602874 | True |
| `d3cd60dd-f4ac-4442-9395-35aeba953050` | sum | `node-af39ead5` | `node-cee653fe` | 1 | COMPLETED | 0.002128 | True |
| `7a47824a-e513-4a8a-82da-6db5201c9caf` | bounded_compute | `node-af39ead5` | `node-6296b9c0` | 1 | COMPLETED | 0.040139 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-6296b9c0": 5,
    "node-bcc0adad": 2,
    "node-cee653fe": 5,
    "node-d715bdb0": 2,
    "node-eb5eb9d0": 2,
    "node-ede43495": 2,
    "node-f13464e8": 2
  },
  "distinct_workers": 7,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-cee653fe": 33.99,
    "node-bcc0adad": 35.71,
    "node-d715bdb0": 26.32,
    "node-ede43495": 27.22,
    "node-f13464e8": 26.32,
    "node-4b297647": 25.64,
    "node-32cb818b": 20.65,
    "node-6296b9c0": 26.88,
    "node-eb5eb9d0": 29.11,
    "node-af39ead5": 18.71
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
      "process": "node-07-worker",
      "pid": 6224,
      "node_id": "node-32cb818b",
      "during_task_id": "16dbab74-71be-427f-8027-fe3a7ad98e06"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "16dbab74-71be-427f-8027-fe3a7ad98e06",
        "assignment_history": [
          {
            "worker_id": "node-32cb818b",
            "attempt": 1
          },
          {
            "worker_id": "node-eb5eb9d0",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-eb5eb9d0",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.002162,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-eb5eb9d0",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.002162,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-ede43495",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.002856,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-cee653fe",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.00203,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-cee653fe",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.003026,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-eb5eb9d0",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002013,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-af39ead5",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002052,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-eb5eb9d0",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002172,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-ede43495",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.030385,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 6224 while task 16dbab74-71be-427f-8027-fe3a7ad98e06 was executing; heartbeat inactive=True, reassignment/result=True"
  },
  "bootstrap_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_bootstrap": {
      "process": "node-01-bootstrap",
      "pid": 37080,
      "node_id": "node-cee653fe"
    },
    "survivor_pings": [
      {
        "node_id": "node-bcc0adad",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-d715bdb0",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-ede43495",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-f13464e8",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-4b297647",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-6296b9c0",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-eb5eb9d0",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-af39ead5",
        "responses": 2,
        "expected_responses": 2
      }
    ],
    "survivor_ping_checks_passed": true,
    "late_joiner": {
      "node_id": "node-35f111ee",
      "udp_port": 57798,
      "dht_peer_count": 8,
      "task_id": "bde632ed-b367-4e32-9087-288e553b1027",
      "assigned_worker": "node-4b297647",
      "attempt": 1,
      "status": "COMPLETED",
      "result": {
        "sum": 606
      },
      "remote_execution_verified": true,
      "assignment_history": [
        {
          "worker_id": "node-4b297647",
          "attempt": 1
        }
      ]
    },
    "summary": "Bootstrap PID 37080 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606}"
  }
}
```

## Dashboard Observations (Browser & Terminal)

```json
{
  "browser_dashboard": {
    "status": "PASS",
    "dashboard_url": "http://127.0.0.1:50171",
    "auth_rejected_anonymous_401": true,
    "state_status": 200,
    "cluster_nodes_seen": 11,
    "online_nodes_seen": 11,
    "displayed_nodes_with_live_resources": 10,
    "eligible_workers_count": 9,
    "weighted_scheduling_verified": true,
    "weighted_selection_checks": [
      {
        "task_id": "a56643ee-4a79-4f2d-8bcb-eb638a431cef",
        "selected_worker_id": "node-6296b9c0",
        "selected_score": 92.279,
        "minimum_eligible_score": 92.279,
        "eligible_score_count": 9,
        "selected_worker_resources": {
          "cpu_percent": 58.33,
          "ram_percent": 94.71,
          "ram_total_mb": 16068.7,
          "ram_available_mb": 849.73,
          "active_tasks": 0,
          "local_assigned_tasks": 0,
          "freshness_age_seconds": 4.95
        },
        "selected_score_components": {
          "cpu_load_component": 58.33,
          "memory_pressure_component": 14.206,
          "memory_availability_component": 14.207,
          "queue_load_component": 0.0
        },
        "valid": true
      },
      {
        "task_id": "0005f191-7614-44ab-9d23-b0b8493cf2cf",
        "selected_worker_id": "node-bcc0adad",
        "selected_score": 83.547,
        "minimum_eligible_score": 83.547,
        "eligible_score_count": 9,
        "selected_worker_resources": {
          "cpu_percent": 51.92,
          "ram_percent": 94.44,
          "ram_total_mb": 16068.7,
          "ram_available_mb": 893.89,
          "active_tasks": 0,
          "local_assigned_tasks": 0,
          "freshness_age_seconds": 4.35
        },
        "selected_score_components": {
          "cpu_load_component": 51.92,
          "memory_pressure_component": 14.166,
          "memory_availability_component": 14.166,
          "queue_load_component": 0.0
        },
        "valid": true
      },
      {
        "task_id": "616c6953-fe46-43c8-be4d-a66ea3b01aac",
        "selected_worker_id": "node-bcc0adad",
        "selected_score": 83.846,
        "minimum_eligible_score": 83.846,
        "eligible_score_count": 9,
        "selected_worker_resources": {
          "cpu_percent": 51.92,
          "ram_percent": 94.44,
          "ram_total_mb": 16068.7,
          "ram_available_mb": 893.89,
          "active_tasks": 0,
          "local_assigned_tasks": 0,
          "freshness_age_seconds": 4.95
        },
        "selected_score_components": {
          "cpu_load_component": 51.92,
          "memory_pressure_component": 14.166,
          "memory_availability_component": 14.166,
          "queue_load_component": 0.0
        },
        "valid": true
      },
      {
        "task_id": "4fd85fd1-0bf0-4337-8cce-c5e27c54fbd9",
        "selected_worker_id": "node-32cb818b",
        "selected_score": 66.678,
        "minimum_eligible_score": 66.678,
        "eligible_score_count": 9,
        "selected_worker_resources": {
          "cpu_percent": 37.01,
          "ram_percent": 93.35,
          "ram_total_mb": 16068.7,
          "ram_available_mb": 1068.54,
          "active_tasks": 0,
          "local_assigned_tasks": 0,
          "freshness_age_seconds": 0.7
        },
        "selected_score_components": {
          "cpu_load_component": 37.01,
          "memory_pressure_component": 14.002,
          "memory_availability_component": 14.003,
          "queue_load_component": 0.0
        },
        "valid": true
      },
      {
        "task_id": "5f736f87-7c7b-466b-9b67-2c0cbd44ef18",
        "selected_worker_id": "node-32cb818b",
        "selected_score": 66.935,
        "minimum_eligible_score": 66.935,
        "eligible_score_count": 9,
        "selected_worker_resources": {
          "cpu_percent": 37.01,
          "ram_percent": 93.35,
          "ram_total_mb": 16068.7,
          "ram_available_mb": 1068.54,
          "active_tasks": 0,
          "local_assigned_tasks": 0,
          "freshness_age_seconds": 1.21
        },
        "selected_score_components": {
          "cpu_load_component": 37.01,
          "memory_pressure_component": 14.002,
          "memory_availability_component": 14.003,
          "queue_load_component": 0.0
        },
        "valid": true
      },
      {
        "task_id": "13e1e1ab-003a-4f95-92a6-df8318dc7020",
        "selected_worker_id": "node-32cb818b",
        "selected_score": 67.188,
        "minimum_eligible_score": 67.188,
        "eligible_score_count": 9,
        "selected_worker_resources": {
          "cpu_percent": 37.01,
          "ram_percent": 93.35,
          "ram_total_mb": 16068.7,
          "ram_available_mb": 1068.54,
          "active_tasks": 0,
          "local_assigned_tasks": 0,
          "freshness_age_seconds": 1.72
        },
        "selected_score_components": {
          "cpu_load_component": 37.01,
          "memory_pressure_component": 14.002,
          "memory_availability_component": 14.003,
          "queue_load_component": 0.0
        },
        "valid": true
      },
      {
        "task_id": "ee45d5b3-86df-4c69-9a58-bb2711fcbaf0",
        "selected_worker_id": "node-d715bdb0",
        "selected_score": 95.884,
        "minimum_eligible_score": 95.884,
        "eligible_score_count": 1,
        "selected_worker_resources": {
          "cpu_percent": 64.1,
          "ram_percent": 93.24,
          "ram_total_mb": 16068.7,
          "ram_available_mb": 1086.52,
          "active_tasks": 0,
          "local_assigned_tasks": 0,
          "freshness_age_seconds": 1.63
        },
        "selected_score_components": {
          "cpu_load_component": 64.1,
          "memory_pressure_component": 13.986,
          "memory_availability_component": 13.986,
          "queue_load_component": 0.0
        },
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
      "0005f191-7614-44ab-9d23-b0b8493cf2cf",
      "13e1e1ab-003a-4f95-92a6-df8318dc7020",
      "4fd85fd1-0bf0-4337-8cce-c5e27c54fbd9",
      "5f736f87-7c7b-466b-9b67-2c0cbd44ef18",
      "616c6953-fe46-43c8-be4d-a66ea3b01aac",
      "8aaf7b31-878e-480d-964d-f188f343f391",
      "a336e3b7-7b7d-4566-b881-0e9940ca247b",
      "a56643ee-4a79-4f2d-8bcb-eb638a431cef",
      "ee45d5b3-86df-4c69-9a58-bb2711fcbaf0"
    ],
    "submitted_tasks": [
      {
        "task_id": "a56643ee-4a79-4f2d-8bcb-eb638a431cef",
        "workload": "matrix_multiply",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-cee653fe",
        "worker_id": "node-6296b9c0",
        "scheduler_reason": "Selected node-6296b9c0 (CPU=58.33%, score=92.279)",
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
        "task_id": "0005f191-7614-44ab-9d23-b0b8493cf2cf",
        "workload": "primes_up_to",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-cee653fe",
        "worker_id": "node-bcc0adad",
        "scheduler_reason": "Selected node-bcc0adad (CPU=51.92%, score=83.547)",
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
        "task_id": "616c6953-fe46-43c8-be4d-a66ea3b01aac",
        "workload": "fibonacci",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-cee653fe",
        "worker_id": "node-bcc0adad",
        "scheduler_reason": "Selected node-bcc0adad (CPU=51.92%, score=83.846)",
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
        "task_id": "4fd85fd1-0bf0-4337-8cce-c5e27c54fbd9",
        "workload": "data_processing",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-cee653fe",
        "worker_id": "node-32cb818b",
        "scheduler_reason": "Selected node-32cb818b (CPU=37.01%, score=66.678)",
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
        "task_id": "5f736f87-7c7b-466b-9b67-2c0cbd44ef18",
        "workload": "bounded_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-cee653fe",
        "worker_id": "node-32cb818b",
        "scheduler_reason": "Selected node-32cb818b (CPU=37.01%, score=66.935)",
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
        "task_id": "13e1e1ab-003a-4f95-92a6-df8318dc7020",
        "workload": "batch_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-cee653fe",
        "worker_id": "node-32cb818b",
        "scheduler_reason": "Selected node-32cb818b (CPU=37.01%, score=67.188)",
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
        "task_id": "ee45d5b3-86df-4c69-9a58-bb2711fcbaf0",
        "workload": "factorial",
        "post_status": 201,
        "status": "COMPLETED",
        "submitting_node": "node-cee653fe",
        "worker_id": "node-d715bdb0",
        "scheduler_reason": "Preferred worker node-d715bdb0",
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
      "node-32cb818b",
      "node-6296b9c0",
      "node-bcc0adad",
      "node-d715bdb0"
    ],
    "summary": "Browser Control Center at http://127.0.0.1:50171: auth 401/200 OK, WebSocket OK, 11 cluster nodes visible, 10 with live resources, 7/7 submitted tasks completed remotely across 4 distinct workers; weighted-score checks 7/7, WebSocket task completion True"
  },
  "terminal_dashboard": {
    "status": "NOT TESTED",
    "nodes": [
      {
        "node_id": "node-cee653fe",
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
        "expected_node_id": "node-cee653fe",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-bcc0adad",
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
        "expected_node_id": "node-bcc0adad",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-d715bdb0",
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
        "expected_node_id": "node-d715bdb0",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-ede43495",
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
        "expected_node_id": "node-ede43495",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-f13464e8",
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
        "expected_node_id": "node-f13464e8",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-4b297647",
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
        "expected_node_id": "node-4b297647",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-32cb818b",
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
        "expected_node_id": "node-32cb818b",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-6296b9c0",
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
        "expected_node_id": "node-6296b9c0",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-eb5eb9d0",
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
        "expected_node_id": "node-eb5eb9d0",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-af39ead5",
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
        "expected_node_id": "node-af39ead5",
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
