"""Open a local MeshWeaver cluster in separate Windows CMD dashboards.

Run from the repository root with the project's virtual environment active:
    python scripts/dev/launch_10_node_dashboards.py

Each node is a separate Python process in its own interactive CMD window. The
first node is the bootstrap peer; the remaining nodes join it and discover the
rest of the peer overlay through MeshWeaver's discovery and DHT mechanisms.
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

HOST = "127.0.0.1"
DEFAULT_NODES = 10
MIN_NODES = 3
MAX_NODES = 32
DEFAULT_STARTUP_TIMEOUT = 20.0
SESSION_FILE = Path(tempfile.gettempdir()) / "meshweaver_10_node_cluster.json"


@dataclass
class LaunchedNode:
    """Information about one CMD window started by this launcher."""

    name: str
    udp_port: int
    process: subprocess.Popen[bytes]
    log_file: Path


def reserve_udp_ports(count: int) -> list[int]:
    """Ask the OS for distinct local UDP ports and release them for the nodes."""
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
        raise RuntimeError("The operating system returned duplicate UDP ports.")
    return ports


def udp_port_is_bound(port: int) -> bool:
    """Return True when another process currently owns this UDP endpoint."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        try:
            probe.bind((HOST, port))
        except OSError:
            return True
        return False
    finally:
        probe.close()


def wait_for_node_start(port: int, timeout: float) -> None:
    """Wait until the node owns its UDP port, or report startup failure."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if udp_port_is_bound(port):
            return
        time.sleep(0.1)
    raise TimeoutError(
        f"MeshWeaver did not bind UDP {HOST}:{port} within {timeout:.1f} seconds."
    )


def select_python(project_root: Path) -> str:
    """Prefer the repository virtual environment when it exists."""
    venv_python = project_root / ".venv" / "Scripts" / "python.exe"
    if venv_python.is_file():
        return str(venv_python)
    return sys.executable


def build_node_arguments(
    python_executable: str,
    udp_port: int,
    node_index: int,
    bootstrap_port: int | None,
    submit_task: bool,
) -> list[str]:
    """Build the real MeshWeaver CLI invocation for one independent node."""
    arguments = [
        python_executable,
        "-u",
        "-m",
        "meshweaver",
        "--role",
        "coordinator" if node_index == 1 else "worker",
        "--host",
        HOST,
        "--port",
        str(udp_port),
    ]

    if submit_task:
        numbers = [node_index, node_index + 1, node_index + 2]
        task_payload = json.dumps(
            {"numbers": numbers},
            separators=(",", ":"),
        )
        arguments.extend(["--submit-task", f"sum:{task_payload}"])

    if bootstrap_port is not None:
        arguments.extend(
            [
                "--peer-host",
                HOST,
                "--peer-port",
                str(bootstrap_port),
                "--ping",
            ]
        )

    return arguments


def open_node_window(
    project_root: Path,
    python_executable: str,
    node_index: int,
    udp_port: int,
    bootstrap_port: int | None,
    submit_task: bool,
    log_file: Path,
    web_dashboard_token: str | None = None,
    web_dashboard_port: int = 8765,
) -> LaunchedNode:
    """Open one visible CMD window and start its MeshWeaver process."""
    role = "Coordinator" if node_index == 1 else "Worker"
    name = f"MeshWeaver Node {node_index:02d} - {role}"
    arguments = build_node_arguments(
        python_executable,
        udp_port,
        node_index,
        bootstrap_port,
        submit_task,
    )
    if node_index == 1 and web_dashboard_token:
        arguments.extend(
            ["--web-dashboard", "--dashboard-port", str(web_dashboard_port)]
        )
    command_line = subprocess.list2cmdline(arguments)
    cmd_command = f'cmd.exe /d /s /k "title {name} && {command_line}"'

    environment = os.environ.copy()
    source_path = str(project_root / "src")
    existing_pythonpath = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        source_path
        if not existing_pythonpath
        else source_path + os.pathsep + existing_pythonpath
    )
    environment["PYTHONUNBUFFERED"] = "1"
    environment["MESHWEAVER_LOG_FILE"] = str(log_file)
    if node_index == 1 and web_dashboard_token:
        environment["MESHWEAVER_DASHBOARD_TOKEN"] = web_dashboard_token

    # Pass the raw command string so CMD receives its nested quotes unchanged.
    process = subprocess.Popen(
        cmd_command,
        cwd=project_root,
        env=environment,
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )
    return LaunchedNode(name, udp_port, process, log_file)


def stop_node_windows(nodes: list[LaunchedNode]) -> None:
    """Stop each CMD process and its Python child process tree."""
    for node in nodes:
        if node.process.poll() is not None:
            continue
        try:
            subprocess.run(
                [
                    "taskkill",
                    "/PID",
                    str(node.process.pid),
                    "/T",
                    "/F",
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            node.process.terminate()


def write_session_file(nodes: list[LaunchedNode]) -> None:
    """Record only the CMD process IDs owned by this launcher session."""
    payload = {
        "pids": [node.process.pid for node in nodes if node.process.poll() is None],
        "udp_ports": [node.udp_port for node in nodes],
        "log_dir": str(nodes[0].log_file.parent) if nodes else None,
        "log_files": [str(node.log_file) for node in nodes],
        "project_root": str(Path(__file__).resolve().parent),
    }
    SESSION_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def clear_session_file() -> None:
    try:
        SESSION_FILE.unlink()
    except FileNotFoundError:
        pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Launch a local MeshWeaver peer network with one interactive CMD "
            "dashboard per node."
        )
    )
    parser.add_argument(
        "--nodes",
        type=int,
        default=DEFAULT_NODES,
        help=f"Number of node windows (default: {DEFAULT_NODES}; range: 3-32).",
    )
    parser.add_argument(
        "--startup-timeout",
        type=float,
        default=DEFAULT_STARTUP_TIMEOUT,
        help="Seconds to wait for each node to bind its UDP port.",
    )
    parser.add_argument(
        "--no-tasks",
        action="store_true",
        help="Start dashboards and peer networking without submitting demo sum tasks.",
    )
    parser.add_argument(
        "--web-dashboard",
        action="store_true",
        help="Enable the authenticated browser Control Center on Node 01.",
    )
    parser.add_argument(
        "--dashboard-port",
        type=int,
        default=8765,
        help="Browser Control Center port on Node 01 (default: 8765).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically launch the default web browser for --web-dashboard.",
    )
    return parser.parse_args()


def main() -> int:
    """Launch the requested local cluster and supervise its CMD windows."""
    if os.name != "nt":
        print("ERROR: This launcher requires Windows CMD.", file=sys.stderr)
        return 2

    args = parse_args()
    if not MIN_NODES <= args.nodes <= MAX_NODES:
        print(
            f"ERROR: --nodes must be between {MIN_NODES} and {MAX_NODES}.",
            file=sys.stderr,
        )
        return 2
    if args.startup_timeout <= 0:
        print("ERROR: --startup-timeout must be positive.", file=sys.stderr)
        return 2

    project_root = Path(__file__).resolve().parent
    if not (project_root / "pyproject.toml").is_file():
        print("ERROR: Could not find project pyproject.toml.", file=sys.stderr)
        return 2

    python_executable = select_python(project_root)
    ports = reserve_udp_ports(args.nodes)
    log_dir = Path(tempfile.mkdtemp(prefix="meshweaver-10-node-logs-"))
    launched: list[LaunchedNode] = []
    web_token: str | None = None
    if args.web_dashboard:
        import secrets

        web_token = os.environ.get("MESHWEAVER_DASHBOARD_TOKEN")
        if not web_token or len(web_token.encode("utf-8")) < 32:
            web_token = secrets.token_urlsafe(32)

    print("MESHWEAVER 10-NODE INTERACTIVE CLUSTER", flush=True)
    print(f"Project: {project_root}", flush=True)
    print(f"Python:  {python_executable}", flush=True)
    print(f"Nodes:   {args.nodes}", flush=True)
    print(f"Logs:    {log_dir}", flush=True)
    if web_token:
        print(
            f"Web UI:  http://{HOST}:{args.dashboard_port}  (Token: {web_token})",
            flush=True,
        )
    task_mode = "disabled" if args.no_tasks else "one sum task per node"
    print(f"Tasks:   {task_mode}", flush=True)
    print("Starting node windows...", flush=True)

    return_code = 0
    try:
        for index, udp_port in enumerate(ports, start=1):
            bootstrap_port = None if index == 1 else ports[0]
            node = open_node_window(
                project_root,
                python_executable,
                index,
                udp_port,
                bootstrap_port,
                submit_task=not args.no_tasks,
                log_file=log_dir / f"node-{index:02d}.log",
                web_dashboard_token=(web_token if index == 1 else None),
                web_dashboard_port=args.dashboard_port,
            )
            launched.append(node)
            wait_for_node_start(udp_port, args.startup_timeout)
            print(
                f"  {node.name}: UDP {HOST}:{udp_port} is listening"
                + (
                    " (bootstrap node)"
                    if bootstrap_port is None
                    else f" (bootstrapped through UDP {bootstrap_port})"
                ),
                flush=True,
            )
        write_session_file(launched)

        print("\nAll node processes have opened their own CMD dashboards.", flush=True)
        if web_token:
            dashboard_url = f"http://{HOST}:{args.dashboard_port}"
            print("\n=== MESHWEAVER BROWSER CONTROL CENTER ===", flush=True)
            print(f"URL:   {dashboard_url}", flush=True)
            print(f"Token: {web_token}", flush=True)
            print("=========================================\n", flush=True)
            if not args.no_browser:
                import webbrowser

                webbrowser.open(dashboard_url)
        print(
            "Allow the peer registry and DHT to converge; the dashboards refresh "
            "continuously.",
            flush=True,
        )
        print(
            "Press Ctrl+C in THIS launcher window to stop all node process trees. "
            "You can also close individual node windows.",
            flush=True,
        )

        while True:
            closed = [node for node in launched if node.process.poll() is not None]
            for node in closed:
                print(f"Window closed: {node.name}", flush=True)
                launched.remove(node)
            if not launched:
                print("All MeshWeaver node windows have closed.", flush=True)
                break
            time.sleep(1.0)

    except KeyboardInterrupt:
        print(
            "\nShutdown requested. Stopping all MeshWeaver node windows...",
            flush=True,
        )
    except (OSError, RuntimeError, TimeoutError) as exc:
        print(f"\nCLUSTER LAUNCH FAILED: {exc}", file=sys.stderr, flush=True)
        return_code = 1
    finally:
        stop_node_windows(launched)
        clear_session_file()

    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
