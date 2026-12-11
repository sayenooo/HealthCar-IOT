@echo off
setlocal
cd /d "%~dp0"
echo Synthetic cockpit only - no live MQTT acceptance.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0iot\run_healthcar_v3.ps1" %*
set "result=%errorlevel%"
if not "%result%"=="0" pause
exit /b %result%
