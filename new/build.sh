set -e
cd /tmp/work
rm -rf new
/tmp/venv/bin/python split2.py | head -5
/tmp/venv/bin/python assemble.py | tail -3
/tmp/venv/bin/python scaffold.py | tail -2
/tmp/venv/bin/python patch_models.py | tail -1
/tmp/venv/bin/python patch_cycles.py | head -6
/tmp/venv/bin/python patch_lazy.py | tail -2
cd new && DJANGO_SETTINGS_MODULE=smart_center_app.settings /tmp/venv/bin/python manage.py check 2>&1 | tail -12
