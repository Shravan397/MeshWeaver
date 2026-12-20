"""Modern, dependency-free live terminal dashboard for MeshWeaver."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
from collections import deque
from collections.abc import Iterable
from typing import Any

WIDTH = 100
MAX_PEER_ROWS = 6
MAX_TASK_ROWS = 7
MAX_EVENT_ROWS = 6

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
BLUE = "\033[34m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"


def _display(value: Any, default: str = "N/A") -> str:
    """Convert a value to readable terminal text."""
    if value is None:
        return default
    return str(getattr(value, "value", value))


def _short(value: Any, limit: int = 18) -> str:
    """Keep table columns readable."""
    text = _display(value)

    if len(text) <= limit:
        return text

    if limit <= 3:
        return text[:limit]

    return text[: limit - 3] + "..."


def _fit(value: Any, width: int) -> str:
    """Return text padded or shortened to an exact column width."""
    return _short(value, width).ljust(width)


def _age(last_seen: float | None) -> str:
    """Format a peer's last-seen timestamp."""
    if not last_seen:
        return "Never"

    seconds = max(0.0, time.time() - last_seen)

    if seconds < 60:
        return f"{seconds:.0f}s ago"

    if seconds < 3600:
        return f"{seconds / 60:.0f}m ago"

    return f"{seconds / 3600:.1f}h ago"


def _percent(value: Any) -> str:
    """Format a percentage value."""
    if value is None:
        return "N/A"

    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return "N/A"


def _meter(value: Any, width: int = 12) -> str:
    """Build a compact ASCII resource usage meter."""
    if value is None:
        return "[" + ("?" * width) + "]"

    try:
        percentage = max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        return "[" + ("?" * width) + "]"

    filled = round(width * percentage / 100)
    return "[" + ("#" * filled) + ("-" * (width - filled)) + "]"


def _paint(value: str, color: str, enabled: bool) -> str:
    """Apply ANSI color when the terminal supports it."""
    if not enabled:
        return value

    return f"{color}{value}{RESET}"


def _status(value: Any, color: bool = False) -> str:
    """Format a status with an optional color."""
    status = _display(value).upper()

    if status in {"ACTIVE", "COMPLETED"}:
        return _paint(status, GREEN, color)

    if status == "RUNNING":
        return _paint(status, BLUE, color)

    if status in {"PENDING", "INACTIVE"}:
        return _paint(status, YELLOW, color)

    if status == "FAILED":
        return _paint(status, RED, color)

    return status


def _result_summary(task_executor: Any, task_id: str) -> str:
    """Return a short result summary when one is available."""
    get_result = getattr(task_executor, "get_result", None)

    if not callable(get_result):
        return "-"

    try:
        result = get_result(task_id)
    except Exception:
        return "-"

    if not isinstance(result, dict):
        return "-"

    if result.get("error"):
        return _short(result["error"], 20)

    value = result.get("result")

    # TaskExecutor stores ordinary and serialized task results under "output".
    if value is None:
        value = result.get("output")

    if value is None:
        return "-"

    if isinstance(value, dict):
        return _short(value, 20)

    return _short(value, 20)


def _section(title: str) -> str:
    """Format a section heading."""
    return f"  {title}\n  " + "-" * (WIDTH - 4)


def _recent_event_text(event: str) -> str:
    """Remove excess whitespace and keep event rows compact."""
    return " ".join(str(event).split())


def render_dashboard(
    *,
    node: Any,
    config: Any,
    peer_registry: Any,
    cpu_state: dict[str, Any],
    resource_state: dict[str, Any],
    dht: Any,
    task_executor: Any,
    udp_address: tuple[str, int] | None,
    tcp_server: Any,
    recent_events: Iterable[str] | None = None,
    color: bool = False,
    started_at: float | None = None,
) -> str:
    """Build a compact dashboard from the current runtime objects."""
    peers = peer_registry.get_all_peers()

    active_peers = [peer for peer in peers if _display(peer.status).upper() == "ACTIVE"]

    inactive_peers = len(peers) - len(active_peers)

    snapshot = resource_state.get("snapshot")

    local_cpu = cpu_state.get("cpu_percent")
    local_ram = getattr(snapshot, "ram_percent", None)
    ram_total = getattr(snapshot, "ram_total_mb", None)
    ram_available = getattr(snapshot, "ram_available_mb", None)

    routing_peers = []

    if dht is not None:
        routing_peers = dht.routing_table.get_all_peers()

    tasks = task_executor.task_queue.get_all_tasks()

    task_counts = {
        "PENDING": 0,
        "RUNNING": 0,
        "COMPLETED": 0,
        "FAILED": 0,
    }

    for task in tasks:
        task_status = _display(task.status).upper()

        if task_status in task_counts:
            task_counts[task_status] += 1

    assigned_peers = getattr(task_executor, "_assigned_peers", {})
    attempts = getattr(task_executor, "_assignment_attempts", {})

    node_id = getattr(node, "node_id", "Unknown")

    if udp_address:
        udp_text = f"{udp_address[0]}:{udp_address[1]}"
    else:
        udp_text = f"{config.listen_host}:{config.listen_port}"

    tcp_address = getattr(tcp_server, "address", None)

    if tcp_address:
        tcp_text = f"{tcp_address[0]}:{tcp_address[1]}"
    else:
        tcp_text = "Not available"

    now = time.strftime("%H:%M:%S")
    role = _display(getattr(config, "role", "worker")).upper()
    uptime = "N/A"
    if started_at is not None:
        uptime_seconds = max(0.0, time.time() - started_at)
        hours, remainder = divmod(int(uptime_seconds), 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    lines = [
        _paint(
            " MESHWEAVER",
            CYAN + BOLD,
            color,
        )
        + _paint(
            "  /  DISTRIBUTED NODE MONITOR",
            BOLD,
            color,
        ),
        f"  {now}  |  NODE RUNNING  |  UPTIME {uptime}  |  Refresh: 1s",
        "=" * WIDTH,
        f"  {_paint(role + ' NODE', CYAN, color):<{WIDTH - 3}}",
        f"  NODE  {_short(node_id, 34)}",
        f"  UDP   {udp_text:<42} TCP   {tcp_text}",
        "-" * WIDTH,
        (
            f"  PEERS  {len(active_peers)} active / {len(peers)} known"
            f"  ({inactive_peers} inactive)"
            f"     TASKS  {task_counts['PENDING']} pending"
            f" | {task_counts['RUNNING']} running"
            f" | {task_counts['COMPLETED']} done"
            f" | {task_counts['FAILED']} failed"
        ),
        (
            f"  DHT    {len(routing_peers)} routing entries"
            f"     SYNC  "
            f"{'AVAILABLE' if dht is not None else 'NOT INITIALIZED'}"
        ),
        "=" * WIDTH,
        _section("LOCAL RESOURCES"),
        (
            f"  CPU  {_meter(local_cpu)}  {_percent(local_cpu):>7}"
            f"       RAM  {_meter(local_ram)}  {_percent(local_ram):>7}"
        ),
        (
            f"  Memory: {ram_available:.1f} MB available / {ram_total:.1f} MB total"
            if ram_available is not None and ram_total is not None
            else "  Memory: N/A"
        ),
        "",
        _section("PEER NETWORK"),
        (
            f"  {'NODE ID':<22} {'ENDPOINT':<23} "
            f"{'STATUS':<10} {'CPU':>7} {'RAM':>7} {'SEEN':>10}"
        ),
    ]

    if peers:
        for peer in peers[:MAX_PEER_ROWS]:
            endpoint = f"{peer.host}:{peer.port}"

            peer_status = _status(peer.status, color)

            lines.append(
                f"  {_fit(peer.node_id, 22)} "
                f"{_fit(endpoint, 23)} "
                f"{peer_status:<10} "
                f"{_percent(peer.cpu_percent):>7} "
                f"{_percent(peer.ram_percent):>7} "
                f"{_age(peer.last_seen):>10}"
            )

        if len(peers) > MAX_PEER_ROWS:
            lines.append(f"  ... {len(peers) - MAX_PEER_ROWS} more peers")
    else:
        lines.append("  No peers discovered yet.")

    lines.extend(
        [
            "",
            _section("TASK EXECUTION"),
            (
                f"  {'TASK ID':<14} {'TYPE':<16} {'STATUS':<12} "
                f"{'WORKER':<18} {'TRY':>4}  {'RESULT':<20}"
            ),
        ]
    )

    if tasks:
        for task in tasks[-MAX_TASK_ROWS:]:
            task_id = str(task.task_id)
            worker = assigned_peers.get(task_id)
            if worker is None:
                get_result = getattr(task_executor, "get_result", None)
                result = get_result(task_id) if callable(get_result) else None
                worker = (
                    result.get("worker_id", "-") if isinstance(result, dict) else "-"
                )
            attempt = attempts.get(task_id, 0)

            task_status = _status(task.status, color)
            result = _result_summary(task_executor, task_id)

            lines.append(
                f"  {_fit(task_id, 14)} "
                f"{_fit(task.task_type, 16)} "
                f"{task_status:<12} "
                f"{_fit(worker, 18)} "
                f"{attempt:>4}  "
                f"{_fit(result, 20)}"
            )

        if len(tasks) > MAX_TASK_ROWS:
            lines.append(f"  Showing latest {MAX_TASK_ROWS} of {len(tasks)} tasks.")
    else:
        lines.append("  No tasks submitted to this node yet.")

    lines.extend(
        [
            "",
            _section("RECENT EVENTS"),
        ]
    )

    events = [_recent_event_text(event) for event in (recent_events or [])]

    if events:
        for event in events[-MAX_EVENT_ROWS:]:
            lines.append(f"  {_short(event, WIDTH - 4)}")
    else:
        lines.append("  Waiting for network and task activity...")

    lines.extend(
        [
            "",
            "=" * WIDTH,
            "  MeshWeaver  |  Distributed computing, connected.",
        ]
    )

    return "\n".join(lines)


class _RecentEventHandler(logging.Handler):
    """Capture useful log events for the dashboard."""

    _IGNORED_MESSAGES = (
        "heartbeat successful",
        "resource update from",
        "dht lookup completed",
        "pong received",
        "pong sent",
    )

    def __init__(self, events: deque[str]) -> None:
        super().__init__(level=logging.INFO)
        self.events = events

    def emit(self, record: logging.LogRecord) -> None:
        """Store a concise event, ignoring high-frequency noise."""
        try:
            message = record.getMessage()
            lowered = message.lower()

            if any(ignored in lowered for ignored in self._IGNORED_MESSAGES):
                return

            timestamp = time.strftime(
                "%H:%M:%S",
                time.localtime(record.created),
            )

            event = f"{timestamp}  {record.levelname:<7} {message}"

            if record.exc_info:
                event += " (exception)"

            self.events.append(_recent_event_text(event))

        except Exception:
            self.handleError(record)


def _enable_windows_virtual_terminal(
    stdout: Any,
) -> tuple[int, int] | None:
    """Enable ANSI escape processing for an interactive Windows console."""
    if sys.platform != "win32":
        return None

    try:
        import ctypes
        import msvcrt
        from ctypes import wintypes

        handle = msvcrt.get_osfhandle(stdout.fileno())
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        mode = wintypes.DWORD()

        if not kernel32.GetConsoleMode(
            wintypes.HANDLE(handle),
            ctypes.byref(mode),
        ):
            return None

        original_mode = mode.value
        enable_virtual_terminal = 0x0004

        if original_mode & enable_virtual_terminal:
            return None

        if not kernel32.SetConsoleMode(
            wintypes.HANDLE(handle),
            wintypes.DWORD(original_mode | enable_virtual_terminal),
        ):
            return None

        return handle, original_mode

    except (AttributeError, OSError, ValueError):
        return None


def _restore_windows_console_mode(
    console_state: tuple[int, int] | None,
) -> None:
    """Restore the Windows console mode after dashboard shutdown."""
    if console_state is None:
        return

    try:
        import ctypes
        from ctypes import wintypes

        handle, original_mode = console_state
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        kernel32.SetConsoleMode(
            wintypes.HANDLE(handle),
            wintypes.DWORD(original_mode),
        )

    except (AttributeError, OSError, ValueError):
        pass


async def run_dashboard(
    *,
    node: Any,
    config: Any,
    peer_registry: Any,
    cpu_state: dict[str, Any],
    resource_state: dict[str, Any],
    dht: Any,
    task_executor: Any,
    udp_address: tuple[str, int] | None,
    tcp_server: Any,
    refresh_interval: float = 1.0,
    started_at: float | None = None,
) -> None:
    """Run the dashboard without blocking the asyncio event loop."""
    stdout = sys.stdout

    is_interactive = bool(getattr(stdout, "isatty", lambda: False)())

    console_state = _enable_windows_virtual_terminal(stdout) if is_interactive else None

    events: deque[str] = deque(maxlen=MAX_EVENT_ROWS)

    event_handler = _RecentEventHandler(events)
    root_logger = logging.getLogger()

    muted_handlers: list[tuple[logging.Handler, int]] = []

    root_logger.addHandler(event_handler)

    if is_interactive:
        for handler in root_logger.handlers:
            if (
                isinstance(handler, logging.StreamHandler)
                and not isinstance(handler, logging.FileHandler)
                and handler is not event_handler
            ):
                muted_handlers.append((handler, handler.level))
                handler.setLevel(logging.CRITICAL + 1)

        stdout.write("\033[?25l")
        stdout.flush()

    try:
        while True:
            try:
                dashboard = render_dashboard(
                    node=node,
                    config=config,
                    peer_registry=peer_registry,
                    cpu_state=cpu_state,
                    resource_state=resource_state,
                    dht=dht,
                    task_executor=task_executor,
                    udp_address=udp_address,
                    tcp_server=tcp_server,
                    recent_events=events,
                    color=is_interactive,
                    started_at=started_at,
                )

                def write_dashboard() -> None:
                    if is_interactive:
                        if sys.platform == "win32":
                            os.system("cls")
                        else:
                            stdout.write("\033[H\033[2J")

                    stdout.write(dashboard)
                    stdout.write("\n")
                    stdout.flush()

                await asyncio.to_thread(write_dashboard)

            except Exception as exc:
                error_event = (
                    f"{time.strftime('%H:%M:%S')}  ERROR   "
                    f"Dashboard refresh failed: {exc}"
                )
                events.append(error_event)

                if not is_interactive:
                    stdout.write(error_event + "\n")
                    stdout.flush()
                    return

            # A redirected output stream should receive one snapshot,
            # not an endless sequence of repeated dashboards.
            if not is_interactive:
                return

            await asyncio.sleep(refresh_interval)

    finally:
        root_logger.removeHandler(event_handler)
        event_handler.close()

        for handler, original_level in muted_handlers:
            handler.setLevel(original_level)

        try:
            if is_interactive:
                stdout.write(RESET + "\033[?25h")
                stdout.flush()
        finally:
            _restore_windows_console_mode(console_state)
