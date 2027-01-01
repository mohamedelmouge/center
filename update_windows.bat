@echo off
chcp 65001 >nul
setlocal
title تحديث برنامج السنتر
cd /d "%~dp0"

echo.
echo ================================================================
echo    تحديث برنامج السنتر
echo ================================================================
echo.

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

if exist ".venv\Scripts\python.exe" goto :havevenv
echo تجهيز بيئة بايثون لأول مرة...
%PY% -m venv .venv
if errorlevel 1 goto :venvfail
:havevenv

echo [1/4] تحديث المكتبات...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :pipfail

if not exist "db.sqlite3" goto :nodb
echo [2/4] نسخة احتياطية من البيانات في db-backup.sqlite3 ...
copy /y "db.sqlite3" "db-backup.sqlite3" >nul
if errorlevel 1 goto :backupfail
goto :afterdb
:nodb
echo [2/4] مفيش قاعدة بيانات قديمة، هيتعمل واحدة جديدة.
:afterdb

echo [3/4] تحديث قاعدة البيانات: المواد والاشتراكات...
".venv\Scripts\python.exe" manage.py migrate --noinput
if errorlevel 1 goto :migratefail
".venv\Scripts\python.exe" manage.py migrate --database=control --noinput
if errorlevel 1 goto :migratefail

echo [4/4] تشغيل البرنامج...
echo.
echo ================================================================
echo    التحديث خلص والبرنامج شغّال.
echo.
echo    من الكمبيوتر:  http://127.0.0.1:8000
echo    من الموبايل:   نفس عنوان الشبكة اللي بيتطبع تحت
echo.
echo    سيب الشباك ده مفتوح طول ما انت بتستخدم البرنامج.
echo    للقفل: Ctrl+C أو اقفل الشباك.
echo ================================================================
echo.
start "" http://127.0.0.1:8000
".venv\Scripts\python.exe" manage.py runserver 0.0.0.0:8000
goto :end

:nopython
echo.
echo [مشكلة] مفيش بايثون على الجهاز.
echo نزّل Python 3.10 أو أحدث من https://www.python.org/downloads/
echo وعلّم على "Add python.exe to PATH" وقت التنصيب، وبعدين شغّل الملف ده تاني.
goto :fail

:venvfail
echo.
echo [مشكلة] مش قادر أعمل مجلد .venv.
echo امسح مجلد .venv لو موجود، وشغّل الملف تاني.
goto :fail

:pipfail
echo.
echo [مشكلة] تنزيل مكتبات بايثون فشل. اتأكد من النت وشغّل الملف تاني.
goto :fail

:backupfail
echo.
echo [مشكلة] مش قادر أعمل نسخة احتياطية من قاعدة البيانات.
echo مفيش أي تغيير حصل. اقفل البرنامج لو مفتوح، وشغّل الملف تاني.
goto :fail

:migratefail
echo.
echo [مشكلة] تحديث قاعدة البيانات فشل.
if not exist "db-backup.sqlite3" goto :norestore
echo جاري استرجاع البيانات من db-backup.sqlite3 ...
copy /y "db-backup.sqlite3" "db.sqlite3" >nul
echo البيانات رجعت زي ما كانت.
:norestore
echo ابعت الرسالة اللي فوق دي زي ما هي عشان أعرف السبب.
goto :fail

:fail
echo.
pause
:end
endlocal
