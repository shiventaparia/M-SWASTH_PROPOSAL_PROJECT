@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if not exist "bench_kit.py" goto incomplete
if not exist "runtime" goto system_python
if not exist "runtime\python.exe" goto incomplete
if not exist "runtime\node.exe" goto incomplete
if not exist "bench-package.json" goto incomplete
set "NODE_OPTIONS="
"runtime\python.exe" -B bench_kit.py %*
goto done
:incomplete
echo Extract the complete KneeMotion ZIP to a local folder before launching.
cmd /c exit 2
goto done
:system_python
where py.exe >nul 2>&1
if errorlevel 1 goto use_python
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto use_python
py -3 bench_kit.py %*
goto done
:use_python
where python.exe >nul 2>&1
if errorlevel 1 goto no_python
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto no_python
python bench_kit.py %*
goto done
:no_python
echo Install Python 3.10 or newer with the Windows launcher, then reopen this file.
cmd /c exit 2
:done
set "bench_rc=%errorlevel%"
if "%~1"=="" pause
exit /b %bench_rc%
