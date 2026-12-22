@echo off
setlocal
title Smart Manager - Education Center (this computer)
cd /d "%~dp0"

set "PY="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  python --version >nul 2>&1
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  python3 --version >nul 2>&1
  if not errorlevel 1 set "PY=python3"
)
if not defined PY goto :nopython

if not exist ".venv\Scripts\python.exe" (
  echo Preparing the Python environment. This happens only the first time...
  %PY% -m venv .venv
  if errorlevel 1 goto :venvfail
)

echo Checking requirements...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :pipfail

".venv\Scripts\python.exe" manage.py migrate --noinput
if errorlevel 1 goto :migratefail

echo.
echo ================================================================
echo   Open this address in your browser:
echo       http://127.0.0.1:8000
echo   Keep this window open while you use the program.
echo   Press Ctrl+C to stop the server.
echo ================================================================
echo.
start "" http://127.0.0.1:8000
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
goto :end

:nopython
echo.
echo Python was not found on this computer.
echo Install Python 3.10 or newer from https://www.python.org/downloads/
echo During installation tick "Add python.exe to PATH", then run this file again.
echo.
pause
goto :end

:venvfail
echo.
echo Could not create the Python environment folder (.venv).
echo Delete the .venv folder if it exists, then run this file again.
echo.
pause
goto :end

:pipfail
echo.
echo Could not install Django. Check the internet connection, then run this file again.
echo.
pause
goto :end

:migratefail
echo.
echo Preparing the database failed. Read the messages above.
echo.
pause
goto :end

:end
echo.
pause
