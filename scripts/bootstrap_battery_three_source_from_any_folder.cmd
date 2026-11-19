@echo off
setlocal EnableExtensions DisableDelayedExpansion
title HealthCar Battery v11 - Safe 1.19GB ThreeSource PR36 Bootstrap

rem This bootstrap is deliberately independent of the current CMD folder.
rem It never modifies the user's previous HealthCar_G5_fix_20261114 folder.
rem Real model training requires public Figshare downloads and pinned Python 3.12.

set "REPOSITORY=https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system.git"
set "BRANCH=research/battery-v11-brand1-public-single-source-20261115"
set "DOCUMENTS=%USERPROFILE%\Documents"
set "BASE=%DOCUMENTS%\HealthCar_Battery_ThreeSource_PR36"
set "TARGET=%BASE%"
set /a SUFFIX=0

if not exist "%DOCUMENTS%\" (
  echo [BLOCKED] Documents folder does not exist: "%DOCUMENTS%"
  goto STOP_ERROR
)

rem Git for Windows is sometimes installed but not available on PATH.
where git.exe >nul 2>&1
if errorlevel 1 (
  if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%ProgramFiles%\Git\cmd;%PATH%"
  if exist "%LOCALAPPDATA%\Programs\Git\cmd\git.exe" set "PATH=%LOCALAPPDATA%\Programs\Git\cmd;%PATH%"
)
where git.exe >nul 2>&1
if errorlevel 1 (
  echo [BLOCKED] Git for Windows was not found in PATH or standard locations.
  echo Install Git from https://git-scm.com/download/win, then rerun this file.
  goto STOP_ERROR
)

:REUSE_OR_NEW
rem Reuse ONLY a matching, clean checkout of the expected private repo.
rem Never run git reset/clean, never overwrite edits, never update old G5.
if not exist "%BASE%\" goto CHOOSE_NEW_DIRECTORY
git -C "%BASE%" rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 goto CHOOSE_NEW_DIRECTORY
set "CHECKED_REMOTE="
for /f "delims=" %%R in ('git -C "%BASE%" remote get-url origin 2^>nul') do set "CHECKED_REMOTE=%%R"
if /I not "%CHECKED_REMOTE%"=="%REPOSITORY%" goto CHOOSE_NEW_DIRECTORY
set "CHECKED_BRANCH="
for /f "delims=" %%B in ('git -C "%BASE%" branch --show-current') do set "CHECKED_BRANCH=%%B"
if /I not "%CHECKED_BRANCH%"=="%BRANCH%" goto CHOOSE_NEW_DIRECTORY
set "DIRTY_WORKTREE="
for /f "delims=" %%S in ('git -C "%BASE%" status --porcelain --untracked-files=all') do set "DIRTY_WORKTREE=1"
if defined DIRTY_WORKTREE goto CHOOSE_NEW_DIRECTORY
echo.
echo === HEALTHCAR BATTERY TRIAD PR36 - REUSE SAFE CHECKOUT ===
echo Existing clean brand1 PR36 checkout: "%BASE%"
echo Updating only by fast-forward; local edits and old G5 are preserved.
git -C "%BASE%" fetch --no-tags origin "%BRANCH%"
if errorlevel 1 (
  echo [BLOCKED] Failed to update existing checkout; original directory unchanged.
  echo Check GitHub private repository credentials and Internet connection.
  goto STOP_ERROR
)
git -C "%BASE%" merge --ff-only FETCH_HEAD
if errorlevel 1 (
  echo [BLOCKED] The existing checkout cannot be fast-forwarded.
  echo It was NOT reset or overwritten. Inspect branch history before retry.
  goto STOP_ERROR
)
set "TARGET=%BASE%"
goto VERIFY_CHECKOUT

:CHOOSE_NEW_DIRECTORY
if not exist "%TARGET%" goto CLONE_CORRECT_BRANCH
set /a SUFFIX+=1
if %SUFFIX% GTR 99 (
  echo [BLOCKED] No free HealthCar_Battery_ThreeSource_PR36 folder number 0-99.
  goto STOP_ERROR
)
set "TARGET=%BASE%_%SUFFIX%"
goto CHOOSE_NEW_DIRECTORY

:CLONE_CORRECT_BRANCH
echo.
echo === HEALTHCAR BATTERY TRIAD PR36 - SAFE BOOTSTRAP ===
echo Your old G5 folder will NOT be changed.
echo Fresh project directory: "%TARGET%"
echo.
echo === GET EXACT BATTERY BRANCH ===
git clone --depth 1 --single-branch --branch "%BRANCH%" "%REPOSITORY%" "%TARGET%"
if errorlevel 1 (
  echo [BLOCKED] Could not clone the Battery branch.
  echo If GitHub opens an authentication browser, complete login and retry.
  echo No Battery model training has started.
  goto STOP_ERROR
)

:VERIFY_CHECKOUT
if not exist "%TARGET%\scripts\run_battery_v11_three_source_windows.ps1" (
  echo [BLOCKED] Battery entrypoint missing even after Git clone.
  echo Refusing to run the old G5 checkout or an unknown script.
  goto STOP_ERROR
)

set "CHECKED_BRANCH="
for /f "delims=" %%B in ('git -C "%TARGET%" branch --show-current') do set "CHECKED_BRANCH=%%B"
if /I not "%CHECKED_BRANCH%"=="%BRANCH%" (
  echo [BLOCKED] Branch mismatch: "%CHECKED_BRANCH%"
  goto STOP_ERROR
)

set "COMMIT="
for /f "delims=" %%C in ('git -C "%TARGET%" rev-parse HEAD') do set "COMMIT=%%C"
if "%COMMIT%"=="" (
  echo [BLOCKED] Failed to identify the checked out Git commit.
  goto STOP_ERROR
)
echo Git branch verified: %CHECKED_BRANCH%
echo Git commit: %COMMIT%
echo.

cd /d "%TARGET%"
if errorlevel 1 (
  echo [BLOCKED] Could not enter the brand1 PR36 project folder.
  goto STOP_ERROR
)

echo === POWERSHELL 5.1 NATIVE SYNTAX GATE (NO MODEL/DOWNLOAD) ===
if not exist "scripts\check_battery_windows_powershell_syntax.ps1" (
  echo [BLOCKED] Battery PowerShell source parser gate is missing.
  goto STOP_ERROR
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\check_battery_windows_powershell_syntax.ps1"
if errorlevel 1 (
  echo [BLOCKED] Battery PowerShell parser found syntax errors; models not run.
  goto STOP_ERROR
)
echo === PINNED PYTHON PREFLIGHT + TESTS + PUBLIC ARCHIVES + FIT ===
echo Running the entrypoint from the exact brand1-only branch folder.
echo Only original brand3 55MB + brand1 1.19GB archives downloaded; brand2 CSV-only.
echo No original test labels or trained artifacts will be uploaded.
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\run_battery_v11_three_source_windows.ps1"
set "RUN_EXIT=%ERRORLEVEL%"
if not "%RUN_EXIT%"=="0" (
  echo.
  echo [BLOCKED] Battery runner reported exit code %RUN_EXIT%.
  echo The old G5 folder is unchanged. No scientific EV PASS is claimed.
  echo New project checkout: "%TARGET%"
  goto STOP_ERROR
)

echo.
echo [COMPLETED] Original-brand1-only development candidate runner returned success.
echo This is NOT independent EV battery failure validation or production readiness.
echo Review the separate newly numbered result folder under Documents.
echo New brand1 PR36 checkout: "%TARGET%"
echo.
pause
exit /b 0

:STOP_ERROR
echo.
echo No files in the old G5 checkout were modified.
echo Copy the FIRST [BLOCKED] or Python traceback line if troubleshooting is needed.
echo.
pause
exit /b 1
