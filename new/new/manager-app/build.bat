@echo off
chcp 65001 >nul
setlocal
title بناء تطبيق إدارة السنتر
cd /d "%~dp0"

echo.
echo ================================================================
echo    بناء تطبيق إدارة السنتر (APK)
echo ================================================================
echo.

if exist "keystore\manager-app.keystore" goto :keyok
echo ================================================================
echo    تحذير: مفتاح التوقيع مش موجود
echo ================================================================
echo    manager-app\keystore\manager-app.keystore مش موجود.
echo    النسخة اللي هتتبني هتتوقّع بمفتاح الديبج بتاع الجهاز، ومش هتتركب
echo    فوق النسخة اللي على الموبايل غير بعد ما تحذفها.
echo    حط ملف المفتاح يدوي في الفولدر ده قبل البناء لو عايز تحديث عادي.
echo.
:keyok

if exist "gradlew.bat" goto :build
echo ملفات البناء ناقصة: gradlew.bat مش موجود جنب build.bat.
goto :fail

:build
echo بنبني النسخة التجريبية... (أول مرة بتاخد وقت لأنها بتنزّل Gradle)
call gradlew.bat assembleDebug
if errorlevel 1 goto :fail

set "APK=%CD%\app\build\outputs\apk\debug\app-debug.apk"
echo.
echo ================================================================
echo    تم البناء
echo ================================================================
echo.
if exist "%APK%" (
  echo مكان الـAPK:
  echo %APK%
  echo.
  echo انسخه على الموبايل وثبّته.
) else (
  echo البناء خلص بس الملف مش موجود في المسار المتوقع:
  echo %APK%
)
echo.
pause
exit /b 0

:fail
echo.
echo ================================================================
echo    البناء وقف
echo ================================================================
echo.
echo اقرا الرسالة اللي فوق. أشهر سببين:
echo   - مفيش JDK 17 (نزّل Android Studio أو JDK 17 وحدّد JAVA_HOME).
echo   - مفيش Android SDK (افتح المشروع في Android Studio مرة، أو حدّد ANDROID_HOME).
echo.
pause
exit /b 1
