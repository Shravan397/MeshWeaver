"""Validate the local Python environment for a MeshWeaver cluster launch."""

from __future__ import annotations

import os
import shutil
import sys


def main() -> int:
    if os.name != "nt":
        print("FAIL: the one-click ten-node launcher requires Windows.")
        return 1

    if shutil.which("python") is None:
        print("FAIL: python is not available on PATH.")
        return 1

    try:
        import cloudpickle

        import meshweaver
    except ImportError as exc:
        print(f"FAIL: missing Python package: {exc}")
        return 1

    print(f"PASS: Python {sys.version.split()[0]}")
    print(f"PASS: MeshWeaver package {getattr(meshweaver, '__version__', '0.1.0')}")
    print(f"PASS: cloudpickle {cloudpickle.__version__}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
