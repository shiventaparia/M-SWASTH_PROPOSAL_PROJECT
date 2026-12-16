@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>nul
  if not errorlevel 1 (
    py -3 serve.py %*
    goto finished
  )
)
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>nul
  if not errorlevel 1 (
    python serve.py %*
    goto finished
  )
)
echo Python 3.8 or newer is needed for ESP32 capture.
echo Install Python 3, reopen this launcher, or open index.html for the offline demo.
pause
exit /b 1

:finished
set "KNEEMOTION_EXIT=%errorlevel%"
if not "%KNEEMOTION_EXIT%"=="0" pause
exit /b %KNEEMOTION_EXIT%
