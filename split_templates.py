"""Move each screen template into the app/sub-app that renders it, and rewrite the path."""
import re
from pathlib import Path
NEW = Path('/tmp/work/new')
SRC = NEW / 'center/templates/center'
APPS = {'api','assistant','attendance','barcode','center','exam','groupe','manager','money','payment',
        'report','student','teacher','video'}
refs = {}
for p in NEW.rglob('*.py'):
    rel = p.relative_to(NEW)
    if rel.parts[0] not in APPS: continue
    for m in re.finditer(r'["\']center/([\w/]+\.html)["\']', p.read_text(encoding='utf-8')):
        refs.setdefault(m.group(1), set()).add(rel.parent.as_posix())
moved = []
for name, dirs in sorted(refs.items()):
    if len(dirs) != 1:
        continue
    d = next(iter(dirs))
    src = SRC / name
    if not src.exists():
        continue
    dest = NEW / d / 'templates' / d.replace('/', '/') / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(src.read_bytes())
    src.unlink()
    newpath = f'{d}/templates/{d}/{name}'.replace(f'{d}/templates/', '')
    for p in NEW.rglob('*.py'):
        if p.relative_to(NEW).parts[0] not in APPS: continue
        t = p.read_text(encoding='utf-8')
        t2 = t.replace(f'"center/{name}"', f'"{d}/{name}"').replace(f"'center/{name}'", f"'{d}/{name}'")
        if t2 != t: p.write_text(t2, encoding='utf-8')
    moved.append((name, d))
print('moved', len(moved))
for n, d in moved: print(' ', n, '->', d)
print('kept shared:', sorted(set(refs) - {m[0] for m in moved}))
