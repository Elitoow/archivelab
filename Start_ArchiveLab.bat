@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 archivelab\server.py
  goto :done
)
where python >nul 2>nul
if %errorlevel%==0 (
  python archivelab\server.py
  goto :done
)
echo Python 3.10 or newer was not found.
pause
:done
endlocal

