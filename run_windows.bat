@echo off
chcp 65001 >nul
setlocal
title إدارة السنتر — تشغيل البرنامج
cd /d "%~dp0"

rem ============================================================
rem  تشغيل البرنامج على ويندوز. أول مرة بيجهّز كل حاجة لوحده،
rem  وبعد كده بيفتح على طول.
rem ============================================================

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

rem نسخة بايثون قديمة هي اللي بتعمل أغلب المشاكل، فبنقولها بوضوح
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if errorlevel 1 goto :oldpython

if not exist ".venv\Scripts\python.exe" (
  echo.
  echo أول تشغيل: بجهّز بيئة بايثون. ده بيحصل مرة واحدة بس...
  %PY% -m venv .venv
  if errorlevel 1 goto :venvfail
)

rem المتطلبات بتتثبت بس لو اتغيرت، عشان التشغيل بعد كده يبقى سريع
set "STAMP=.venv\requirements.sha"
set "NEEDPIP=1"
if exist "%STAMP%" (
  for /f "delims=" %%h in ('powershell -NoProfile -Command "(Get-FileHash requirements.txt -Algorithm SHA256).Hash"') do set "REQHASH=%%h"
  set /p OLDHASH=<"%STAMP%"
  if /i "%REQHASH%"=="%OLDHASH%" set "NEEDPIP="
)
if defined NEEDPIP (
  echo بتأكد من المتطلبات...
  ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
  if errorlevel 1 goto :pipfail
  for /f "delims=" %%h in ('powershell -NoProfile -Command "(Get-FileHash requirements.txt -Algorithm SHA256).Hash"') do echo %%h>"%STAMP%"
)

echo بجهّز قاعدة البيانات...
".venv\Scripts\python.exe" manage.py migrate --noinput
if errorlevel 1 goto :migratefail
".venv\Scripts\python.exe" manage.py migrate --database=control --noinput
if errorlevel 1 goto :migratefail

rem أول تشغيل: مفيش حساب إدارة لسه، فالصفحة اللي هتفتح هي صفحة أول تشغيل
set "FIRST=0"
".venv\Scripts\python.exe" manage.py has_manager >nul 2>&1
if errorlevel 1 set "FIRST=1"

echo.
echo ================================================================
if "%FIRST%"=="1" (
  echo   أول تشغيل: هتفتح صفحة إنشاء حساب الإدارة.
  echo   اكتب اسم المدير وكلمة سر ^(8 حروف على الأقل^)، وبعدها ابدأ.
) else (
  echo   البرنامج شغال على العنوان ده:
  echo       http://127.0.0.1:8000
)
echo.
echo   سيب الشباك ده مفتوح طول ما أنت بتستخدم البرنامج.
echo   عشان توقّفه: اضغط Ctrl+C أو اقفل الشباك.
echo ================================================================
echo.
if "%FIRST%"=="1" (
  start "" http://127.0.0.1:8000/setup/
) else (
  start "" http://127.0.0.1:8000
)
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
goto :end

:nopython
echo.
echo مفيش بايثون على الجهاز ده.
echo نزّل Python 3.10 أو أحدث من: https://www.python.org/downloads/
echo وعلّم على "Add python.exe to PATH" وقت التثبيت، وبعدها شغّل الملف ده تاني.
echo.
pause
goto :end

:oldpython
echo.
echo نسخة بايثون اللي على الجهاز قديمة.
echo البرنامج محتاج Python 3.10 أو أحدث: https://www.python.org/downloads/
echo.
pause
goto :end

:venvfail
echo.
echo مش قادر أعمل مجلد البيئة .venv
echo امسح مجلد .venv لو موجود، وشغّل الملف ده تاني.
echo.
pause
goto :end

:pipfail
echo.
echo تنزيل المتطلبات فشل. اتأكد من الإنترنت، وشغّل الملف ده تاني.
echo.
pause
goto :end

:migratefail
echo.
echo تجهيز قاعدة البيانات فشل. اقرأ الرسالة اللي فوق.
echo.
pause
goto :end

:end
echo.
pause
