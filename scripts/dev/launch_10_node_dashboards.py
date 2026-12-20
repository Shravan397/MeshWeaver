"""Windows entry point for the repository ten-node interactive launcher."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from launch_10_node_dashboards import main as launch_main

    return launch_main()


if __name__ == "__main__":
    raise SystemExit(main())
