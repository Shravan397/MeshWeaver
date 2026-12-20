@echo off
setlocal
cd /d "%~dp0"

echo Opening the MeshWeaver ten-node cluster with Browser Control Center...
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\dev\launch_10_node_dashboards.py --web-dashboard %*
) else (
    python scripts\dev\launch_10_node_dashboards.py --web-dashboard %*
)

exit /b %errorlevel%
