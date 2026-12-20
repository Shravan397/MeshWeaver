"""Professional subcommand CLI for operating MeshWeaver nodes and clusters."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import sys
import urllib.error
import urllib.request
from typing import Any

from meshweaver import __version__
from meshweaver.config import CONFIGURATION_PROFILES, NodeConfig
from meshweaver.runtime import MeshWeaverRuntime
from meshweaver.tasks.demo_workloads import build_workload_payload, public_workloads

SUBCOMMANDS = frozenset(
    {
        "start",
        "node",
        "peers",
        "tasks",
        "submit",
        "cluster",
        "dashboard",
        "health",
        "version",
    }
)


def _api_request(
    base_url: str,
    path: str,
    token: str,
    *,
    method: str = "GET",
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    url = base_url.rstrip("/") + path
    data = (
        json.dumps(body, separators=(",", ":")).encode("utf-8")
        if body is not None
        else None
    )
    headers = {"Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(detail)
            msg = err_json.get("error", detail)
        except json.JSONDecodeError:
            msg = detail or str(exc)
        raise RuntimeError(f"HTTP {exc.code}: {msg}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not connect to {url}: {exc.reason}") from exc


def _resolve_token(explicit: str | None) -> str:
    token = explicit or os.environ.get("MESHWEAVER_DASHBOARD_TOKEN")
    if not token:
        raise ValueError(
            "Dashboard API token is required (--token or MESHWEAVER_DASHBOARD_TOKEN)."
        )
    return token


def _add_node_runtime_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1", help="IP address to listen on.")
    parser.add_argument("--port", type=int, default=9000, help="UDP listening port.")
    parser.add_argument("--peer-host", help="Bootstrap peer host.")
    parser.add_argument("--peer-port", type=int, help="Bootstrap peer UDP port.")
    parser.add_argument(
        "--ping",
        action="store_true",
        help="Send an initial PING to the bootstrap peer.",
    )
    parser.add_argument(
        "--role",
        choices=("coordinator", "worker"),
        default="worker",
        help="Node display role.",
    )
    parser.add_argument(
        "--profile",
        choices=tuple(sorted(CONFIGURATION_PROFILES)),
        default="development",
        help="Deployment configuration profile.",
    )
    parser.add_argument(
        "--config-file",
        help="Optional JSON configuration file.",
    )
    parser.add_argument(
        "--submit-task",
        action="append",
        default=[],
        help="Submit a startup task as '<type>:<json_payload>'.",
    )
    parser.add_argument(
        "--web-dashboard",
        action="store_true",
        help="Start the authenticated browser dashboard.",
    )
    parser.add_argument(
        "--dashboard-port",
        type=int,
        default=8765,
        help="Loopback browser dashboard port (default: 8765).",
    )
    parser.add_argument(
        "--no-terminal-dashboard",
        action="store_true",
        help="Disable the live terminal dashboard.",
    )
    parser.add_argument(
        "--trusted-serialized-peer",
        action="append",
        default=[],
        metavar="NODE_ID,HOST,UDP_PORT",
        help="Authorize a peer for serialized task messages.",
    )
    parser.add_argument(
        "--peer-keys-file",
        help="JSON file mapping remote node IDs to shared HMAC keys.",
    )
    parser.add_argument("--tls-certfile", help="PEM certificate file for mutual TLS.")
    parser.add_argument("--tls-keyfile", help="PEM private key file for mutual TLS.")
    parser.add_argument("--tls-ca-file", help="PEM CA bundle for mutual TLS.")


def _parse_initial_tasks(raw_tasks: list[str]) -> list[tuple[str, dict[str, Any]]]:
    parsed: list[tuple[str, dict[str, Any]]] = []
    for item in raw_tasks:
        if ":" not in item:
            raise ValueError("--submit-task must follow '<task_type>:<json_payload>'")
        task_type, raw_json = item.split(":", maxsplit=1)
        payload = json.loads(raw_json)
        if not isinstance(payload, dict) or not task_type.strip():
            raise ValueError("Invalid --submit-task format")
        parsed.append((task_type.strip(), payload))
    return parsed


def _build_config_from_args(args: argparse.Namespace) -> NodeConfig:
    if (args.peer_host is None) != (args.peer_port is None):
        raise ValueError("--peer-host and --peer-port must be provided together.")
    if args.ping and args.peer_host is None:
        raise ValueError("--ping requires --peer-host and --peer-port.")

    trusted_peers: list[tuple[str, str, int]] = []
    for entry in args.trusted_serialized_peer:
        parts = [part.strip() for part in entry.split(",")]
        if len(parts) != 3 or not all(parts):
            raise ValueError(
                "--trusted-serialized-peer must follow 'NODE_ID,HOST,UDP_PORT'"
            )
        trusted_peers.append((parts[0], parts[1], int(parts[2])))

    peer_keys: dict[str, str] = {}
    if args.peer_keys_file:
        with open(args.peer_keys_file, encoding="utf-8") as fh:
            peer_keys = json.load(fh)

    if args.config_file:
        return NodeConfig.from_json_file(args.config_file)

    bootstrap = (
        [(args.peer_host, args.peer_port)]
        if args.peer_host is not None and args.peer_port is not None
        else []
    )
    return NodeConfig.from_profile(
        args.profile,
        listen_host=args.host,
        listen_port=args.port,
        bootstrap_peers=bootstrap,
        trusted_serialized_peers=trusted_peers,
        peer_signing_keys=peer_keys,
        tls_certfile=args.tls_certfile,
        tls_keyfile=args.tls_keyfile,
        tls_ca_file=args.tls_ca_file,
        role=args.role,
    )


async def _run_runtime_until_interrupted(runtime: MeshWeaverRuntime) -> None:
    await runtime.start()
    try:
        await asyncio.Event().wait()
    finally:
        await runtime.stop()


def build_subcommand_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meshweaver",
        description="MeshWeaver decentralized peer-to-peer task broker CLI.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # start
    start_p = subparsers.add_parser("start", help="Start a MeshWeaver node.")
    _add_node_runtime_args(start_p)

    # node start / node status
    node_p = subparsers.add_parser("node", help="Manage or inspect a node.")
    node_sub = node_p.add_subparsers(dest="node_action", required=True)
    node_start_p = node_sub.add_parser("start", help="Start a MeshWeaver node.")
    _add_node_runtime_args(node_start_p)
    node_status_p = node_sub.add_parser(
        "status", help="Query a running node's control API."
    )
    node_status_p.add_argument("--api-url", default="http://127.0.0.1:8765")
    node_status_p.add_argument("--token")
    node_status_p.add_argument("--json", action="store_true")

    # peers
    peers_p = subparsers.add_parser("peers", help="List known cluster peers.")
    peers_p.add_argument("--api-url", default="http://127.0.0.1:8765")
    peers_p.add_argument("--token")
    peers_p.add_argument("--json", action="store_true")

    # tasks
    tasks_p = subparsers.add_parser("tasks", help="List tasks on a running node.")
    tasks_p.add_argument("--api-url", default="http://127.0.0.1:8765")
    tasks_p.add_argument("--token")
    tasks_p.add_argument("--json", action="store_true")

    # submit
    submit_p = subparsers.add_parser(
        "submit",
        help="Submit a validated workload task to a running node.",
    )
    submit_p.add_argument("workload", choices=[w["name"] for w in public_workloads()])
    submit_p.add_argument("--args", default="[]", help="JSON array of positional args.")
    submit_p.add_argument("--kwargs", default="{}", help="JSON object of keyword args.")
    submit_p.add_argument("--name", help="Optional human-readable task name.")
    submit_p.add_argument("--timeout", type=float, help="Execution timeout seconds.")
    submit_p.add_argument("--worker", help="Optional preferred remote worker ID.")
    submit_p.add_argument("--api-url", default="http://127.0.0.1:8765")
    submit_p.add_argument("--token")
    submit_p.add_argument("--json", action="store_true")

    # dashboard
    dash_p = subparsers.add_parser(
        "dashboard",
        help="Start a node with the authenticated browser dashboard enabled.",
    )
    _add_node_runtime_args(dash_p)

    # cluster
    cluster_p = subparsers.add_parser(
        "cluster",
        help="Launch or stop the local 10-node cluster.",
    )
    cluster_p.add_argument("action", choices=("start", "stop", "verify"))
    cluster_p.add_argument("--nodes", type=int, default=10)
    cluster_p.add_argument("--no-tasks", action="store_true")
    cluster_p.add_argument("--with-web-dashboard", action="store_true")

    # health
    health_p = subparsers.add_parser(
        "health", help="Check health of a running MeshWeaver node."
    )
    health_p.add_argument("--api-url", default="http://127.0.0.1:8765")
    health_p.add_argument("--token")
    health_p.add_argument("--json", action="store_true")

    # version
    subparsers.add_parser("version", help="Print MeshWeaver version.")

    return parser


def run_subcommand(argv: list[str]) -> int:
    """Execute a modern MeshWeaver subcommand and return a POSIX exit code."""
    parser = build_subcommand_parser()
    args = parser.parse_args(argv)

    if args.command == "version":
        print(f"MeshWeaver {__version__}")
        return 0

    if args.command in {"start", "dashboard"} or (
        args.command == "node" and args.node_action == "start"
    ):
        try:
            config = _build_config_from_args(args)
            initial_tasks = _parse_initial_tasks(args.submit_task)
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"Configuration error: {exc}", file=sys.stderr)
            return 2

        enable_web = args.web_dashboard or args.command == "dashboard"
        token = os.environ.get("MESHWEAVER_DASHBOARD_TOKEN")
        if enable_web and (not token or len(token.encode("utf-8")) < 32):
            token = secrets.token_urlsafe(32)
            print(
                f"Generated browser dashboard token (save to connect): {token}",
                flush=True,
            )

        runtime = MeshWeaverRuntime(
            config,
            send_ping=args.ping,
            initial_tasks=initial_tasks,
            web_dashboard_token=(token if enable_web else None),
            web_dashboard_port=args.dashboard_port,
            enable_terminal_dashboard=not args.no_terminal_dashboard,
        )
        try:
            asyncio.run(_run_runtime_until_interrupted(runtime))
        except KeyboardInterrupt:
            print("\nShutdown requested by user.")
        return 0

    if args.command == "cluster":
        import subprocess
        from pathlib import Path

        root = Path(__file__).resolve().parents[3]
        if args.action == "start":
            cmd = [
                sys.executable,
                str(root / "launch_10_node_dashboards.py"),
                "--nodes",
                str(args.nodes),
            ]
            if args.no_tasks:
                cmd.append("--no-tasks")
            if args.with_web_dashboard:
                cmd.append("--web-dashboard")
            return subprocess.call(cmd, cwd=root)
        if args.action == "stop":
            return subprocess.call(
                [sys.executable, str(root / "scripts" / "dev" / "stop_cluster.py")],
                cwd=root,
            )
        return subprocess.call(
            [
                sys.executable,
                str(root / "scripts" / "dev" / "verify_10_node_cluster.py"),
                "--nodes",
                str(args.nodes),
            ],
            cwd=root,
        )

    # API-querying subcommands: node status, peers, tasks, submit, health
    try:
        token = _resolve_token(args.token)
        if args.command == "node" and args.node_action == "status":
            data = _api_request(args.api_url, "/api/state", token)
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                print(f"Node:   {data['node_id']} ({data.get('role', 'worker')})")
                known = len(data["peers"])
                eligible = len(data["eligible_workers"])
                print(f"Peers:  {known} known ({eligible} eligible)")
                print(f"Tasks:  {data['stats']}")
            return 0

        if args.command == "peers":
            data = _api_request(args.api_url, "/api/nodes", token)
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                for peer in data.get("nodes", []):
                    print(
                        f"{peer['node_id']:<16} {peer['status']:<10} "
                        f"{peer.get('endpoint', '-'):<22} CPU={peer.get('cpu_percent')}"
                    )
            return 0

        if args.command == "tasks":
            data = _api_request(args.api_url, "/api/state", token)
            if args.json:
                print(json.dumps(data.get("tasks", []), indent=2))
            else:
                for task in data.get("tasks", []):
                    print(
                        f"{task['task_id']}  {task['task_type']:<16} "
                        f"{task['status']:<10} worker={task.get('worker_id') or '-'}"
                    )
            return 0

        if args.command == "submit":
            pos_args = json.loads(args.args)
            kw_args = json.loads(args.kwargs)
            build_workload_payload(args.workload, pos_args, kw_args)
            body: dict[str, Any] = {
                "workload": args.workload,
                "args": pos_args,
                "kwargs": kw_args,
                "worker_id": args.worker,
            }
            if args.name:
                body["name"] = args.name
            if args.timeout is not None:
                body["timeout_seconds"] = args.timeout
            created = _api_request(
                args.api_url, "/api/tasks", token, method="POST", body=body
            )
            if args.json:
                print(json.dumps(created, indent=2))
            else:
                print(
                    f"Submitted task {created['task_id']} (status={created['status']})"
                )
            return 0

        if args.command == "health":
            data = _api_request(args.api_url, "/api/system", token)
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                print(
                    f"Status: OK | Node: {data['node_id']} | "
                    f"Uptime: {data['uptime_seconds']}s"
                )
            return 0
    except (ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 1
