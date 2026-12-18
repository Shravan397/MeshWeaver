# Development Guide

## 1. Development principles

MeshWeaver is developed as a small, modular Python project. Keep runtime
dependencies explicit and avoid adding infrastructure dependencies without a
documented reason.

Engineering rules:

- Give each module one clear responsibility.
- Reuse existing components instead of creating parallel implementations.
- Do not add empty placeholder packages or modules.
- Add or update tests with every behaviour change.
- Update architecture and operations documentation when runtime behaviour
  changes.
- Preserve existing public imports unless a migration includes compatibility
  updates and tests.
- Keep secrets, local environments, caches and generated artifacts out of Git.

## 2. Requirements and setup

- Python 3.10 or newer.
- Git.
- Windows, Linux or macOS.
- A virtual environment is strongly recommended.

Create and activate a virtual environment.

Windows Command Prompt:

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

The base package requires `cloudpickle` for remote serialized-callable tasks.
The `dev` extra adds pytest, Ruff, and `cryptography` for local TLS test
certificate generation. The legacy `mid-review` extra also lists cloudpickle,
but is not needed for installation:

```bat
python -m pip install -e ".[dev]"
```

## 3. Run the checks

From the repository root with the virtual environment activated:

```bat
ruff check .
ruff format --check .
python -m pytest -q
python -m compileall -q src tests scripts
git diff --check
git status --short
```

Run a focused test module while developing, then run the full suite before
opening a pull request.

## 4. Run a local node

Start a node:

```bat
python -m meshweaver --host 127.0.0.1 --port 9000
```

Start another node in a separate terminal and bootstrap it against the first:

```bat
python -m meshweaver --host 127.0.0.1 --port 9001 --peer-host 127.0.0.1 --peer-port 9000 --ping
```

UDP carries discovery, heartbeat, DHT, and resource updates. Task assignments
and results prefer framed TCP when the peer advertises a TCP endpoint, with UDP
fallback when that endpoint is unavailable. See the [Operations Guide](OPERATIONS_GUIDE.md)
for current operational details.

## 5. Team Git workflow

1. Update local `main` before starting a new task.
2. Create one focused branch per task or feature.
3. Keep commits small and describe the behaviour changed.
4. Do not modify another teammate's assigned files without coordinating.
5. Push the branch and open a pull request into `main`.
6. Explain the design, files changed, tests run and known limitations in the PR.
7. Review the diff for unrelated changes and generated files.
8. Merge only after review and required checks pass.

Never force-push shared branches or commit directly to `main` for routine work.

## 6. Adding or moving modules

Before adding a module, identify the responsibility it owns and the existing
code it replaces or composes. Before moving a module:

- Search all source, test, script and documentation imports.
- Decide whether a compatibility re-export is required.
- Move implementation and tests in a single focused change.
- Update package exports and documentation.
- Run focused tests, the full suite and Ruff.
- Review the final diff and confirm no behaviour was silently removed.

Do not split the current DHT module or rename task/resource modules as a
cosmetic-only operation. Treat those as API-affecting migrations.

## 7. Current versus planned structure

The current test suite is flat under `tests/`. Unit, integration and system
subdirectories may be introduced later, once pytest discovery and CI paths are
updated together.

The current source includes dedicated TCP and UDP transports, resource gossip,
DHT routing/storage, and security modules. Consult the root
[Architecture Guide](../ARCHITECTURE.md) for the current module map rather than
treating old planning notes as the implemented design.
