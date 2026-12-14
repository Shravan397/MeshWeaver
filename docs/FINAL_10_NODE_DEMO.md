# MeshWeaver Final 10-Node Demonstration

Run from the repository root on Windows:

```bat
LAUNCH_MESHWEAVER_10_NODES.cmd
```

The launcher reserves ten distinct UDP ports, starts Node 01 as the bootstrap peer,
then starts Nodes 02-10 through that bootstrap endpoint. It opens ten separate CMD
windows, each running an independent `python -m meshweaver` process and dashboard.

Wait for peer discovery and DHT lookups, then verify the live dashboards for:

- ten process-specific node IDs;
- distinct UDP ports and runtime-assigned TCP ports;
- active peers in the peer registry;
- heartbeat PING/PONG activity;
- CPU/RAM samples and resource gossip;
- pending, assigned, running and completed task states;
- actual task result values.

For a headless verification run:

```bat
.venv\Scripts\python.exe scripts\dev\run_meshweaver_cluster_acceptance.py --nodes 10 --timeout 90 --failure-observation 8
```

The acceptance run starts ten real processes and verifies cluster survival after one
worker is terminated. Orphan reassignment requires the separate failover integration
tests and should be described according to their observed output.

Press Ctrl+C in the launcher console or close the launcher to terminate only the
process trees it started. Node windows may also be closed individually.
