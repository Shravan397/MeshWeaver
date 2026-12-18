# Contributing to MeshWeaver

Thank you for contributing to MeshWeaver.

---

## 1. Branch & Git Workflow

- Active integration branch for current platform delivery: `shravan-work`.
- Open focused feature branches from the latest `main` (or coordinate with branch owners before merging).
- Never force-push, rewrite shared history, or commit private keys, certificates (`certs/`), or peer secret files (`.meshweaver-peer-keys.json`).

---

## 2. Code Standards

- **Python**: 3.10+ with type annotations on public functions and classes.
- **Line length**: 88 characters (`ruff` configured in `pyproject.toml`).
- **Lint & Format**:
  ```bash
  ruff check .
  ruff format --check .
  ```
- **Architecture rules**:
  - Keep module boundaries clean (avoid circular imports).
  - Never block the `asyncio` event loop (use `asyncio.to_thread` for blocking work).
  - Never deserialize untrusted `cloudpickle` payloads prior to allowlist, HMAC, and replay validation.
  - Keep browser dashboard, CLI, and Python API backed by the single `TaskExecutor` and `MeshWeaverRuntime`.

---

## 3. Testing Requirements

Run all checks before submitting changes:
```bash
python -m pytest -q
ruff check .
ruff format --check .
python -m compileall -q src tests scripts
python scripts/dev/run_release_readiness_audit.py
```
New features must include unit and/or integration tests verifying real behavior rather than mocks alone.
