@echo off
setlocal
title VuShed - Multi-VM LoadRunner Script Manager
cd /d "%~dp0"

echo ==============================================================
echo       VuShed: LoadRunner Multi-VM Redundant Files Manager
echo ==============================================================
echo.

:: Check for required Python dependencies (Flask and Paramiko)
python -c "import flask, paramiko" >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Missing required dependencies (Flask / Paramiko).
    echo [!] Installing required packages into your Python environment...
    echo.
    python -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] Failed to automatically install dependencies.
        echo Please run this command manually in your terminal:
        echo    python -m pip install -r requirements.txt
        echo.
        pause
    )
    echo.
    echo [OK] Dependencies installed successfully!
    echo.
)

echo Starting Web Server on http://127.0.0.1:5050 ...
echo.

start "" http://127.0.0.1:5050
python app.py
pause
