@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating the local Python environment...
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import pygame; assert pygame.IS_CE" >nul 2>&1
if errorlevel 1 (
    echo Installing Pygame Community Edition...
    "%PY%" -m pip install --only-binary=:all: -r requirements.txt
    if errorlevel 1 goto fail
)
"%PY%" simulator.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo Launch failed. Check Python, your internet connection and the message above.
pause
exit /b 1
