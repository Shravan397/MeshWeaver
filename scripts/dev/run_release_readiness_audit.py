"""Non-destructive MeshWeaver release-readiness preflight.

Run from the repository root:
    python scripts/dev/run_release_readiness_audit.py

Checks the CLI, installed environment, package wheel contents, entry point,
runtime metadata, and secret-file exclusions. Builds from a temporary copy so
the working tree is not changed by setuptools. No Git commands are executed.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_WHEEL_FILES = (
    "meshweaver/__main__.py",
    "meshweaver/cli/dashboard.py",
    "meshweaver/network/heartbeat.py",
    "meshweaver/network/protocol.py",
    "meshweaver/tasks/executor.py",
)
SECRET_MARKERS = (
    "ca.key",
    "node.key",
    ".meshweaver-peer-keys.json",
)


def run_check(label: str, command: list[str], cwd: Path) -> bool:
    """Run one command and print a concise result."""
    result = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode == 0:
        print(f"[PASS] {label}")
        return True

    print(f"[FAIL] {label} (exit {result.returncode})")
    if result.stdout.strip():
        print(result.stdout.rstrip())
    if result.stderr.strip():
        print(result.stderr.rstrip())
    return False


def ignore_build_noise(
    directory: str,
    names: list[str],
) -> set[str]:
    """Exclude environments, VCS data, caches, and local secrets."""
    excluded = {
        ".git",
        ".venv",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        "certs",
        "build",
        "dist",
        ".meshweaver-peer-keys.json",
    }
    return {name for name in names if name in excluded or name.endswith(".pyc")}


def main() -> int:
    print("MESHWEAVER RELEASE READINESS PREFLIGHT")
    print(f"Project: {ROOT}")
    failures: list[str] = []

    if not (ROOT / "pyproject.toml").is_file():
        print("[FAIL] pyproject.toml not found; run from the project layout")
        return 2

    if not run_check(
        "Application CLI help",
        [sys.executable, "-m", "meshweaver", "--help"],
        ROOT,
    ):
        failures.append("CLI help")

    if not run_check(
        "Installed dependency consistency",
        [sys.executable, "-m", "pip", "check"],
        ROOT,
    ):
        failures.append("pip check")

    gitignore_path = ROOT / ".gitignore"
    gitignore = (
        gitignore_path.read_text(encoding="utf-8", errors="replace")
        if gitignore_path.is_file()
        else ""
    )
    required_ignore_entries = ("certs/", ".meshweaver-peer-keys.json")
    missing_entries = [
        entry for entry in required_ignore_entries if entry not in gitignore
    ]
    if missing_entries:
        print(
            "[FAIL] .gitignore is missing secret exclusions: "
            + ", ".join(missing_entries)
        )
        failures.append(".gitignore secret exclusions")
    else:
        print("[PASS] Development certificates and peer-key file are excluded")

    wheelhouse = Path(tempfile.mkdtemp(prefix="meshweaver-release-wheelhouse-"))

    try:
        with tempfile.TemporaryDirectory(
            prefix="meshweaver-release-build-"
        ) as temporary:
            build_root = Path(temporary) / "project"
            shutil.copytree(
                ROOT,
                build_root,
                ignore=ignore_build_noise,
            )

            wheel_ok = run_check(
                "Build distributable wheel from clean temporary copy",
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "wheel",
                    "--disable-pip-version-check",
                    "--no-deps",
                    "--no-build-isolation",
                    "--wheel-dir",
                    str(wheelhouse),
                    ".",
                ],
                build_root,
            )

            if not wheel_ok:
                failures.append("wheel build")
            else:
                wheels = list(wheelhouse.glob("*.whl"))
                if len(wheels) != 1:
                    print(f"[FAIL] Expected exactly one wheel, found {len(wheels)}")
                    failures.append("wheel output")
                else:
                    wheel_path = wheels[0]
                    with zipfile.ZipFile(wheel_path) as archive:
                        names = set(archive.namelist())
                        missing = [
                            name for name in REQUIRED_WHEEL_FILES if name not in names
                        ]
                        secret_files = [
                            name
                            for name in names
                            if any(
                                marker.lower() in name.lower()
                                for marker in SECRET_MARKERS
                            )
                        ]
                        entry_points_files = [
                            name
                            for name in names
                            if name.endswith(".dist-info/entry_points.txt")
                        ]

                        if missing:
                            print(
                                "[FAIL] Wheel is missing modules: " + ", ".join(missing)
                            )
                            failures.append("wheel module contents")
                        else:
                            print("[PASS] Required runtime modules are packaged")

                        if secret_files:
                            print(
                                "[FAIL] Secret-like files found in wheel: "
                                + ", ".join(secret_files)
                            )
                            failures.append("wheel secret exclusion")
                        else:
                            print("[PASS] No configured secret files in wheel")

                        entry_points = ""
                        if entry_points_files:
                            entry_points = archive.read(entry_points_files[0]).decode(
                                "utf-8", errors="replace"
                            )

                        expected_entry = "meshweaver = meshweaver.__main__:main"
                        if expected_entry not in entry_points:
                            print("[FAIL] Console-script entry point missing")
                            failures.append("console-script entry point")
                        else:
                            print("[PASS] meshweaver console-script entry point")

                    print(f"Wheel artifact: {wheel_path}")

    except Exception as exc:
        print(f"[FAIL] Packaging audit error: {type(exc).__name__}: {exc}")
        failures.append("packaging audit")

    if failures:
        print("\nRELEASE PREFLIGHT: FAIL")
        for failure in failures:
            print(f" - {failure}")
        print(f"Wheelhouse retained at: {wheelhouse}")
        return 1

    print("\nRELEASE PREFLIGHT: PASS")
    print("This is a packaging preflight, not final production certification.")
    print(f"Wheelhouse retained at: {wheelhouse}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
