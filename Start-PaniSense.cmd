@echo off
setlocal
cd /d "%~dp0"
echo Open http://127.0.0.1:5050 when the server is ready. Press Ctrl+C to stop.
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" src\app.py
) else (
  py -3.13 src\app.py
)
if errorlevel 1 (
  echo See README.md for setup and troubleshooting.
  pause
)
