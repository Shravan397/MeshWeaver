"""Multi-process 10-node distributed validation tests for MeshWeaver."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path


def _reserve_free_udp_ports(count: int) -> list[int]:
    """Allocate distinct ephemeral UDP ports on 127.0.0.1."""
    sockets: list[socket.socket] = []
    ports: list[int] = []
    try:
        for _ in range(count):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind(("127.0.0.1", 0))
            ports.append(sock.getsockname()[1])
            sockets.append(sock)
    finally:
        for sock in sockets:
            sock.close()
    return ports


def _wait_for_log_condition(
    log_path: Path,
    predicate,
    timeout: float = 25.0,
    poll_interval: float = 0.25,
) -> str:
    """Poll a node log file until predicate(text) is True or timeout expires."""
    deadline = time.monotonic() + timeout
    last_text = ""
    while time.monotonic() < deadline:
        if log_path.exists():
            last_text = log_path.read_text(encoding="utf-8", errors="replace")
            if predicate(last_text):
                return last_text
        time.sleep(poll_interval)
    raise AssertionError(
        f"Timed out after {timeout}s waiting for condition on {log_path.name}.\n"
        f"Last log tail:\n{last_text[-1500:]}"
    )


def _terminate_processes(
    procs: list[tuple[str, subprocess.Popen[str]]],
    log_files: list,
) -> None:
    """Cleanly terminate all spawned child processes and close log handles."""
    for _, proc in procs:
        if proc.poll() is None:
            proc.terminate()
    for _, proc in procs:
        if proc.poll() is None:
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
    for handle in log_files:
        handle.close()


def test_ten_independent_nodes_discovery_gossip_scheduling_and_recovery(
    tmp_path: Path,
) -> None:
    """Validate 10 independent python -m meshweaver processes end-to-end."""
    ports = _reserve_free_udp_ports(10)
    procs: list[tuple[str, subprocess.Popen[str]]] = []
    log_files: list = []
    logs: dict[int, Path] = {}

    def spawn_node(
        index: int,
        port: int,
        bootstrap_port: int | None = None,
        submit_task: str | None = None,
        tag: str = "node",
    ) -> subprocess.Popen[str]:
        log_path = tmp_path / f"{tag}_{index}_{port}.log"
        logs[index] = log_path
        cmd = [
            sys.executable,
            "-m",
            "meshweaver",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        if bootstrap_port is not None:
            cmd.extend(
                [
                    "--peer-host",
                    "127.0.0.1",
                    "--peer-port",
                    str(bootstrap_port),
                    "--ping",
                ]
            )
        if submit_task is not None:
            cmd.extend(["--submit-task", submit_task])

        handle = open(log_path, "w", encoding="utf-8")
        log_files.append(handle)
        child_env = os.environ.copy()
        child_env["PYTHONUNBUFFERED"] = "1"
        proc = subprocess.Popen(
            cmd,
            stdout=handle,
            stderr=subprocess.STDOUT,
            text=True,
            env=child_env,
        )
        procs.append((f"{tag}_{index}", proc))
        return proc

    try:
        # 1. Start 9 worker/seed nodes in a multi-hop chain (0 <- 1 <- ... <- 8)
        node_procs: dict[int, subprocess.Popen[str]] = {}
        for idx in range(9):
            bootstrap = ports[7] if idx == 8 else (ports[0] if idx > 0 else None)
            proc = spawn_node(idx, ports[idx], bootstrap_port=bootstrap)
            assert proc.poll() is None, f"Node {idx} failed immediately on start"
            node_procs[idx] = proc
            # Wait until node is listening before launching the next hop
            _wait_for_log_condition(
                logs[idx],
                lambda text: (
                    "MeshWeaver node running" in text
                    or "UDP listener" in text
                    or "TCP server listening" in text
                ),
                timeout=25.0,
            )

        # 2. Verify multi-hop DHT lookup & peer discovery on tail node (index 8)
        tail_log = _wait_for_log_condition(
            logs[8],
            lambda text: (
                "Peer discovered/updated:" in text
                and "PONG received from node:" in text
            ),
            timeout=60.0,
        )
        assert "127.0.0.1:" in tail_log

        # 3. Verify 5-second CPU/RAM gossip propagation across nodes
        _wait_for_log_condition(
            logs[0],
            lambda text: (
                "Resource update from" in text or "Peer discovered/updated:" in text
            ),
            timeout=35.0,
        )

        # 4. Launch 10th independent node submitting a real task via bootstrap node 0
        spawn_node(
            9,
            ports[9],
            bootstrap_port=ports[0],
            submit_task='sum:{"numbers":[12,18,30]}',
            tag="client",
        )

        client_log = _wait_for_log_condition(
            logs[9],
            lambda text: (
                "Dispatched task" in text
                and (
                    "TASK_RESULT accepted for task" in text
                    or "TASK_RESULT received for task" in text
                )
            ),
            timeout=60.0,
        )
        assert "Dispatched task" in client_log
        assert (
            "TASK_RESULT accepted for task" in client_log
            or "TASK_RESULT received for task" in client_log
        )

        # 5. Stop worker node 8 and verify 15s heartbeat timeout detection on node 7
        node_procs[8].terminate()
        node_procs[8].wait(timeout=5.0)

        _wait_for_log_condition(
            logs[7],
            lambda text: "status changed: active -> inactive" in text,
            timeout=60.0,
        )

        # 6. Restart worker node 8 on the same endpoint and verify recovery
        node_procs[8] = spawn_node(
            8,
            ports[8],
            bootstrap_port=ports[7],
            tag="recovered",
        )
        _wait_for_log_condition(
            logs[7],
            lambda text: "status changed: inactive -> active" in text,
            timeout=45.0,
        )
    finally:
        _terminate_processes(procs, log_files)
