@echo off
setlocal
cd /d "%~dp0"

echo Starting the MeshWeaver ten-node live demonstration...
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\dev\launch_10_node_dashboards.py
) else (
    python scripts\dev\launch_10_node_dashboards.py
)

exit /b %errorlevel%
