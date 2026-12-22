"""Move each model into the app that owns it: one models module per aggregate, fresh migrations."""
import ast, re, shutil
from pathlib import Path
NEW = Path('/tmp/work/new')
SRC = NEW / 'center/models'

# model -> (app, aggregate module)
PLAN = {
 'Center': ('center', 'center'), 'Stage': ('center', 'stage'), 'Reference': ('center', 'reference'),
 'Notice': ('center', 'notice'), 'NoticeRead': ('center', 'notice'),
 'ApiToken': ('api', 'token'), 'Session': ('api', 'session'), 'Device': ('api', 'device'),
 'Group': ('groupe', 'group'), 'Schedule': ('groupe', 'schedule'),
 'Student': ('student', 'student'), 'Enrollment': ('student', 'enrollment'),
 'Teacher': ('teacher', None),
 'Assistant': ('assistant', 'assistant'), 'AssistantShift': ('assistant', 'shift'),
 'AssistantMonthNotice': ('assistant', 'notice'),
 'Subscription': ('payment', 'subscription'), 'Payment': ('payment', 'payment'),
 'Expense': ('money', 'expense'), 'Revenue': ('money', 'revenue'),
 'Attendance': ('attendance', 'attendance'), 'SyncMark': ('attendance', 'syncmark'),
 'Exam': ('exam', 'exam'), 'Grade': ('exam', 'grade'),
 'Video': ('video', None),
}

def classes_of(path):
    src = path.read_text(encoding='utf-8')
    tree = ast.parse(src)
    lines = src.splitlines()
    header = []
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            header.append(ast.get_source_segment(src, node))
        elif isinstance(node, ast.ClassDef):
            out[node.name] = '\n'.join(lines[node.lineno-1:node.end_lineno])
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            out.setdefault('__assigns__', '')
            out['__assigns__'] += '\n'.join(lines[node.lineno-1:node.end_lineno]) + '\n'
    return header, out

found = {}
for p in SRC.glob('*.py'):
    if p.name in ('__init__.py', 'choices.py'): continue
    header, classes = classes_of(p)
    for name, seg in classes.items():
        if name == '__assigns__': continue
        found[name] = (seg, header)

missing = set(PLAN) - set(found)
print('missing models:', missing)
groups = {}
for name, (app, agg) in PLAN.items():
    if name not in found: continue
    groups.setdefault((app, agg), []).append(name)

STD_HEADER = ['from decimal import Decimal', 'from django.conf import settings', 'from django.db import models',
              'from django.utils import timezone']
written = []
for (app, agg), names in groups.items():
    segs = [found[n][0] for n in names]
    body = '\n\n\n'.join(segs)
    extra = sorted({h for n in names for h in found[n][1] if h not in STD_HEADER})
    imports = [h for h in STD_HEADER if h in {x for n in names for x in found[n][1]}]
    imports += [h for h in extra if not h.startswith('from center.models')]
    imports = sorted(set(imports), key=lambda x: (x.startswith('from django'), x))
    text = '\n'.join(imports) + '\n\n\n' + body.rstrip() + '\n'
    if agg is None:
        path = NEW / app / 'models.py'
    else:
        base = NEW / app / ('_models_tmp' if app == 'center' else 'models')
        path = base / f'{agg}.py'
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    written.append((path, names))

# __init__.py per app that uses a models package
by_app = {}
for (app, agg), names in groups.items():
    if agg: by_app.setdefault(app, []).append((agg, names))
for app, items in by_app.items():
    lines = []
    for agg, names in sorted(items):
        lines.append(f'from .{agg} import {", ".join(sorted(names))}')
    base = NEW / app / ('_models_tmp' if app == 'center' else 'models')
    (base / '__init__.py').write_text('\n'.join(lines) + '\n', encoding='utf-8')

# move the shared constants out of the models package
choices = (SRC / 'choices.py').read_text(encoding='utf-8')
(NEW / 'center/choices.py').write_text(choices, encoding='utf-8')
for p in list(SRC.glob('*.py')):
    p.unlink()
shutil.rmtree(SRC / '__pycache__', ignore_errors=True)
shutil.rmtree(SRC, ignore_errors=True)
tmp = NEW / 'center/_models_tmp'
if tmp.exists():
    tmp.rename(NEW / 'center/models')
print('wrote', len(written), 'model modules')
