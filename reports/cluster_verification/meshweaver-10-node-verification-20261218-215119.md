# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T21:49:44.117135+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **FAIL**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 325 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 7 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Dashboard | FAIL | Browser Control Center at http://127.0.0.1:50602: auth 401/200 OK, WebSocket OK, 0 cluster nodes visible, 0/6 submitted tasks completed remotely across 1 distinct workers |
| Terminal Dashboard | NOT TESTED | Redirected subprocess stdout emits 1 startup snapshot (10/10 startup identities); live interactive TTY refresh is verified separately. |
| Worker Failure | PASS | Terminated PID 23928 while task 28392ad3-f099-42cf-b6ea-09b3a2f344ee was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | FAIL | Bootstrap PID 21084 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606} |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 21084 | 63703 | 50601 | `node-3de14408` |
| node-02-worker | 26640 | 63704 | 50605 | `node-cd48718d` |
| node-03-worker | 23928 | 63705 | 50608 | `node-a70cad12` |
| node-04-worker | 1708 | 63706 | 50611 | `node-a49eb1a5` |
| node-05-worker | 20208 | 63707 | 50614 | `node-d218d065` |
| node-06-worker | 19248 | 63708 | 50617 | `node-6415abb8` |
| node-07-worker | 25112 | 63709 | 50620 | `node-352232ba` |
| node-08-worker | 33036 | 63710 | 50623 | `node-9311bc2b` |
| node-09-worker | 26916 | 63711 | 50626 | `node-493fac41` |
| node-10-worker | 33628 | 63712 | 50629 | `node-b8256bcc` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-3de14408` | 9 | 3/3 | PASS |
| `node-cd48718d` | 9 | 3/3 | PASS |
| `node-a70cad12` | 9 | 3/3 | PASS |
| `node-a49eb1a5` | 9 | 3/3 | PASS |
| `node-d218d065` | 9 | 3/3 | PASS |
| `node-6415abb8` | 9 | 3/3 | PASS |
| `node-352232ba` | 9 | 3/3 | PASS |
| `node-9311bc2b` | 9 | 3/3 | PASS |
| `node-493fac41` | 9 | 3/3 | PASS |
| `node-b8256bcc` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `ac4b3db6-01ab-40e7-8c5d-26fa9dbbc71a` | sum | `node-3de14408` | `node-493fac41` | 1 | COMPLETED | 0.00096 | True |
| `16efff21-3b00-41e4-b2b0-1c1c8f170569` | bounded_compute | `node-3de14408` | `node-9311bc2b` | 1 | COMPLETED | 0.016897 | True |
| `160ed426-6a8a-420f-b11e-8c11ad00e42f` | sum | `node-cd48718d` | `node-352232ba` | 1 | COMPLETED | 0.002207 | True |
| `26ac5ed0-0f79-400d-8508-0303f99d627c` | primes_up_to | `node-cd48718d` | `node-a49eb1a5` | 1 | COMPLETED | 0.002526 | True |
| `900148fa-f5a5-4e1e-bf77-ebd4d2c279ec` | sum | `node-a70cad12` | `node-3de14408` | 1 | COMPLETED | 0.001248 | True |
| `6c582373-9859-4b73-a8b5-3af4f3541d32` | delay | `node-a70cad12` | `node-3de14408` | 1 | COMPLETED | 0.602114 | True |
| `ed6fd944-ef2d-4652-9dc8-76004e9a903a` | sum | `node-a49eb1a5` | `node-3de14408` | 1 | COMPLETED | 0.002381 | True |
| `71b8f313-8caf-4905-85ba-ab5c17f2ec2e` | bounded_compute | `node-a49eb1a5` | `node-3de14408` | 1 | COMPLETED | 0.021496 | True |
| `8e6976df-10ec-417e-950f-f5155d198ee0` | sum | `node-d218d065` | `node-3de14408` | 1 | COMPLETED | 0.002425 | True |
| `f9db3e32-f0e6-4640-b056-cbe580c5f65c` | primes_up_to | `node-d218d065` | `node-3de14408` | 1 | COMPLETED | 0.001654 | True |
| `cf3dce83-8b31-46c6-af3b-32769e1287f3` | sum | `node-6415abb8` | `node-cd48718d` | 1 | COMPLETED | 0.001531 | True |
| `4f5034b6-a1d4-479b-9215-34953b39572e` | delay | `node-6415abb8` | `node-9311bc2b` | 1 | COMPLETED | 0.602149 | True |
| `14f5f575-0283-46bd-a128-71f99843248a` | sum | `node-352232ba` | `node-3de14408` | 1 | COMPLETED | 0.001369 | True |
| `8db87f67-7079-41e7-af31-3c17ea056599` | bounded_compute | `node-352232ba` | `node-493fac41` | 1 | COMPLETED | 0.016189 | True |
| `4d8da547-4e12-4f81-95c6-91e1a5c06723` | sum | `node-9311bc2b` | `node-493fac41` | 1 | COMPLETED | 0.000978 | True |
| `20c31a1f-7a4f-4df1-9f63-ddbf2285391a` | primes_up_to | `node-9311bc2b` | `node-493fac41` | 1 | COMPLETED | 0.0013 | True |
| `4d8cd3d4-d196-4a42-865f-1a4015985352` | sum | `node-493fac41` | `node-6415abb8` | 1 | COMPLETED | 0.001652 | True |
| `d9ff19b2-570d-4de3-b0b2-f77c83ffbaa8` | delay | `node-493fac41` | `node-cd48718d` | 1 | COMPLETED | 0.601727 | True |
| `6dbfcb36-eb0a-4db7-acf1-af86169e40b7` | sum | `node-b8256bcc` | `node-cd48718d` | 1 | COMPLETED | 0.001197 | True |
| `21c30145-0fc1-407b-9ac5-d5d12e579819` | bounded_compute | `node-b8256bcc` | `node-cd48718d` | 1 | COMPLETED | 0.016126 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-352232ba": 1,
    "node-3de14408": 7,
    "node-493fac41": 4,
    "node-6415abb8": 1,
    "node-9311bc2b": 2,
    "node-a49eb1a5": 1,
    "node-cd48718d": 4
  },
  "distinct_workers": 7,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-3de14408": 23.38,
    "node-cd48718d": 72.08,
    "node-a70cad12": 27.04,
    "node-a49eb1a5": 16.67,
    "node-d218d065": 28.38,
    "node-6415abb8": 45.1,
    "node-352232ba": 22.97,
    "node-9311bc2b": 19.46,
    "node-493fac41": 21.69,
    "node-b8256bcc": 47.17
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
      "process": "node-03-worker",
      "pid": 23928,
      "node_id": "node-a70cad12",
      "during_task_id": "28392ad3-f099-42cf-b6ea-09b3a2f344ee"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "28392ad3-f099-42cf-b6ea-09b3a2f344ee",
        "assignment_history": [
          {
            "worker_id": "node-a70cad12",
            "attempt": 1
          },
          {
            "worker_id": "node-b8256bcc",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-b8256bcc",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.002009,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-b8256bcc",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.002009,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-b8256bcc",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002269,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-493fac41",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002078,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-6415abb8",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.00207,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-a49eb1a5",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002274,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-3de14408",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001748,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-cd48718d",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001931,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-352232ba",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002011,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 23928 while task 28392ad3-f099-42cf-b6ea-09b3a2f344ee was executing; heartbeat inactive=True, reassignment/result=True"
  },
  "bootstrap_failure": {
    "status": "FAIL",
    "tested": true,
    "terminated_bootstrap": {
      "process": "node-01-bootstrap",
      "pid": 21084,
      "node_id": "node-3de14408"
    },
    "survivor_pings": [
      {
        "node_id": "node-cd48718d",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-a49eb1a5",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-d218d065",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-6415abb8",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-352232ba",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-9311bc2b",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-493fac41",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-b8256bcc",
        "responses": 2,
        "expected_responses": 2
      }
    ],
    "survivor_ping_checks_passed": true,
    "late_joiner": {
      "node_id": "node-5278b4ba",
      "udp_port": 63714,
      "dht_peer_count": 9,
      "task_id": "a6f4b43c-4729-48d5-9943-7ae69f5356be",
      "assigned_worker": "node-92273cbc",
      "attempt": 1,
      "status": "COMPLETED",
      "result": {
        "sum": 606
      },
      "remote_execution_verified": false,
      "assignment_history": [
        {
          "worker_id": "node-92273cbc",
          "attempt": 1
        }
      ]
    },
    "summary": "Bootstrap PID 21084 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606}"
  }
}
```

## Dashboard Observations (Browser & Terminal)

```json
{
  "browser_dashboard": {
    "status": "FAIL",
    "dashboard_url": "http://127.0.0.1:50602",
    "auth_rejected_anonymous_401": true,
    "state_status": 200,
    "cluster_nodes_seen": 0,
    "online_nodes_seen": 0,
    "eligible_workers_count": 9,
    "live_resources_ok": false,
    "endpoint_checks": {
      "/api/nodes": true,
      "/api/scheduler": true,
      "/api/metrics": true,
      "/api/security": true,
      "/api/events": true,
      "/api/config": true,
      "/api/system": true
    },
    "websocket_verified": false,
    "submitted_tasks": [
      {
        "task_id": "45574b75-a5ef-40eb-bf54-36bb728796a4",
        "workload": "matrix_multiply",
        "post_status": 201,
        "status": "COMPLETED",
        "originating_node": null,
        "worker_id": "node-b8256bcc",
        "scheduler_reason": null,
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
        "valid": false
      },
      {
        "task_id": "21838a00-9769-4889-b810-2d0379f2d428",
        "workload": "primes_up_to",
        "post_status": 201,
        "status": "COMPLETED",
        "originating_node": null,
        "worker_id": "node-b8256bcc",
        "scheduler_reason": null,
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
        "valid": false
      },
      {
        "task_id": "6ea4aaa0-489c-4026-96cd-68cee664994a",
        "workload": "fibonacci",
        "post_status": 201,
        "status": "COMPLETED",
        "originating_node": null,
        "worker_id": "node-b8256bcc",
        "scheduler_reason": null,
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
        "valid": false
      },
      {
        "task_id": null,
        "workload": "data_processing",
        "post_status": 422,
        "status": null,
        "originating_node": null,
        "worker_id": null,
        "scheduler_reason": null,
        "lifecycle_stages": [],
        "result": null,
        "valid": false
      },
      {
        "task_id": "e1437b1c-2ed3-461d-a0d5-83175c71e997",
        "workload": "bounded_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "originating_node": null,
        "worker_id": "node-b8256bcc",
        "scheduler_reason": null,
        "lifecycle_stages": [
          "CREATED",
          "SUBMITTED",
          "QUEUED",
          "SCHEDULED",
          "ASSIGNED",
          "COMPLETED"
        ],
        "result": {
          "start": 1,
          "end": 10,
          "sum_of_squares_plus_n": 440
        },
        "valid": false
      },
      {
        "task_id": "ac0ad7a3-fa94-466f-b9ba-93af1c0cc669",
        "workload": "batch_compute",
        "post_status": 201,
        "status": "COMPLETED",
        "originating_node": null,
        "worker_id": "node-b8256bcc",
        "scheduler_reason": null,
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
        "valid": false
      }
    ],
    "distinct_remote_workers": [
      "node-b8256bcc"
    ],
    "summary": "Browser Control Center at http://127.0.0.1:50602: auth 401/200 OK, WebSocket OK, 0 cluster nodes visible, 0/6 submitted tasks completed remotely across 1 distinct workers"
  },
  "terminal_dashboard": {
    "status": "NOT TESTED",
    "nodes": [
      {
        "node_id": "node-3de14408",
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
        "expected_node_id": "node-3de14408",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-cd48718d",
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
        "expected_node_id": "node-cd48718d",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-a70cad12",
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
        "expected_node_id": "node-a70cad12",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-a49eb1a5",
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
        "expected_node_id": "node-a49eb1a5",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-d218d065",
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
        "expected_node_id": "node-d218d065",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-6415abb8",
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
        "expected_node_id": "node-6415abb8",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-352232ba",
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
        "expected_node_id": "node-352232ba",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-9311bc2b",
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
        "expected_node_id": "node-9311bc2b",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-493fac41",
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
        "expected_node_id": "node-493fac41",
        "identity_matches": true,
        "captured_snapshot_count": 1
      },
      {
        "node_id": "node-b8256bcc",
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
        "expected_node_id": "node-b8256bcc",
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

- ERROR: Browser dashboard E2E check failed: Browser Control Center at http://127.0.0.1:50602: auth 401/200 OK, WebSocket OK, 0 cluster nodes visible, 0/6 submitted tasks completed remotely across 1 distinct workers
- ERROR: Bootstrap-loss test did not verify survivor liveness, late join, DHT, and remote task result.
- WARNING: Task retries may execute a function more than once; exactly-once execution is not claimed.
- WARNING: Terminal dashboard live refresh is NOT TESTED under redirected subprocess stdout (intentionally emits 1 startup snapshot).

## Repeat Command

```powershell
python scripts/dev/verify_10_node_cluster.py
```

The verifier records process logs and stops only child processes it started. Retries can repeat a task; exactly-once execution is not claimed.
