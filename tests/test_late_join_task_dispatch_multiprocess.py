"""Verify a late-joining CLI submitter dispatches to a real remote worker."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOST = "127.0.0.1"
ROOT = Path(__file__).resolve().parents[1]
START_MARKERS = ("UDP listener started on", "TCP task transport listening on")


def _reserve_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, 0))
        return int(sock.getsockname()[1])


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _wait_for(
    processes: list[subprocess.Popen[bytes]],
    paths: list[Path],
    predicate,
    description: str,
    timeout: float = 25.0,
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        exited = [process for process in processes if process.poll() is not None]
        if exited:
            logs = "\n".join(_read(path) for path in paths)
            raise AssertionError(
                f"Process exited while waiting for {description}.\n{logs}"
            )
        if predicate():
            return
        time.sleep(0.1)
    logs = "\n".join(_read(path) for path in paths)
    raise TimeoutError(f"Timed out waiting for {description}.\n{logs}")


def _start_node(
    port: int,
    log_path: Path,
    *,
    bootstrap_port: int | None = None,
    task: str | None = None,
) -> tuple[subprocess.Popen[bytes], object]:
    arguments = [
        sys.executable,
        "-u",
        "-m",
        "meshweaver",
        "--host",
        HOST,
        "--port",
        str(port),
        "--role",
        "worker" if bootstrap_port is not None else "coordinator",
    ]
    if bootstrap_port is not None:
        arguments.extend(
            ["--peer-host", HOST, "--peer-port", str(bootstrap_port), "--ping"]
        )
    if task is not None:
        arguments.extend(["--submit-task", task])

    environment = os.environ.copy()
    source_path = str(ROOT / "src")
    current_pythonpath = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        source_path
        if not current_pythonpath
        else source_path + os.pathsep + current_pythonpath
    )
    environment["PYTHONUNBUFFERED"] = "1"
    output = log_path.open("wb")
    process = subprocess.Popen(
        arguments,
        cwd=ROOT,
        env=environment,
        stdout=output,
        stderr=subprocess.STDOUT,
    )
    return process, output


def test_late_joining_submitter_dispatches_and_receives_remote_result() -> None:
    """A new CLI process must discover a stable cluster and complete remote work."""
    bootstrap_port = _reserve_udp_port()
    worker_port = _reserve_udp_port()
    submitter_port = _reserve_udp_port()

    with tempfile.TemporaryDirectory(prefix="meshweaver-late-join-") as directory:
        log_paths = [
            Path(directory) / "bootstrap.log",
            Path(directory) / "worker.log",
            Path(directory) / "submitter.log",
        ]
        processes: list[subprocess.Popen[bytes]] = []
        handles: list[object] = []

        try:
            bootstrap, bootstrap_log = _start_node(
                bootstrap_port,
                log_paths[0],
            )
            processes.append(bootstrap)
            handles.append(bootstrap_log)
            _wait_for(
                processes,
                log_paths,
                lambda: all(marker in _read(log_paths[0]) for marker in START_MARKERS),
                "bootstrap listeners",
            )

            worker, worker_log = _start_node(
                worker_port,
                log_paths[1],
                bootstrap_port=bootstrap_port,
            )
            processes.append(worker)
            handles.append(worker_log)
            _wait_for(
                processes,
                log_paths,
                lambda: all(marker in _read(log_paths[1]) for marker in START_MARKERS),
                "worker listeners",
            )

            _wait_for(
                processes,
                log_paths,
                lambda: (
                    "Peer discovered/updated:" in _read(log_paths[0])
                    and "Resource update from" in _read(log_paths[0])
                ),
                "bootstrap discovery and worker resource metrics",
                timeout=20.0,
            )

            submitter, submitter_log = _start_node(
                submitter_port,
                log_paths[2],
                bootstrap_port=bootstrap_port,
                task='factorial:{"number":20}',
            )
            processes.append(submitter)
            handles.append(submitter_log)

            _wait_for(
                processes,
                log_paths,
                lambda: (
                    "Dispatched task" in _read(log_paths[2])
                    and "TASK_RESULT accepted for task" in _read(log_paths[2])
                ),
                "late submitter remote dispatch and result acceptance",
                timeout=30.0,
            )

            submitter_output = _read(log_paths[2])
            bootstrap_output = _read(log_paths[0])
            worker_output = _read(log_paths[1])
            task_id_line = next(
                line
                for line in submitter_output.splitlines()
                if "Enqueued initial task" in line and "(factorial)" in line
            )
            task_id = task_id_line.split()[4]
            assert f"Dispatched task {task_id} (factorial) to peer " in submitter_output
            dispatch_line = next(
                line
                for line in submitter_output.splitlines()
                if f"Dispatched task {task_id} (factorial) to peer " in line
            )
            assigned_peer = dispatch_line.rsplit("peer ", maxsplit=1)[1]
            accepted_line = next(
                line
                for line in submitter_output.splitlines()
                if f"TASK_RESULT accepted for task {task_id}" in line
            )
            result_peer = accepted_line.split(" from ", maxsplit=1)[1].split(
                ":",
                maxsplit=1,
            )[0]
            assert result_peer == assigned_peer
            assigned_output = (
                bootstrap_output
                if f"NODE  {assigned_peer}" in bootstrap_output
                else worker_output
            )
            expected_exec = (
                f"Task execution started for task {task_id} on worker {assigned_peer}"
            )
            assert expected_exec in assigned_output
            assert f"TASK_RESULT accepted for task {task_id}" in submitter_output
            assert "2432902008176640000" in submitter_output

        finally:
            for process in processes:
                if process.poll() is None:
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                            check=False,
                            capture_output=True,
                        )
                    else:
                        process.terminate()
            for process in processes:
                try:
                    process.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5.0)
            for handle in handles:
                handle.close()
