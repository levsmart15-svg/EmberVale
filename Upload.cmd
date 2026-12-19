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
"%PY%" deploy.py %*
if errorlevel 1 goto fail
echo Installed. The ESP32 will start Ember Vale 2.1 Lite on power-up.
pause
exit /b 0
:fail
echo Upload failed. Close Thonny and other serial monitors. Check the port and USB cable.
pause
exit /b 1
