"""Assemble the Django project around the split modules."""
import ast, re, shutil
from pathlib import Path
from split2 import build, EXTRA, MAP
from split import OLD, NEW

out, symbols, abs_alias, rel_alias, old_alias, leftovers = build()

def mod_of(sym, old=None):
    c = symbols.get(sym) or []
    same = [m for o, m in c if o == old]
    if same: return same[0]
    return c[0][1] if c else None

# ---------------- apps and sub-apps present in the generated tree
files = sorted(p for p in NEW.rglob('*.py'))
apps, subs = set(), set()
for p in files:
    parts = p.relative_to(NEW).parts
    apps.add(parts[0])
    if len(parts) > 2 and parts[1] not in ('models', 'services', 'access', 'context', 'demo', 'qr', 'migrations',
                                          'templates', 'static', 'tests', 'management', 'templatetags', 'auth'):
        subs.add((parts[0], parts[1]))
APPS = sorted(apps)
SUBS = sorted(subs)
print('APPS', APPS)
print('SUBS', SUBS)

def dotted(rel):
    return rel[:-3].replace('/', '.')

def label_for(app, sub=None):
    return f'{app}_{sub}' if sub else app

def write_app_files():
    for app in APPS:
        d = NEW / app
        d.mkdir(parents=True, exist_ok=True)
        (d / '__init__.py').write_text('', encoding='utf-8')
        (d / 'apps.py').write_text(
            'from django.apps import AppConfig\n\n\n'
            f'class {app.title().replace("_", "")}Config(AppConfig):\n'
            f'    name = "{app}"\n'
            f'    label = "{label_for(app)}"\n'
            '    verbose_name = "%s"\n' % app, encoding='utf-8')
    for app, sub in SUBS:
        d = NEW / app / sub
        d.mkdir(parents=True, exist_ok=True)
        (d / '__init__.py').write_text('', encoding='utf-8')
        cls = (app + sub).title().replace('_', '')
        (d / 'apps.py').write_text(
            'from django.apps import AppConfig\n\n\n'
            f'class {cls}Config(AppConfig):\n'
            f'    name = "{app}.{sub}"\n'
            f'    label = "{label_for(app, sub)}"\n'
            '    verbose_name = "%s.%s"\n' % (app, sub), encoding='utf-8')

write_app_files()

# ---------------- facades
def facade(path, entries):
    lines = [f'from {m} import {n}' for n, m in entries]
    (NEW / path).write_text('\n'.join(sorted(lines)) + '\n', encoding='utf-8')

model_names = [n for n in MAP['center/models.py'] for n in MAP['center/models.py'][n]]
facade('center/models/__init__.py',
       [(n, mod_of(n, 'center/models.py')) for n in ['Reference','Center','Stage','Group','Schedule','Teacher',
        'Assistant','AssistantShift','AssistantMonthNotice','Student','Enrollment','Subscription','Payment',
        'Expense','Revenue','Attendance','SyncMark','Exam','Grade','Video','Notice','NoticeRead','ApiToken',
        'Session','Device']] + [(n, mod_of(n, 'center/models.py')) for n in ['SCHOOL_STAGE_CHOICES','SCHOOL_GRADES']])

svc = []
for target in MAP['center/services.py']:
    for n in MAP['center/services.py'][target]:
        if n == '*': continue
        svc.append((n, dotted(target)))
for n in ['ZERO', 'CARD_SEPARATOR', 'BULK_STATUS_LABELS', 'YOUTUBE_HOSTS', 'LATE_GRACE_MINUTES', 'MONTH_RE']:
    m = mod_of(n, 'center/services.py')
    if m and m.startswith('center.services'): svc.append((n, m))
facade('center/services/__init__.py', svc)
facade('center/access/__init__.py', [(n, mod_of(n, 'center/access.py')) for n in
        ['ROLE_MANAGER','ROLE_ASSISTANT','ROLE_STUDENT','NO_ROLE_MESSAGE','student_profile','assistant_profile',
         'role_of','manager_count','management_required','student_required']])
facade('center/context/__init__.py', [(n, mod_of(n, 'center/context.py')) for n in
        ['manager_nav_items','student_nav_items','nav_items','center_context']])
(NEW / 'barcode/qr/__init__.py').write_text(
    'from .encoder import qr_matrix\nfrom .render import qr_svg\nfrom .tables import ECC_LEVEL_M, _EXP, _LEVEL_M_BLOCKS, _LOG, _PAD_BYTES, _REMAINDER_BITS, _TOTAL_CODEWORDS\n',
    encoding='utf-8')
(NEW / 'barcode/__init__.py').write_text('from .code128 import barcode_svg, code128_values\n', encoding='utf-8')
(NEW / 'center/auth/__init__.py').write_text('', encoding='utf-8')
(NEW / 'center/demo/__init__.py').write_text('from .seed import DEMO_PASSWORD, load_demo_data\n', encoding='utf-8')
(NEW / 'api/__init__.py').write_text('', encoding='utf-8')
for p in ['center/__init__.py']:
    (NEW / p).write_text('', encoding='utf-8')

# ---------------- urls from the old urlpatterns
src = (OLD / 'center/urls.py').read_text(encoding='utf-8')
tree = ast.parse(src)
routes = []
for node in ast.walk(tree):
    if isinstance(node, ast.Call) and getattr(node.func, 'id', '') == 'path':
        route = node.args[0].value
        view = node.args[1]
        name = None
        for kw in node.keywords:
            if kw.arg == 'name': name = kw.value.value
        base = None
        while isinstance(view, ast.Call):
            view = view.args[0]
        if isinstance(view, ast.Attribute) and isinstance(view.value, ast.Name):
            base = view.value.id
        fn = view.attr if isinstance(view, ast.Attribute) else getattr(view, 'id', None)
        routes.append((route, fn, name, base))
by_module = {}
BASES = {'views': 'center/views.py', 'accounts': 'center/accounts.py', 'api': 'center/api.py',
         'api_manager': 'center/api_manager.py', 'portal': 'center/portal.py'}
for route, fn, name, base in routes:
    m = mod_of(fn, BASES.get(base)) or mod_of(fn, 'center/views.py') or mod_of(fn) or None
    if m is None:
        print('NO MODULE FOR VIEW', fn, route); continue
    by_module.setdefault(m, []).append((route, fn, name))
WRAP = {}
for node in ast.walk(ast.parse(src)):
    if isinstance(node, ast.Call) and getattr(node.func, 'id', '') == 'path':
        route = node.args[0].value
        v = node.args[1]
        if isinstance(v, ast.Call) and isinstance(v.func, ast.Name):
            WRAP[(route, getattr(v.args[0], 'attr', None) or getattr(v.args[0], 'id', None))] = v.func.id
by_dir = {}
for m, rs in by_module.items():
    d = str(Path(m.replace('.', '/')).parent)
    by_dir.setdefault(d, []).extend((m,) + r for r in rs)
for d, entries in sorted(by_dir.items()):
    mods = sorted({e[0] for e in entries})
    rs = [(e[1], e[2], e[3]) for e in entries]
    path = NEW / d / 'urls.py'
    path.parent.mkdir(parents=True, exist_ok=True)
    guards = []
    body = []
    for route, fn, name in rs:
        guard = WRAP.get((route, fn))
        call = f'{guard}({fn})' if guard else fn
        body.append(f'    path("{route}", {call}, name="{name}"),')
    imports = ['from django.urls import path', '']
    # imports: the view function + guard decorators used in the old file
    src_fn = {}
    old = None
    for o, targets in MAP.items():
        for t in targets:
            if t[:-3].replace('/', '.') == m: old = o
    names = sorted({fn for _, fn, _ in rs})
    per_mod = {}
    for m in mods:
        per_mod[m] = sorted({fn for e in entries if e[0] == m for fn in [e[2]]})
    used_guards = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Call) and getattr(node.func, 'id', '') == 'path':
            route = node.args[0].value
            if route in [r for r, _, _ in rs]:
                v = node.args[1]
                while isinstance(v, ast.Call):
                    used_guards.add(getattr(v.func, 'id', '') or getattr(v.func, 'attr', ''))
                    v = v.args[0]
    lines = ['from django.urls import path', '']
    for g in sorted(used_guards):
        gm = mod_of(g, old) if old else mod_of(g)
        if gm: lines.append(f'from {gm} import {g}')
    for m in mods:
        lines.append(f'from {m} import {", ".join(per_mod[m])}')
    lines += ['', '', 'urlpatterns = ['] + body + [']', '']
    text = '\n'.join(lines)
    text = re.sub(r'from django.urls import path\nfrom django.urls import path\n', 'from django.urls import path\n', text)
    path.write_text(text, encoding='utf-8')
print('urls written')
