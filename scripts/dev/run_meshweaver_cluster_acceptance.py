"""Black-box acceptance run for independent MeshWeaver application processes.

Run from a checked-out MeshWeaver project root:
    python scripts/dev/run_meshweaver_cluster_acceptance.py --nodes 10

The script starts real ``python -m meshweaver`` processes, records each node's
logs outside the repository, waits for discovery/DHT/telemetry/task results,
terminates one worker, verifies the remaining processes stay alive, and cleans
up only the processes it started.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

HOST = "127.0.0.1"
READY_MARKERS = (
    "UDP listener started on",
    "TCP task transport listening on",
)
RESULT_MARKERS = (
    "TASK_RESULT received for task",
    "TASK_RESULT accepted for task",
)


@dataclass
class NodeProcess:
    name: str
    udp_port: int
    process: subprocess.Popen[bytes]
    log_path: Path
    log_handle: TextIO
    verified_node_id: str | None = None

    def log_text(self) -> str:
        self.log_handle.flush()
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def close_log(self) -> None:
        try:
            self.log_handle.flush()
            self.log_handle.close()
        except OSError:
            pass


def reserve_udp_ports(count: int) -> list[int]:
    """Reserve distinct ephemeral UDP ports, then release them for child nodes."""
    sockets: list[socket.socket] = []
    ports: list[int] = []
    try:
        for _ in range(count):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind((HOST, 0))
            sockets.append(sock)
            ports.append(int(sock.getsockname()[1]))
    finally:
        for sock in sockets:
            sock.close()
    if len(set(ports)) != count:
        raise RuntimeError("The OS returned duplicate UDP ports; please retry")
    return ports


def task_argument(index: int) -> str:
    numbers = [index, index + 1, index + 2]
    return "sum:" + json.dumps({"numbers": numbers}, separators=(",", ":"))


def node_command(
    python: str,
    udp_port: int,
    task_index: int,
    bootstrap_port: int | None,
    initial_tasks: list[tuple[str, dict]] | None = None,
) -> list[str]:
    tasks = (
        initial_tasks
        if initial_tasks is not None
        else [
            (
                "sum",
                {
                    "numbers": [
                        task_index,
                        task_index + 1,
                        task_index + 2,
                    ]
                },
            )
        ]
    )
    command = [
        python,
        "-u",
        "-m",
        "meshweaver",
        "--host",
        HOST,
        "--port",
        str(udp_port),
    ]
    for task_type, payload in tasks:
        command.extend(
            [
                "--submit-task",
                f"{task_type}:{json.dumps(payload, separators=(',', ':'))}",
            ]
        )
    if bootstrap_port is not None:
        command.extend(
            [
                "--peer-host",
                HOST,
                "--peer-port",
                str(bootstrap_port),
                "--ping",
            ]
        )
    return command


def start_node(
    project_root: Path,
    log_dir: Path,
    name: str,
    udp_port: int,
    task_index: int,
    bootstrap_port: int | None,
    initial_tasks: list[tuple[str, dict]] | None = None,
    extra_args: list[str] | None = None,
    extra_env: dict[str, str] | None = None,
) -> NodeProcess:
    log_path = log_dir / f"{name}.log"
    log_handle = log_path.open("w", encoding="utf-8", buffering=1)
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    if extra_env:
        env.update(extra_env)
    existing_pythonpath = env.get("PYTHONPATH")
    src_path = str(project_root / "src")
    env["PYTHONPATH"] = (
        src_path
        if not existing_pythonpath
        else src_path + os.pathsep + existing_pythonpath
    )
    command = node_command(
        sys.executable,
        udp_port,
        task_index,
        bootstrap_port,
        initial_tasks=initial_tasks,
    )
    if extra_args:
        command.extend(extra_args)
    process = subprocess.Popen(
        command,
        cwd=project_root,
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
    )
    return NodeProcess(name, udp_port, process, log_path, log_handle)


def wait_until(
    predicate, nodes: list[NodeProcess], timeout: float, description: str
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        exited = [node for node in nodes if node.process.poll() is not None]
        if exited:
            details = ", ".join(
                f"{node.name} (exit {node.process.returncode})" for node in exited
            )
            raise RuntimeError(
                f"A node exited while waiting for {description}: {details}"
            )
        if predicate():
            return
        time.sleep(0.25)
    raise TimeoutError(f"Timed out waiting for {description}")


def line_count(nodes: list[NodeProcess], marker: str) -> int:
    return sum(node.log_text().count(marker) for node in nodes)


def result_count(nodes: list[NodeProcess]) -> int:
    return sum(
        sum(node.log_text().count(marker) for marker in RESULT_MARKERS)
        for node in nodes
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Launch a real multi-process MeshWeaver cluster acceptance run."
    )
    parser.add_argument(
        "--nodes",
        type=int,
        default=10,
        help="Number of independent node processes (default: 10).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=90.0,
        help="Seconds allowed for the cluster/tasks to converge.",
    )
    parser.add_argument(
        "--failure-observation",
        type=float,
        default=8.0,
        help="Seconds to observe survivors after terminating one worker.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.nodes < 3 or args.nodes > 32:
        print("ERROR: --nodes must be between 3 and 32", file=sys.stderr)
        return 2
    if args.timeout <= 0 or args.failure_observation < 0:
        print(
            "ERROR: timeout must be positive and observation non-negative",
            file=sys.stderr,
        )
        return 2

    project_root = Path(__file__).resolve().parents[2]
    if not (project_root / "pyproject.toml").is_file():
        print(
            "ERROR: run this script from the MeshWeaver project layout",
            file=sys.stderr,
        )
        return 2

    log_dir = Path(tempfile.mkdtemp(prefix="meshweaver-cluster-acceptance-"))
    ports = reserve_udp_ports(args.nodes)
    nodes: list[NodeProcess] = []
    failures: list[str] = []

    print("MESHWEAVER MULTI-PROCESS ACCEPTANCE")
    print(f"Project: {project_root}")
    print(f"Nodes: {args.nodes}")
    print(f"Logs: {log_dir}")
    print("Starting coordinator...")

    try:
        coordinator = start_node(
            project_root, log_dir, "node-01-coordinator", ports[0], 1, None
        )
        nodes.append(coordinator)
        wait_until(
            lambda: all(marker in coordinator.log_text() for marker in READY_MARKERS),
            nodes,
            25.0,
            "coordinator UDP and TCP listeners",
        )
        print(f"  coordinator ready on UDP {ports[0]}")

        for index in range(1, args.nodes):
            name = f"node-{index + 1:02d}-worker"
            node = start_node(
                project_root, log_dir, name, ports[index], index + 1, ports[0]
            )
            nodes.append(node)
            wait_until(
                lambda n=node: all(marker in n.log_text() for marker in READY_MARKERS),
                nodes,
                25.0,
                f"{name} UDP and TCP listeners",
            )
            print(f"  {name} ready on UDP {ports[index]}")

        print(
            "Waiting for peer discovery, DHT lookups, resource updates, "
            "and task results..."
        )
        wait_until(
            lambda: (
                result_count(nodes) >= args.nodes
                and line_count(nodes, "DHT lookup completed") >= args.nodes
                and line_count(nodes, "Resource update from") >= 1
                and line_count(nodes, "Peer discovered/updated:") >= args.nodes
            ),
            nodes,
            args.timeout,
            "all node tasks plus discovery, DHT, and telemetry evidence",
        )

        dispatches = line_count(nodes, "Dispatched task")
        discoveries = line_count(nodes, "Peer discovered/updated:")
        dht_lookups = line_count(nodes, "DHT lookup completed")
        resource_updates = line_count(nodes, "Resource update from")
        results = result_count(nodes)

        print("\nCLUSTER RESULTS")
        print(f"  Independent processes started: {len(nodes)}/{args.nodes}")
        print(f"  Task result acceptances observed: {results}")
        print(f"  Task dispatch log entries: {dispatches}")
        print(f"  Peer discovery log entries: {discoveries}")
        print(f"  DHT lookup completions: {dht_lookups}")
        print(f"  Resource updates received: {resource_updates}")

        # Stop one worker after the workload is complete. This checks that
        # remaining live application processes continue operating; it does
        # not claim in-flight task reassignment because tasks have completed.
        victim = nodes[-1]
        print(f"\nTerminating {victim.name} to exercise cluster survival...")
        victim.process.terminate()
        try:
            victim.process.wait(timeout=8.0)
        except subprocess.TimeoutExpired:
            victim.process.kill()
            victim.process.wait(timeout=5.0)

        survivors = nodes[:-1]
        time.sleep(args.failure_observation)
        exited_survivors = [n for n in survivors if n.process.poll() is not None]
        if exited_survivors:
            failures.append(
                "Survivor process(es) exited after worker termination: "
                + ", ".join(n.name for n in exited_survivors)
            )
        else:
            print(f"  Remaining processes alive: {len(survivors)}/{args.nodes - 1}")

        if failures:
            raise RuntimeError("; ".join(failures))

        print("\nCLUSTER ACCEPTANCE: PASS")
        print(
            "Note: this run validates independent application processes "
            "and cluster survival."
        )
        print(
            "In-flight task reassignment after worker death remains a "
            "separate fault-injection test."
        )
        print(f"Logs retained at: {log_dir}")
        return 0

    except Exception as exc:
        print(
            f"\nCLUSTER ACCEPTANCE: FAIL ({type(exc).__name__}: {exc})",
            file=sys.stderr,
        )
        print(f"Logs retained at: {log_dir}", file=sys.stderr)
        for node in nodes:
            if node.process.poll() is not None:
                print(f"\n--- {node.name} (exit {node.process.returncode}) ---")
                tail = node.log_text().splitlines()[-30:]
                print("\n".join(tail))
        return 1

    finally:
        # Only processes created by this script are stopped.
        for node in nodes:
            if node.process.poll() is None:
                node.process.terminate()
        for node in nodes:
            if node.process.poll() is None:
                try:
                    node.process.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    node.process.kill()
                    node.process.wait(timeout=5.0)
            node.close_log()


if __name__ == "__main__":
    raise SystemExit(main())
