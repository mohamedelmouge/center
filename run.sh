#!/usr/bin/env bash
# تشغيل البرنامج: بينشئ بيئة بايثون، يثبّت Django، يعمل الجداول، ويشغّل السيرفر.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
python manage.py migrate
python manage.py migrate --database=control
echo "افتح http://127.0.0.1:8000 — أول مرة هتظهر صفحة أول تشغيل لإنشاء حساب الإدارة."
python manage.py runserver 127.0.0.1:8000
