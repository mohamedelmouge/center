#!/usr/bin/env bash
# نفس run.sh، لكن السيرفر بيفتح على الشبكة المحلية بدل 127.0.0.1،
# عشان تطبيق الموبايل (APK) يقدر يوصله من الموبايل على نفس الواي فاي.
set -e
cd "$(dirname "$0")"
# إعدادات الشبكة: من غير تفاصيل أخطاء على الموبايل، وبمفتاح تشفير خاص بالجهاز ده
export DJANGO_SETTINGS_MODULE=smart_center_app.settings.lan
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
python manage.py migrate
python manage.py migrate --database=control

IP=$(hostname -I 2>/dev/null | awk '{print $1}')
if [ -z "$IP" ]; then
  IP=$(ipconfig getifaddr en0 2>/dev/null || true)
fi
if [ -z "$IP" ]; then
  IP="127.0.0.1"
fi

echo
echo "================================================================"
echo "  على الموبايل، اكتب في خانة «عنوان السيرفر» في التطبيق:"
echo "      http://$IP:8000"
echo "  الموبايل واللابتوب لازم يكونوا على نفس شبكة الواي فاي."
echo "================================================================"
echo
python manage.py runserver 0.0.0.0:8000
