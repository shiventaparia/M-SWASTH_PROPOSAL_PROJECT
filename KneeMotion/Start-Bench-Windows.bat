@echo off
setlocal
cd /d "%~dp0"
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
