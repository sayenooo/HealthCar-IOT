@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0iot\run_defense_live.ps1" -Manual %*
set "result=%errorlevel%"
if not "%result%"=="0" (
  echo HealthCar did not complete. Read the message above.
  pause
)
exit /b %result%
