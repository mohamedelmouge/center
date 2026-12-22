"""Move imports that take part in a module cycle to the end of the file."""
import re
from pathlib import Path
NEW = Path('/tmp/work/new')
APPS = {'api','assistant','attendance','barcode','center','exam','groupe','manager','money','payment',
        'report','student','teacher','video'}
files = {}
for p in NEW.rglob('*.py'):
    rel = p.relative_to(NEW).with_suffix('')
    parts = rel.parts
    if parts[0] not in APPS: continue
    files['.'.join(parts)] = p
def imported_modules(text):
    out = set()
    for m in re.finditer(r'^from ([\w.]+) import (.+)$', text, re.M):
        mod, names = m.group(1), m.group(2)
        if mod.split('.')[0] in APPS and mod in files:
            out.add(mod)
    return out
graph = {k: imported_modules(p.read_text(encoding='utf-8')) for k, p in files.items()}
# Tarjan
index, low, stack, on, sccs = {}, {}, [], set(), []
counter = [0]
def strong(v):
    index[v] = low[v] = counter[0]; counter[0] += 1
    stack.append(v); on.add(v)
    for w in graph.get(v, ()):
        if w not in index:
            strong(w); low[v] = min(low[v], low[w])
        elif w in on:
            low[v] = min(low[v], index[w])
    if low[v] == index[v]:
        comp = []
        while True:
            w = stack.pop(); on.discard(w); comp.append(w)
            if w == v: break
        if len(comp) > 1: sccs.append(comp)
for v in list(files):
    if v not in index: strong(v)
cyclic = {v: set(c) - {v} for c in sccs for v in c}
moved = 0
for v, peers in cyclic.items():
    p = files[v]
    lines = p.read_text(encoding='utf-8').splitlines()
    keep, defer = [], []
    for l in lines:
        mo = re.match(r'^from ([\w.]+) import .+$', l)
        if mo and mo.group(1) in peers:
            defer.append(l); moved += 1
        else:
            keep.append(l)
    out = '\n'.join(keep).rstrip() + '\n'
    if defer:
        out += '\n\n# Imported last: these modules use each other.\n' + '\n'.join(defer) + '\n'
    p.write_text(out, encoding='utf-8')
print('cycles', len(sccs), 'moved', moved)
for c in sccs: print('  ', c)
