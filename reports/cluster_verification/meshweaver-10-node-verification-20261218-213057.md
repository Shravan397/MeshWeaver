# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T21:29:25.105489+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **FAIL**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 337 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 5 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Worker Failure | PASS | Terminated PID 27564 while task 7f6b0138-7471-4555-a1b8-aeb908c9daa0 was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | PASS | Bootstrap PID 12220 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606} |
| Dashboard | NOT TESTED | The running application intentionally emits only one dashboard snapshot when stdout is redirected. Captured 10/10 startup identities; live refresh, fresh resource values, and state changes require the interactive launcher and were not verified by this run. |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 12220 | 59548 | 54684 | `node-521f2698` |
| node-02-worker | 22724 | 59549 | 54687 | `node-495862bf` |
| node-03-worker | 27564 | 59550 | 54690 | `node-cf49ff4c` |
| node-04-worker | 20596 | 59551 | 54693 | `node-b27ec55a` |
| node-05-worker | 24796 | 59552 | 54696 | `node-33aeb920` |
| node-06-worker | 23692 | 59553 | 54699 | `node-393238b1` |
| node-07-worker | 13692 | 59554 | 54702 | `node-84a5b1e8` |
| node-08-worker | 8928 | 59555 | 54705 | `node-2659de1e` |
| node-09-worker | 6760 | 59556 | 54708 | `node-27e0a324` |
| node-10-worker | 33200 | 59557 | 54711 | `node-39905240` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-521f2698` | 9 | 3/3 | PASS |
| `node-495862bf` | 9 | 3/3 | PASS |
| `node-cf49ff4c` | 9 | 3/3 | PASS |
| `node-b27ec55a` | 9 | 3/3 | PASS |
| `node-33aeb920` | 9 | 3/3 | PASS |
| `node-393238b1` | 9 | 3/3 | PASS |
| `node-84a5b1e8` | 9 | 3/3 | PASS |
| `node-2659de1e` | 9 | 3/3 | PASS |
| `node-27e0a324` | 9 | 3/3 | PASS |
| `node-39905240` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `7dea51d6-79d1-4ffc-974e-6674a65699b3` | sum | `node-521f2698` | `node-495862bf` | 1 | COMPLETED | 0.001475 | True |
| `d4854f7b-48d9-4f3b-90e6-a0da76e950a9` | bounded_compute | `node-521f2698` | `node-495862bf` | 1 | COMPLETED | 0.009342 | True |
| `c9d975be-bc83-49d7-8082-b37142ecabf9` | sum | `node-495862bf` | `node-cf49ff4c` | 1 | COMPLETED | 0.001039 | True |
| `2dbb84ec-0d1b-46e8-b6b8-9b5af2ec617e` | primes_up_to | `node-495862bf` | `node-b27ec55a` | 1 | COMPLETED | 0.002243 | True |
| `b99ce04c-ceac-4507-9ffa-8fd87624ba53` | sum | `node-cf49ff4c` | `node-495862bf` | 1 | COMPLETED | 0.001346 | True |
| `c5775fe8-7662-4d34-b337-a1a00ee9a2f7` | delay | `node-cf49ff4c` | `node-495862bf` | 1 | COMPLETED | 0.602085 | True |
| `7420a553-74f6-4a8b-b16d-bbf85f93381d` | sum | `node-b27ec55a` | `node-495862bf` | 1 | COMPLETED | 0.001616 | True |
| `a3455802-b235-49c1-b5d6-afd068384e59` | bounded_compute | `node-b27ec55a` | `node-495862bf` | 1 | COMPLETED | 0.014741 | True |
| `c2b3b1d8-cf2f-48c3-baf0-9a8c68c6d1d4` | sum | `node-33aeb920` | `node-b27ec55a` | 1 | COMPLETED | 0.000843 | True |
| `1e5f1abb-46e6-4080-9c10-da4e30e58239` | primes_up_to | `node-33aeb920` | `node-84a5b1e8` | 1 | COMPLETED | 0.013975 | True |
| `a694e698-fceb-4ade-9da8-becd4651118d` | sum | `node-393238b1` | `node-84a5b1e8` | 1 | COMPLETED | 0.001258 | True |
| `7b2777e0-6c87-4a3f-aecc-17f75c58435d` | delay | `node-393238b1` | `node-2659de1e` | 1 | COMPLETED | 0.602017 | True |
| `68e88c9e-4587-4d37-bdab-349669ee0504` | sum | `node-84a5b1e8` | `node-2659de1e` | 1 | COMPLETED | 0.001468 | True |
| `1b338195-9ff0-48f6-9d6d-c873c439a82a` | bounded_compute | `node-84a5b1e8` | `node-2659de1e` | 1 | COMPLETED | 0.007271 | True |
| `21ee4061-294b-4dbc-b48d-d649eb5b5953` | sum | `node-2659de1e` | `node-84a5b1e8` | 1 | COMPLETED | 0.000779 | True |
| `19cf1362-1630-403c-b8c2-6e61d7ade991` | primes_up_to | `node-2659de1e` | `node-84a5b1e8` | 1 | COMPLETED | 0.002114 | True |
| `b5b117d9-08fa-44f7-8b28-6229178b5dea` | sum | `node-27e0a324` | `node-cf49ff4c` | 1 | COMPLETED | 0.001517 | True |
| `6cb7729f-6980-4db6-a66a-c76d3f0e37e6` | delay | `node-27e0a324` | `node-cf49ff4c` | 1 | COMPLETED | 0.601919 | True |
| `536cc6a2-49f0-47ec-8834-803f612f32ae` | sum | `node-39905240` | `node-cf49ff4c` | 1 | COMPLETED | 0.001517 | True |
| `9f6887a9-12d4-452f-a075-da762d28df90` | bounded_compute | `node-39905240` | `node-cf49ff4c` | 1 | COMPLETED | 0.01765 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-2659de1e": 3,
    "node-495862bf": 6,
    "node-84a5b1e8": 4,
    "node-b27ec55a": 2,
    "node-cf49ff4c": 5
  },
  "distinct_workers": 5,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-521f2698": 52.99,
    "node-495862bf": 11.85,
    "node-cf49ff4c": 33.33,
    "node-b27ec55a": 42.86,
    "node-33aeb920": 53.52,
    "node-393238b1": 17.93,
    "node-84a5b1e8": 24.49,
    "node-2659de1e": 40.54,
    "node-27e0a324": 59.72,
    "node-39905240": 14.47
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
      "pid": 27564,
      "node_id": "node-cf49ff4c",
      "during_task_id": "7f6b0138-7471-4555-a1b8-aeb908c9daa0"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "7f6b0138-7471-4555-a1b8-aeb908c9daa0",
        "assignment_history": [
          {
            "worker_id": "node-cf49ff4c",
            "attempt": 1
          },
          {
            "worker_id": "node-495862bf",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-495862bf",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.002894,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-495862bf",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.002894,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-27e0a324",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002331,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-393238b1",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002135,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-521f2698",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002019,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-495862bf",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001906,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-84a5b1e8",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002494,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-b27ec55a",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002463,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-33aeb920",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002346,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 27564 while task 7f6b0138-7471-4555-a1b8-aeb908c9daa0 was executing; heartbeat inactive=True, reassignment/result=True"
  },
  "bootstrap_failure": {
    "status": "PASS",
    "tested": true,
    "terminated_bootstrap": {
      "process": "node-01-bootstrap",
      "pid": 12220,
      "node_id": "node-521f2698"
    },
    "survivor_pings": [
      {
        "node_id": "node-495862bf",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-b27ec55a",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-33aeb920",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-393238b1",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-84a5b1e8",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-2659de1e",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-27e0a324",
        "responses": 2,
        "expected_responses": 2
      },
      {
        "node_id": "node-39905240",
        "responses": 2,
        "expected_responses": 2
      }
    ],
    "survivor_ping_checks_passed": true,
    "late_joiner": {
      "node_id": "node-36ba4a9d",
      "udp_port": 59559,
      "dht_peer_count": 9,
      "task_id": "8e5c27b7-2958-4f58-836e-8c794c4db399",
      "assigned_worker": "node-39905240",
      "attempt": 1,
      "status": "COMPLETED",
      "result": {
        "sum": 606
      },
      "remote_execution_verified": true,
      "assignment_history": [
        {
          "worker_id": "node-39905240",
          "attempt": 1
        }
      ]
    },
    "summary": "Bootstrap PID 12220 stopped; 16/16 survivor pings succeeded; late-join task result={'sum': 606}"
  }
}
```

## Dashboard Observations

```json
{
  "status": "NOT TESTED",
  "nodes": [
    {
      "node_id": "node-521f2698",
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
      "expected_node_id": "node-521f2698",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-495862bf",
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
      "expected_node_id": "node-495862bf",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-cf49ff4c",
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
      "expected_node_id": "node-cf49ff4c",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-b27ec55a",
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
      "expected_node_id": "node-b27ec55a",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-33aeb920",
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
      "expected_node_id": "node-33aeb920",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-393238b1",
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
      "expected_node_id": "node-393238b1",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-84a5b1e8",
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
      "expected_node_id": "node-84a5b1e8",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-2659de1e",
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
      "expected_node_id": "node-2659de1e",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-27e0a324",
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
      "expected_node_id": "node-27e0a324",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-39905240",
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
      "expected_node_id": "node-39905240",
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
