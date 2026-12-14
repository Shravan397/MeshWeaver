import asyncio
import ctypes
import io
import logging
import sys
import threading
import time
from collections import deque
from enum import Enum
from types import SimpleNamespace

import pytest

from meshweaver.cli import dashboard


class SampleStatus(Enum):
    ACTIVE = "ACTIVE"
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class InteractiveOutput(io.StringIO):
    """StringIO that behaves like an interactive terminal."""

    def isatty(self):
        return True


def make_peer(
    node_id="peer-123",
    status=SampleStatus.ACTIVE,
):
    return SimpleNamespace(
        node_id=node_id,
        host="127.0.0.1",
        port=9001,
        status=status,
        cpu_percent=12.5,
        ram_percent=45.5,
        last_seen=time.time(),
    )


def make_task(task_id, status):
    return SimpleNamespace(
        task_id=task_id,
        task_type="compute",
        status=status,
    )


def make_dashboard_objects():
    peer = make_peer()

    tasks = [
        make_task("task-pending", SampleStatus.PENDING),
        make_task("task-running", SampleStatus.RUNNING),
        make_task("task-completed", SampleStatus.COMPLETED),
        make_task("task-failed", SampleStatus.FAILED),
    ]

    node = SimpleNamespace(node_id="local-node-123")

    config = SimpleNamespace(
        listen_host="127.0.0.1",
        listen_port=9000,
    )

    peer_registry = SimpleNamespace(
        get_all_peers=lambda: [peer],
    )

    snapshot = SimpleNamespace(
        ram_percent=35.5,
        ram_total_mb=8192.0,
        ram_available_mb=4096.0,
    )

    cpu_state = {"cpu_percent": 25.5}
    resource_state = {"snapshot": snapshot}

    dht = SimpleNamespace(
        routing_table=SimpleNamespace(
            get_all_peers=lambda: [peer],
        )
    )

    task_executor = SimpleNamespace(
        task_queue=SimpleNamespace(
            get_all_tasks=lambda: tasks,
        ),
        _assigned_peers={"task-running": "peer-123"},
        _assignment_attempts={"task-running": 2},
        get_result=lambda task_id: None,
    )

    tcp_server = SimpleNamespace(
        address=("127.0.0.1", 9100),
    )

    return {
        "node": node,
        "config": config,
        "peer_registry": peer_registry,
        "cpu_state": cpu_state,
        "resource_state": resource_state,
        "dht": dht,
        "task_executor": task_executor,
        "udp_address": ("127.0.0.1", 9000),
        "tcp_server": tcp_server,
    }


def test_display_handles_none_and_enum():
    assert dashboard._display(None) == "N/A"
    assert dashboard._display(SampleStatus.ACTIVE) == "ACTIVE"
    assert dashboard._display("RUNNING") == "RUNNING"


def test_short_limits_long_values():
    assert dashboard._short("short") == "short"
    assert (
        dashboard._short(
            "this-is-a-very-long-value",
            10,
        )
        == "this-is..."
    )

    assert dashboard._short(None) == "N/A"


def test_percent_formats_values():
    assert dashboard._percent(25.55) == "25.6%"
    assert dashboard._percent(0) == "0.0%"
    assert dashboard._percent(None) == "N/A"
    assert dashboard._percent("invalid") == "N/A"


def test_meter_formats_values():
    assert dashboard._meter(100) == "[############]"
    assert dashboard._meter(0) == "[------------]"
    assert dashboard._meter(None) == "[????????????]"


def test_age_handles_missing_timestamp():
    assert dashboard._age(None) == "Never"
    assert dashboard._age(0) == "Never"


def test_age_formats_recent_timestamp(monkeypatch):
    monkeypatch.setattr(
        dashboard.time,
        "time",
        lambda: 1100.0,
    )

    assert dashboard._age(1070.0) == "30s ago"
    assert dashboard._age(1000.0) == "2m ago"
    assert dashboard._age(0.1) == "18m ago"


def test_status_formatting():
    assert dashboard._status(SampleStatus.ACTIVE) == "ACTIVE"
    assert dashboard._status(SampleStatus.FAILED) == "FAILED"


def test_render_dashboard_shows_node_information():
    objects = make_dashboard_objects()

    output = dashboard.render_dashboard(**objects)

    assert "MESHWEAVER" in output
    assert "DISTRIBUTED NODE MONITOR" in output
    assert "local-node-123" in output
    assert "127.0.0.1:9000" in output
    assert "127.0.0.1:9100" in output
    assert "NODE RUNNING" in output


def test_render_dashboard_shows_peer_information():
    objects = make_dashboard_objects()

    output = dashboard.render_dashboard(**objects)

    assert "PEER NETWORK" in output
    assert "1 active / 1 known" in output
    assert "peer-123" in output
    assert "127.0.0.1:9001" in output
    assert "ACTIVE" in output
    assert "12.5%" in output
    assert "45.5%" in output


def test_render_dashboard_shows_resource_information():
    objects = make_dashboard_objects()

    output = dashboard.render_dashboard(**objects)

    assert "LOCAL RESOURCES" in output
    assert "25.5%" in output
    assert "35.5%" in output
    assert "4096.0 MB available" in output
    assert "8192.0 MB total" in output


def test_render_dashboard_shows_task_counts():
    objects = make_dashboard_objects()

    output = dashboard.render_dashboard(**objects)

    assert "TASK EXECUTION" in output
    assert "1 pending" in output
    assert "1 running" in output
    assert "1 done" in output
    assert "1 failed" in output


def test_render_dashboard_shows_task_details():
    objects = make_dashboard_objects()

    output = dashboard.render_dashboard(**objects)

    assert "task-pending" in output
    assert "task-running" in output
    assert "task-completed" in output
    assert "task-failed" in output
    assert "compute" in output
    assert "peer-123" in output


def test_render_dashboard_shows_task_result():
    objects = make_dashboard_objects()

    objects["task_executor"].get_result = lambda task_id: {
        "status": "COMPLETED",
        "output": {"sum": 6},
    }

    output = dashboard.render_dashboard(**objects)

    assert "sum" in output


def test_render_dashboard_retains_completed_task_worker():
    objects = make_dashboard_objects()
    objects["task_executor"].get_result = lambda task_id: (
        {"worker_id": "worker-finished", "output": 60}
        if task_id == "task-completed"
        else None
    )

    output = dashboard.render_dashboard(**objects)

    assert "worker-finished" in output


def test_render_dashboard_shows_dht_information():
    objects = make_dashboard_objects()

    output = dashboard.render_dashboard(**objects)

    assert "DHT" in output
    assert "1 routing entries" in output
    assert "AVAILABLE" in output


def test_render_dashboard_shows_recent_events():
    objects = make_dashboard_objects()

    output = dashboard.render_dashboard(
        **objects,
        recent_events=[
            "20:10:00 INFO Peer discovered",
            "20:10:01 INFO Task dispatched",
            "20:10:02 INFO Task result accepted",
        ],
    )

    assert "RECENT EVENTS" in output
    assert "Peer discovered" in output
    assert "Task dispatched" in output
    assert "Task result accepted" in output


def test_render_dashboard_handles_empty_state():
    objects = make_dashboard_objects()

    objects["peer_registry"] = SimpleNamespace(
        get_all_peers=lambda: [],
    )

    objects["resource_state"] = {"snapshot": None}
    objects["cpu_state"] = {"cpu_percent": None}
    objects["dht"] = None

    objects["task_executor"] = SimpleNamespace(
        task_queue=SimpleNamespace(
            get_all_tasks=lambda: [],
        ),
        _assigned_peers={},
        _assignment_attempts={},
    )

    output = dashboard.render_dashboard(**objects)

    assert "No peers discovered yet." in output
    assert "No tasks submitted to this node yet." in output
    assert "N/A" in output
    assert "NOT INITIALIZED" in output


def test_render_dashboard_handles_missing_tcp_address():
    objects = make_dashboard_objects()
    objects["tcp_server"] = SimpleNamespace(address=None)

    output = dashboard.render_dashboard(**objects)

    assert "Not available" in output


def test_render_dashboard_limits_peer_rows():
    objects = make_dashboard_objects()

    peers = [make_peer(node_id=f"peer-{index}") for index in range(15)]

    objects["peer_registry"] = SimpleNamespace(
        get_all_peers=lambda: peers,
    )

    output = dashboard.render_dashboard(**objects)

    assert "9 more peers" in output
    assert "peer-14" not in output


def test_render_dashboard_limits_task_rows():
    objects = make_dashboard_objects()

    tasks = [
        make_task(
            f"task-{index}",
            SampleStatus.PENDING,
        )
        for index in range(15)
    ]

    objects["task_executor"] = SimpleNamespace(
        task_queue=SimpleNamespace(
            get_all_tasks=lambda: tasks,
        ),
        _assigned_peers={},
        _assignment_attempts={},
    )

    output = dashboard.render_dashboard(**objects)

    assert "Showing latest 7 of 15 tasks." in output
    assert "task-14" in output
    assert "task-0 " not in output


def test_recent_event_handler_captures_useful_events():
    events = deque(maxlen=6)
    handler = dashboard._RecentEventHandler(events)

    record = logging.LogRecord(
        name="meshweaver",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Task dispatched to peer",
        args=(),
        exc_info=None,
    )

    handler.emit(record)

    assert len(events) == 1
    assert "Task dispatched to peer" in events[0]


def test_recent_event_handler_ignores_noisy_events():
    events = deque(maxlen=6)
    handler = dashboard._RecentEventHandler(events)

    record = logging.LogRecord(
        name="meshweaver",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Heartbeat successful with peer",
        args=(),
        exc_info=None,
    )

    handler.emit(record)

    assert len(events) == 0


def test_run_dashboard_prints_one_snapshot_when_not_interactive(
    monkeypatch,
):
    objects = make_dashboard_objects()
    output = io.StringIO()

    monkeypatch.setattr(
        dashboard.sys,
        "stdout",
        output,
    )

    asyncio.run(
        dashboard.run_dashboard(
            **objects,
            refresh_interval=0.01,
        )
    )

    rendered = output.getvalue()

    assert "MESHWEAVER" in rendered
    assert "PEER NETWORK" in rendered
    assert "TASK EXECUTION" in rendered
    assert "RECENT EVENTS" in rendered

    # A redirected output stream should not receive repeated dashboards.
    assert rendered.count("MESHWEAVER") == 1


def test_run_dashboard_refreshes_and_restores_cursor(
    monkeypatch,
):
    objects = make_dashboard_objects()
    output = InteractiveOutput()

    # This test verifies the ANSI refresh path, not Windows cls.
    monkeypatch.setattr(
        dashboard.sys,
        "platform",
        "linux",
    )

    monkeypatch.setattr(
        dashboard.sys,
        "stdout",
        output,
    )

    async def run_test():
        task = asyncio.create_task(
            dashboard.run_dashboard(
                **objects,
                refresh_interval=0.01,
            )
        )

        await asyncio.sleep(0.035)

        task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run_test())

    rendered = output.getvalue()

    assert "MESHWEAVER" in rendered
    assert "\033[?25l" in rendered
    assert "\033[?25h" in rendered
    assert rendered.count("\033[H\033[2J") >= 2


def test_blocking_console_refresh_does_not_block_event_loop(monkeypatch):
    objects = make_dashboard_objects()
    output = InteractiveOutput()
    refresh_started = threading.Event()
    refresh_finished = threading.Event()

    def slow_console_clear(_command):
        refresh_started.set()
        time.sleep(0.2)
        refresh_finished.set()

    monkeypatch.setattr(dashboard.sys, "platform", "win32")
    monkeypatch.setattr(dashboard.sys, "stdout", output)
    monkeypatch.setattr(
        dashboard,
        "_enable_windows_virtual_terminal",
        lambda _stdout: None,
    )
    monkeypatch.setattr(dashboard.os, "system", slow_console_clear)

    async def run_test():
        task = asyncio.create_task(
            dashboard.run_dashboard(
                **objects,
                refresh_interval=1.0,
            )
        )
        try:
            assert await asyncio.to_thread(refresh_started.wait, 1.0)
            loop = asyncio.get_running_loop()
            tick = asyncio.Event()
            loop.call_later(0.01, tick.set)
            started = loop.time()
            await asyncio.wait_for(tick.wait(), timeout=0.1)
            assert loop.time() - started < 0.1
            assert await asyncio.to_thread(refresh_finished.wait, 1.0)
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(run_test())


def test_run_dashboard_restores_logging_handler_levels(
    monkeypatch,
):
    objects = make_dashboard_objects()
    output = InteractiveOutput()

    monkeypatch.setattr(
        dashboard.sys,
        "stdout",
        output,
    )

    root_logger = logging.getLogger()
    stream_handler = logging.StreamHandler(io.StringIO())
    stream_handler.setLevel(logging.INFO)

    root_logger.addHandler(stream_handler)

    async def run_test():
        task = asyncio.create_task(
            dashboard.run_dashboard(
                **objects,
                refresh_interval=0.01,
            )
        )

        await asyncio.sleep(0.02)
        task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await task

    try:
        asyncio.run(run_test())

        assert stream_handler.level == logging.INFO
    finally:
        root_logger.removeHandler(stream_handler)
        stream_handler.close()


def test_windows_virtual_terminal_mode_is_enabled_and_restored(
    monkeypatch,
):
    class FakeKernel32:
        def __init__(self):
            self.modes = []

        def GetConsoleMode(self, handle, mode_pointer):
            ctypes.cast(
                mode_pointer,
                ctypes.POINTER(ctypes.c_uint32),
            ).contents.value = 0x0001
            return 1

        def SetConsoleMode(self, handle, mode):
            self.modes.append((handle.value, mode.value))
            return 1

    fake_kernel32 = FakeKernel32()

    monkeypatch.setattr(dashboard.sys, "platform", "win32")
    monkeypatch.setitem(
        sys.modules,
        "msvcrt",
        type(
            "FakeMsvcrt",
            (),
            {"get_osfhandle": staticmethod(lambda fd: 123)},
        )(),
    )
    monkeypatch.setattr(
        ctypes,
        "WinDLL",
        lambda *args, **kwargs: fake_kernel32,
        raising=False,
    )

    class FakeOutput:
        def fileno(self):
            return 1

    state = dashboard._enable_windows_virtual_terminal(FakeOutput())

    assert state == (123, 0x0001)
    assert fake_kernel32.modes == [(123, 0x0005)]

    dashboard._restore_windows_console_mode(state)

    assert fake_kernel32.modes == [
        (123, 0x0005),
        (123, 0x0001),
    ]
