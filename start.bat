@echo off
rem Job Search CRM launcher (Windows). Double-click this file.
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
if exist ".venv\Scripts\python.exe" goto run
echo Setting up (first run only)...
%PY% -m venv .venv || goto nopython
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto failed
:run
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5055"
".venv\Scripts\python.exe" app.py
goto :eof
:nopython
echo Python 3.9 or newer is needed. Install it from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH" during setup), then double-click this file again.
pause
goto :eof
:failed
echo Setup failed. Check your internet connection and try again.
rmdir /s /q .venv
pause
