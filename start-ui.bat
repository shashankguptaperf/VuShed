@echo off
setlocal
title VuShed - Multi-VM LoadRunner Script Manager
cd /d "%~dp0"

echo ==============================================================
echo       VuShed: LoadRunner Multi-VM Redundant Files Manager
echo ==============================================================
echo.

REM Check if Python is installed
where python >nul 2>&1
if errorlevel 1 goto python_missing

REM Check if Flask and Paramiko are installed
python -c "import flask, paramiko" >nul 2>&1
if errorlevel 1 goto install_deps

goto launch_app

:install_deps
echo [*] Missing required dependencies (Flask / Paramiko).
echo [*] Installing dependencies from requirements.txt ...
python -m pip install -r requirements.txt
if errorlevel 1 goto install_failed
echo [*] Dependencies installed successfully.
echo.
goto launch_app

:install_failed
echo.
echo [ERROR] Could not install dependencies automatically.
echo Please run this command manually:
echo    python -m pip install -r requirements.txt
echo.
pause
exit /b 1

:python_missing
echo [ERROR] Python was not found in your PATH.
echo Please install Python 3 and check "Add Python to PATH".
echo.
pause
exit /b 1

:launch_app
echo [*] Terminating any previous background instances on port 5050 ...
for /f "tokens=5" %%a in ('netstat -a -n -o ^| findstr :5050 ^| findstr LISTENING') do (
    taskkill /f /pid %%a >nul 2>&1
)
timeout /t 1 /nobreak >nul 2>&1

echo [*] Starting Web Server on http://127.0.0.1:5050 ...
echo.

start "" http://127.0.0.1:5050
python app.py

if errorlevel 1 (
    echo.
    echo [ERROR] Server stopped with error code %errorlevel%.
    pause
)
