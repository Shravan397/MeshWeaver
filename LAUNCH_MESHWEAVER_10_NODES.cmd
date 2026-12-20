@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python was not found on PATH.
    exit /b 1
)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\dev\launch_10_node_dashboards.py %*
) else (
    python scripts\dev\launch_10_node_dashboards.py %*
)

exit /b %errorlevel%
