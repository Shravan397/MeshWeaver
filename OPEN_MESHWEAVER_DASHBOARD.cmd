@echo off
setlocal
cd /d "%~dp0"

echo Opening the MeshWeaver ten-node dashboard windows...
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\dev\launch_10_node_dashboards.py %*
) else (
    python scripts\dev\launch_10_node_dashboards.py %*
)

exit /b %errorlevel%
