@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\dev\stop_cluster.py
) else (
    python scripts\dev\stop_cluster.py
)

exit /b %errorlevel%
