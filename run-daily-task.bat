@echo off
setlocal
title VuShed - Headless Daily 6 AM Task
cd /d "%~dp0"

echo ==============================================================
echo       VuShed: Scheduled Daily LoadRunner Cleanup
echo ==============================================================
echo.

python app.py --run-scheduled
