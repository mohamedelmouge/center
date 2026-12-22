import shutil
from pathlib import Path
NEW = Path('/tmp/work/new'); OLD = Path('/tmp/work/old'); TPL = Path('/tmp/work/tpl')
APPS = ['api','assistant','attendance','barcode','center','exam','groupe','manager','money','payment','report','student','teacher','video']
shutil.copytree(TPL, NEW, dirs_exist_ok=True)
for app in APPS:
    d = NEW / app
    mods = sorted({p.parent.relative_to(NEW).as_posix().replace('/', '.') for p in d.rglob('urls.py')})
    mods = [m for m in mods if m != app]
    target = d / 'urls.py'
    inc = [f'    path("", include("{m}.urls")),' for m in mods]
    if target.exists() and 'urlpatterns = [' in target.read_text(encoding='utf-8'):
        text = target.read_text(encoding='utf-8')
        if 'from django.urls import include' not in text:
            text = text.replace('from django.urls import path', 'from django.urls import include, path', 1)
        idx = text.rindex(']')
        text = text[:idx] + ''.join(l + '\n' for l in inc) + text[idx:]
        target.write_text(text, encoding='utf-8')
    else:
        lines = ['"""URLs of %s."""' % app, 'from django.urls import include, path', '', 'urlpatterns = [']
        lines += inc
        lines += [']', '']
        target.write_text('\n'.join(lines), encoding='utf-8')
lines = ['"""Root URLs: every area is mounted here, one line per app."""',
         'from django.urls import include, path', '', 'urlpatterns = [']
lines += [f'    path("", include("{app}.urls")),' for app in APPS]
lines += [']', '']
(NEW / 'smart_center_app' / 'urls.py').write_text('\n'.join(lines), encoding='utf-8')
for src, dst in [('center/migrations','center/migrations'), ('center/templates','center/templates'),
                 ('center/static','center/static'), ('center/tests','center/tests'),
                 ('center/management','center/management'), ('center/templatetags','center/templatetags')]:
    shutil.copytree(OLD / src, NEW / dst, dirs_exist_ok=True)
import re as _re
cors = (OLD / 'center/cors.py').read_text(encoding='utf-8')
cors = _re.sub(r'^from \. import (\w+)$', r'from center import \1', cors, flags=_re.M)
(NEW / 'api/cors.py').write_text(cors, encoding='utf-8')
print('scaffold done')
