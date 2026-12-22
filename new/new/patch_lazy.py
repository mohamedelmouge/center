"""Rewrite relative imports that live inside function bodies, and old module paths in tests."""
import re
from pathlib import Path
from split2 import build
from split import HOME

NEW = Path('/tmp/work/new')
out, symbols, abs_alias, rel_alias, old_alias, leftovers = build()
APPS = {'api','assistant','attendance','barcode','center','exam','groupe','manager','money','payment',
        'report','student','teacher','video'}

def resolve(name, default_old=None):
    c = symbols.get(name) or []
    if c: return c[0][1]
    return None

MODULE_FIX = {
    'center.models': 'center.models', 'center.services': 'center.services',
    'center.access': 'center.access', 'center.qr': 'barcode.qr', 'center.barcode': 'barcode.code128',
    'center.context': 'center.context', 'center.apibase': 'api.tokens',
    'center.accounts': 'center.auth.views', 'center.portal': 'student.home.views',
    'center.demo': 'center.demo', 'center.cors': 'api.cors',
}
HOME2 = {'services': 'center.services', 'access': 'center.access', 'context': 'center.context',
         'models': 'center.models', 'qr': 'barcode.qr', 'barcode': 'barcode.code128',
         'apibase': 'api.tokens', 'demo': 'center.demo', 'cors': 'api.cors'}

def fix_from(mod, names):
    """Return import lines for `from .<mod> import <names>` inside a function."""
    mod = mod or ''
    if mod in HOME2:
        base = HOME2[mod]
        return [f'from {base} import {n.strip()}' for n in names.split(',') if n.strip()]
    if mod in MODULE_FIX:
        base = MODULE_FIX[mod]
        return [f'from {base} import {n.strip()}' for n in names.split(',') if n.strip()]
    if mod == '':
        return [f'from {HOME2.get(n.strip(), "center")} import {n.strip()}' for n in names.split(',') if n.strip()]
    return None

def process(path):
    text = path.read_text(encoding='utf-8')
    def repl(mo):
        indent, mod, names = mo.group(1), mo.group(2), mo.group(3)
        lines = fix_from(mod, names)
        if lines is None:
            return mo.group(0)
        return ''.join(indent + l + '\n' for l in lines).rstrip('\n')
    new = re.sub(r'(?m)^([ \t]+)from \.(\w*) import (.+)$', repl, text)
    # tests / old paths: from center.qr import ... , import center.barcode
    for old, newmod in MODULE_FIX.items():
        if old == newmod: continue
        new = re.sub(rf'^from {re.escape(old)} import (.+)$', lambda mo: '\n'.join(
            f'from {newmod} import {n.strip()}' for n in mo.group(1).split(',') if n.strip()), new, flags=re.M)
        new = re.sub(rf'^from {re.escape(old)} import \((.+?)\)', lambda mo: '\n'.join(
            f'from {newmod} import {n.strip().rstrip(",")}' for n in mo.group(1).split('\n') if n.strip()), new, flags=re.M | re.S)
        new = re.sub(rf'^import {re.escape(old)}$', f'from {newmod.split(".")[0]} import {newmod.split(".")[-1]}', new, flags=re.M)
    for old, newmod in [('center', None)]:
        pass
    def _split_center(mo):
        names = [n.strip() for n in mo.group(1).split(',') if n.strip()]
        out = []
        for n in names:
            out.append({'qr': 'from barcode import qr', 'barcode': 'from barcode import code128 as barcode',
                        'accounts': 'from center.auth import views as accounts',
                        'portal': 'from student.home import views as portal',
                        'cors': 'from api import cors'}.get(n, f'from center import {n}'))
        return '\n'.join(out)
    new = re.sub(r'^from center import (.+)$', _split_center, new, flags=re.M)
    new = re.sub(r'^from center import (qr|barcode|accounts|portal|cors)$', lambda mo: {
        'qr': 'from barcode import qr', 'barcode': 'from barcode import code128 as barcode',
        'accounts': 'from center.auth import views as accounts',
        'portal': 'from student.home import views as portal', 'cors': 'from api import cors'}[mo.group(1)],
        new, flags=re.M)
    if new != text:
        path.write_text(new, encoding='utf-8')
        return True
    return False

count = 0
for p in NEW.rglob('*.py'):
    if p.parts[len(NEW.parts)] not in APPS: continue
    if process(p): count += 1
print('rewritten', count)
