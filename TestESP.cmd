@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import mpremote" >nul 2>&1
if errorlevel 1 (
    "%PY%" -m pip install mpremote
    if errorlevel 1 goto fail
)
echo Running Ember Vale Lite without replacing main.py. Ctrl+C to stop.
"%PY%" run.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo Test stopped. Check the error above, port, cable and other serial monitors.
pause
exit /b 1
