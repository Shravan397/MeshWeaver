"""Stop only the MeshWeaver CMD process tree recorded by the cluster launcher."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

SESSION_FILE = Path(tempfile.gettempdir()) / "meshweaver_10_node_cluster.json"


def stop_recorded_session() -> int:
    if not SESSION_FILE.is_file():
        print("No active MeshWeaver launcher session was found.")
        return 0

    try:
        payload = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        pids = payload.get("pids", [])
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Could not read the MeshWeaver session file: {exc}")
        return 1

    stopped = 0
    for pid in pids:
        if not isinstance(pid, int) or pid < 1:
            continue
        if os.name == "nt":
            result = subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                check=False,
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                stopped += 1
                continue
        try:
            os.kill(pid, 15)
            stopped += 1
        except (OSError, ProcessLookupError):
            pass

    try:
        SESSION_FILE.unlink()
    except FileNotFoundError:
        pass

    print(f"Stopped {stopped} MeshWeaver launcher process(es).")
    return 0


if __name__ == "__main__":
    raise SystemExit(stop_recorded_session())
