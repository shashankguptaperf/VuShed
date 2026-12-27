@echo off
setlocal
title VuShed - Multi-VM LoadRunner Script Manager
cd /d "%~dp0"

echo ==============================================================
echo       VuShed: LoadRunner Multi-VM Redundant Files Manager
echo ==============================================================
echo.
echo Starting Web Server on http://127.0.0.1:5050 ...
echo.

start "" http://127.0.0.1:5050
python app.py
pause
