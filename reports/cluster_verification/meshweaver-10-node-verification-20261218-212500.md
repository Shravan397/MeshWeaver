# MeshWeaver 10-Node Live Verification

- Generated: 2026-12-18T21:23:18.844298+05:30
- Branch / commit: `shravan-work` / `daccb8b328ee4482793f7e93160687fb5cfa52fb`
- Python: `3.13.5 (tags/v3.13.5:6cb20a2, Jun 11 2025, 16:15:46) [MSC v.1943 64 bit (AMD64)]`
- Overall: **FAIL**
- Logs: Raw process logs were retained outside the repository and are not included.

| Check | Status | Observed |
|---|---|---|
| Startup | PASS | 10 independent processes; 10 unique identities; 10 UDP and 10 TCP ports |
| Peer Discovery | PASS | 90 direct FIND_NODE entries and 100 internal DHT routing entries observed; isolated=0; direct N-1 views=10/10 |
| Heartbeat | PASS | 30/30 repeated PING probes succeeded |
| Gossip | PASS | 371 resource messages; latest CPU/RAM/available-memory/active-task metrics fresh on 10/10 nodes |
| Task Execution | PASS | 20/20 actual remote results validated |
| Worker Distribution | PASS | 7 workers received 20 validated tasks; counts reflect observed scheduling, not an equal-share target |
| Worker Failure | PASS | Terminated PID 37528 while task 066967a7-7010-4870-b67b-9c309f1c807f was executing; heartbeat inactive=True, reassignment/result=True |
| Bootstrap Failure | FAIL | Bootstrap PID 13428 stopped; 0/16 survivor pings succeeded; late-join task result={'sum': 606} |
| Dashboard | NOT TESTED | The running application intentionally emits only one dashboard snapshot when stdout is redirected. Captured 10/10 startup identities; live refresh, fresh resource values, and state changes require the interactive launcher and were not verified by this run. |

## Nodes

| Process | PID | UDP | TCP | Node ID |
|---|---:|---:|---:|---|
| node-01-bootstrap | 13428 | 50456 | 60998 | `node-2aaa4105` |
| node-02-worker | 15716 | 50457 | 61001 | `node-cd325a9a` |
| node-03-worker | 14952 | 50458 | 61004 | `node-5d729424` |
| node-04-worker | 31332 | 50459 | 51414 | `node-5370889f` |
| node-05-worker | 34048 | 50460 | 51421 | `node-0c2fb256` |
| node-06-worker | 18880 | 50461 | 51430 | `node-43d89de5` |
| node-07-worker | 25856 | 50462 | 51439 | `node-685b69a2` |
| node-08-worker | 17176 | 50463 | 51445 | `node-28576a9a` |
| node-09-worker | 37528 | 50464 | 51448 | `node-360401c3` |
| node-10-worker | 32560 | 50465 | 51455 | `node-9860e0ca` |

## Peer Discovery and Liveness

| Node ID | DHT peers | PING responses | TCP listener |
|---|---:|---:|---|
| `node-2aaa4105` | 9 | 3/3 | PASS |
| `node-cd325a9a` | 9 | 3/3 | PASS |
| `node-5d729424` | 9 | 3/3 | PASS |
| `node-5370889f` | 9 | 3/3 | PASS |
| `node-0c2fb256` | 9 | 3/3 | PASS |
| `node-43d89de5` | 9 | 3/3 | PASS |
| `node-685b69a2` | 9 | 3/3 | PASS |
| `node-28576a9a` | 9 | 3/3 | PASS |
| `node-360401c3` | 9 | 3/3 | PASS |
| `node-9860e0ca` | 9 | 3/3 | PASS |

## Task Results

| Task ID | Type | Submitter | Worker | Attempts | Status | Duration (s) | Result valid |
|---|---|---|---|---:|---|---:|---|
| `d918e284-d5f5-4a55-a7e2-b00ab23346e9` | sum | `node-2aaa4105` | `node-cd325a9a` | 1 | COMPLETED | 0.001672 | True |
| `63d10910-5cb3-4d0e-933f-c6a2009c25c4` | bounded_compute | `node-2aaa4105` | `node-cd325a9a` | 1 | COMPLETED | 0.030884 | True |
| `fa1101b9-21b1-489a-905c-b937c10dea06` | sum | `node-cd325a9a` | `node-2aaa4105` | 1 | COMPLETED | 0.001557 | True |
| `553433a7-3d66-4055-9bf2-4c8d25d3205e` | primes_up_to | `node-cd325a9a` | `node-2aaa4105` | 1 | COMPLETED | 0.003093 | True |
| `82a97798-58ac-4c9a-9b7f-8440d327c882` | sum | `node-5d729424` | `node-2aaa4105` | 1 | COMPLETED | 0.002006 | True |
| `0af53e08-0662-4d40-b856-e464e27042f6` | delay | `node-5d729424` | `node-2aaa4105` | 1 | COMPLETED | 0.602255 | True |
| `36b5e3ca-76d1-42ca-b70d-b8841c884399` | sum | `node-5370889f` | `node-2aaa4105` | 1 | COMPLETED | 0.000706 | True |
| `64a106e3-ee0b-4f54-932f-0ac73b98bbc2` | bounded_compute | `node-5370889f` | `node-2aaa4105` | 1 | COMPLETED | 0.037428 | True |
| `e9215586-1f8b-4729-89d6-83d0b9d19257` | sum | `node-0c2fb256` | `node-5370889f` | 1 | COMPLETED | 0.001303 | True |
| `eda3231b-8b8d-4186-abf2-847e9b3a11eb` | primes_up_to | `node-0c2fb256` | `node-5370889f` | 1 | COMPLETED | 0.003833 | True |
| `f3d4b6f5-2e12-46e6-aaea-476a8b062476` | sum | `node-43d89de5` | `node-2aaa4105` | 1 | COMPLETED | 0.001984 | True |
| `d1c81da7-98ec-4176-94f4-a4cf793caceb` | delay | `node-43d89de5` | `node-2aaa4105` | 1 | COMPLETED | 0.601962 | True |
| `2f7279f6-9827-4c0b-99b7-826e89603299` | sum | `node-685b69a2` | `node-43d89de5` | 1 | COMPLETED | 0.001658 | True |
| `d2a4ec9c-d986-41d6-83fb-4ac95c2fca9f` | bounded_compute | `node-685b69a2` | `node-28576a9a` | 1 | COMPLETED | 0.023205 | True |
| `be0e33a7-6de4-4b7d-b6ca-0f10b5e3d0cf` | sum | `node-28576a9a` | `node-5d729424` | 1 | COMPLETED | 0.001145 | True |
| `e1ec2644-dd56-4cc2-86b3-0e066785451d` | primes_up_to | `node-28576a9a` | `node-43d89de5` | 1 | COMPLETED | 0.002522 | True |
| `677c21cb-062f-4da3-ba9a-f4a5450887c2` | sum | `node-360401c3` | `node-5370889f` | 1 | COMPLETED | 0.001418 | True |
| `f069865e-4186-4d02-9c9b-3d36f9b250ac` | delay | `node-360401c3` | `node-5370889f` | 1 | COMPLETED | 0.601818 | True |
| `9077c0e5-ecf0-440b-8a92-17aa6c97e497` | sum | `node-9860e0ca` | `node-28576a9a` | 1 | COMPLETED | 0.001677 | True |
| `151462cd-5406-472c-b0af-90cbab16e824` | bounded_compute | `node-9860e0ca` | `node-0c2fb256` | 1 | COMPLETED | 0.025053 | True |

## Worker Distribution

```json
{
  "status": "PASS",
  "counts": {
    "node-0c2fb256": 1,
    "node-28576a9a": 2,
    "node-2aaa4105": 8,
    "node-43d89de5": 2,
    "node-5370889f": 4,
    "node-5d729424": 1,
    "node-cd325a9a": 2
  },
  "distinct_workers": 7,
  "task_count": 20,
  "cpu_observations_by_node": {
    "node-2aaa4105": 23.12,
    "node-cd325a9a": 74.19,
    "node-5d729424": 47.33,
    "node-5370889f": 40.65,
    "node-0c2fb256": 35.1,
    "node-43d89de5": 26.32,
    "node-685b69a2": 48.34,
    "node-28576a9a": 45.16,
    "node-360401c3": 24.38,
    "node-9860e0ca": null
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
      "process": "node-09-worker",
      "pid": 37528,
      "node_id": "node-360401c3",
      "during_task_id": "066967a7-7010-4870-b67b-9c309f1c807f"
    },
    "heartbeat_marked_inactive": true,
    "orphan_requeue_observed": true,
    "recovered_tasks": [
      {
        "task_id": "066967a7-7010-4870-b67b-9c309f1c807f",
        "assignment_history": [
          {
            "worker_id": "node-360401c3",
            "attempt": 1
          },
          {
            "worker_id": "node-0c2fb256",
            "attempt": 2
          }
        ],
        "final_result": {
          "worker_id": "node-0c2fb256",
          "status": "COMPLETED",
          "attempt": 2,
          "execution_duration_seconds": 10.001745,
          "result": {
            "slept_seconds": 10.0
          }
        },
        "reassigned_from_victim": true
      }
    ],
    "all_delay_results": [
      {
        "worker_id": "node-0c2fb256",
        "status": "COMPLETED",
        "attempt": 2,
        "execution_duration_seconds": 10.001745,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-5370889f",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.004917,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-2aaa4105",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.002789,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-5d729424",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001888,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-685b69a2",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.007624,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-cd325a9a",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.034075,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-0c2fb256",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.01045,
        "result": {
          "slept_seconds": 10.0
        }
      },
      {
        "worker_id": "node-685b69a2",
        "status": "COMPLETED",
        "attempt": 1,
        "execution_duration_seconds": 10.001483,
        "result": {
          "slept_seconds": 10.0
        }
      }
    ],
    "summary": "Terminated PID 37528 while task 066967a7-7010-4870-b67b-9c309f1c807f was executing; heartbeat inactive=True, reassignment/result=True"
  },
  "bootstrap_failure": {
    "status": "FAIL",
    "tested": true,
    "terminated_bootstrap": {
      "process": "node-01-bootstrap",
      "pid": 13428,
      "node_id": "node-2aaa4105"
    },
    "survivor_pings": [
      {
        "node_id": "node-cd325a9a",
        "responses": 0,
        "expected_responses": 2
      },
      {
        "node_id": "node-5d729424",
        "responses": 0,
        "expected_responses": 2
      },
      {
        "node_id": "node-5370889f",
        "responses": 0,
        "expected_responses": 2
      },
      {
        "node_id": "node-0c2fb256",
        "responses": 0,
        "expected_responses": 2
      },
      {
        "node_id": "node-43d89de5",
        "responses": 0,
        "expected_responses": 2
      },
      {
        "node_id": "node-685b69a2",
        "responses": 0,
        "expected_responses": 2
      },
      {
        "node_id": "node-28576a9a",
        "responses": 0,
        "expected_responses": 2
      },
      {
        "node_id": "node-9860e0ca",
        "responses": 0,
        "expected_responses": 2
      }
    ],
    "survivor_ping_checks_passed": false,
    "late_joiner": {
      "node_id": null,
      "udp_port": 50467,
      "dht_peer_count": 0,
      "task_id": "482a022e-4833-4ca0-b73d-ee2e94d8f63a",
      "assigned_worker": "node-9860e0ca",
      "attempt": 1,
      "status": "COMPLETED",
      "result": {
        "sum": 606
      },
      "remote_execution_verified": true,
      "assignment_history": [
        {
          "worker_id": "node-9860e0ca",
          "attempt": 1
        }
      ]
    },
    "summary": "Bootstrap PID 13428 stopped; 0/16 survivor pings succeeded; late-join task result={'sum': 606}"
  }
}
```

## Dashboard Observations

```json
{
  "status": "NOT TESTED",
  "nodes": [
    {
      "node_id": "node-2aaa4105",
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
      "expected_node_id": "node-2aaa4105",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-cd325a9a",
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
      "expected_node_id": "node-cd325a9a",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-5d729424",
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
      "expected_node_id": "node-5d729424",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-5370889f",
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
      "expected_node_id": "node-5370889f",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-0c2fb256",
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
      "expected_node_id": "node-0c2fb256",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-43d89de5",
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
      "expected_node_id": "node-43d89de5",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-685b69a2",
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
      "expected_node_id": "node-685b69a2",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-28576a9a",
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
      "expected_node_id": "node-28576a9a",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-360401c3",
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
      "expected_node_id": "node-360401c3",
      "identity_matches": true,
      "captured_snapshot_count": 1
    },
    {
      "node_id": "node-9860e0ca",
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
      "expected_node_id": "node-9860e0ca",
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

- ERROR: Bootstrap-loss test did not verify survivor liveness, late join, DHT, and remote task result.
- WARNING: Task retries may execute a function more than once; exactly-once execution is not claimed.
- WARNING: Dashboard dynamic refresh is NOT TESTED: verifier subprocesses use redirected stdout, which intentionally receives one startup snapshot.

## Repeat Command

```powershell
python scripts/dev/verify_10_node_cluster.py
```

The verifier records process logs and stops only child processes it started. Retries can repeat a task; exactly-once execution is not claimed.
