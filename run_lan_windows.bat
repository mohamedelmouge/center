@echo off
setlocal
title Smart Manager - Education Center (network, for the phone app)
cd /d "%~dp0"
rem البرنامج بيشتغل على الشبكة هنا، فبيشتغل بإعدادات أشد:
rem مفيش تفاصيل أخطاء على الموبايل، ومفتاح تشفير خاص بالجهاز ده.
set "DJANGO_SETTINGS_MODULE=smart_center_app.settings.lan"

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
echo   Server address on this network (one of these IPv4 lines):
echo.
ipconfig | findstr /i "IPv4"
echo.
echo   In the phone app type it like:  http://192.168.1.10:8000
echo   The phone and this computer must be on the same Wi-Fi.
echo   If Windows asks about the firewall, allow PRIVATE networks.
echo   Keep this window open. Press Ctrl+C to stop the server.
echo ================================================================
echo.
".venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000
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
