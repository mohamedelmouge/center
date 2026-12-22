"""Second pass: per-file symbol resolution, module aliases, constants."""
import ast, builtins, sys, symtable
from pathlib import Path
from split import MAP, HOME, OLD, NEW, items_of, free_names

# --- extra symbols that are module-level constants / leftovers
EXTRA = {
 'center/models.py': {'*': 'center/models/students.py',
                     'SCHOOL_STAGE_CHOICES': 'center/models/choices.py',
                     'SCHOOL_GRADES': 'center/models/choices.py'},
 'center/views.py': {'guarded': 'center/access/guards.py', 'load_demo': 'manager/settings/views.py'},
 'center/demo.py': {'load_demo_data': 'center/demo/seed.py'},
 'center/accounts.py': {'FAIL_LIMIT': 'center/auth/limits.py', 'FAIL_WINDOW': 'center/auth/limits.py'},
 'center/access.py': {'ROLE_MANAGER': 'center/access/roles.py', 'ROLE_ASSISTANT': 'center/access/roles.py',
                      'ROLE_STUDENT': 'center/access/roles.py', 'NO_ROLE_MESSAGE': 'center/access/roles.py'},
 'center/api_manager.py': {'MONTH_RE': 'manager/app/base.py', 'MAX_LIST': 'manager/app/base.py',
                           'ASSISTANT_VIEWS': 'manager/app/base.py', 'MONEY_KEYS': 'manager/app/base.py'},
 'center/apibase.py': {'TOKENS_PER_USER': 'api/tokens.py', 'FAIL_LIMIT': 'api/tokens.py',
                       'FAIL_WINDOW': 'api/tokens.py'},
 'center/forms.py': {'MONTH_RE': 'student/forms.py', 'ScheduleFormSet': 'groupe/forms.py'},
 'center/qr.py': {'_LOG': 'barcode/qr/tables.py', 'ECC_LEVEL_M': 'barcode/qr/tables.py', '_LEVEL_M_BLOCKS': 'barcode/qr/tables.py',
                  '_TOTAL_CODEWORDS': 'barcode/qr/tables.py', '_REMAINDER_BITS': 'barcode/qr/tables.py',
                  '_PAD_BYTES': 'barcode/qr/tables.py', '_EXP': 'barcode/qr/tables.py'},
 'center/services.py': {'ZERO': 'center/services/format.py', 'CARD_SEPARATOR': 'center/services/codes.py',
                        'BULK_STATUS_LABELS': 'attendance/services.py',
                        'YOUTUBE_HOSTS': 'video/services.py', 'LATE_GRACE_MINUTES': 'assistant/services.py'},
}
MAP['center/demo.py'] = {'center/demo/seed.py': ['_weekday_ref', 'load_demo_data']}
MAP['center/api.py'] = {
 'student/app/payload.py': ['_student_payload', '_month_summary', '_months_with_labels', '_attendance_rows',
                            '_grade_rows', '_payment_rows', '_video_payload'],
 'student/app/auth.py': ['api_student', 'ping', '_account_for_number', 'login', 'logout'],
 'student/app/home.py': ['home'],
 'student/app/sync.py': ['sync_snapshot'],
 'student/app/attendance.py': ['attendance'],
 'student/app/grades.py': ['grades'],
 'student/app/payments.py': ['payments'],
 'student/app/card.py': ['card'],
 'student/app/videos.py': ['videos'],
}
MAP['center/api_manager.py'] = {
 'manager/app/payload.py': ['_manager_payload', '_attended_counts', '_subject_rows', '_student_row',
                            '_group_payload', '_payment_row', '_attendance_row', '_month_payload',
                            '_day_payload', '_roster_rows', '_unpaid_row', '_strip_money'],
 'manager/app/base.py': ['_body', '_invalid', '_parse_money', '_parse_date', 'api_manager', '_manager_only',
                         '_assistant', '_group_in_scope', '_student_in_scope', '_scoped_group_ids'],
 'manager/app/auth.py': ['ping', 'login', 'logout', 'me'],
 'manager/app/dashboard.py': ['home'],
 'manager/app/groups.py': ['groups', '_day_from_request', 'group_detail', 'group_enroll', 'group_mark'],
 'manager/app/attendance.py': ['attendance_scan_bulk', 'attendance_scan', 'attendance_makeup', 'attendance_delete'],
 'manager/app/students.py': ['students', 'student_detail', '_student_from_body', '_apply_subjects', '_SchoolProbe'],
 'manager/app/payments.py': ['payments', 'payment_collect', 'payment_add', 'payment_scan'],
 'manager/app/reports.py': ['reports'],
 'manager/app/sync.py': ['sync_snapshot', 'sync_marks'],
 'assistant/app/payload.py': ['_shift_message', '_shift_payload', '_assistant_public', '_touch_device'],
 'assistant/app/shifts.py': ['assistant_me', 'assistant_checkin', 'assistant_checkout'],
 'assistant/app/notices.py': ['notices', 'notices_read'],
 'assistant/app/roster.py': ['assistants', 'assistant_detail'],
}
EXTRA['center/qr.py'] = dict(EXTRA.get('center/qr.py', {}), _multiply='barcode/qr/encoder.py')
EXTRA['center/demo.py'] = {'DEMO_PASSWORD': 'center/demo/seed.py'}
MAP['center/views.py']['center/access/guards.py'] = ['guarded']
MAP['center/views.py']['manager/settings/views.py'].append('load_demo')

STDLIB = set(sys.stdlib_module_names)

def build():
    all_items = {p: items_of(OLD / p) for p in MAP}
    abs_alias, rel_alias, old_alias = {}, {}, {}
    for old, it in all_items.items():
        for _, _, seg in it['imports']:
            node = ast.parse(seg).body[0]
            if isinstance(node, ast.Import):
                for a in node.names:
                    key = a.asname or a.name.split('.')[0]
                    stmt = f"import {a.name}" + (f" as {a.asname}" if a.asname else "")
                    abs_alias.setdefault(key, stmt); old_alias[(old, key)] = stmt
            else:
                for a in node.names:
                    if a.name == '*': continue
                    key = a.asname or a.name
                    if node.level:
                        rel_alias[(old, key)] = (node.module or '', a.name)
                    else:
                        stmt = f"from {node.module} import {a.name}" + (f" as {a.asname}" if a.asname else "")
                        abs_alias.setdefault(key, stmt); old_alias[(old, key)] = stmt
    symbols, ambiguous = {}, []
    def add(name, old, target):
        mod = target[:-3].replace('/', '.')
        lst = symbols.setdefault(name, [])
        if (old, mod) not in lst: lst.append((old, mod))
    for old, targets in MAP.items():
        it = all_items[old]
        for t, names in targets.items():
            for n in names:
                if n != '*': add(n, old, t)
        for name in it['defs']:
            for t, names in targets.items():
                if name in names: add(name, old, t)
        for names, _, _ in it['assigns']:
            for n in names:
                for t, ns in targets.items():
                    if n in ns: add(n, old, t)
        for n, t in EXTRA.get(old, {}).items():
            add(n, old, t)
    out, leftovers, plan_all = {}, [], {}
    for old_index, (old, targets) in enumerate(MAP.items()):
        it = all_items[old]
        plan = plan_all
        for t in set(targets) | set(EXTRA.get(old, {}).values()):
            plan.setdefault(t, [])
        star = next((t for t, ns in targets.items() if '*' in ns), None) or EXTRA.get(old, {}).get('*')
        for name, (seg, lineno) in it['defs'].items():
            hit = [t for t, ns in targets.items() if name in ns]
            if not hit: leftovers.append((old, name)); continue
            plan[hit[0]].append((old_index, lineno, seg))
        extra = EXTRA.get(old, {})
        for names, seg, line in it['assigns']:
            if names == ['logger']: continue
            hit = [t for t, ns in targets.items() if any(n in ns for n in names)]
            hit += [t for n in names for t, _ in [(extra.get(n), n)] if t and t not in hit]
            if hit:
                for t in hit: plan[t].append((old_index, line, seg))
            elif star:
                plan[star].append((old_index, line, seg))
                for n in names: add(n, old, star)
            else:
                leftovers.append((old, names))
        for t, segs in plan.items():
            out.setdefault(t, (old, None))
    for t, segs in plan_all.items():
        segs.sort(key=lambda s: (s[0], s[1]))
        body = '\n\n\n'.join(s[2] for s in segs)
        out[t] = (out[t][0], body)
    return out, symbols, abs_alias, rel_alias, old_alias, leftovers

def emit(out, symbols, abs_alias, rel_alias, old_alias):
    NEW.mkdir(parents=True, exist_ok=True)
    problems = {}
    for target, (old, body) in out.items():
        src = body if body.strip() else 'pass\n'
        try:
            free = free_names(src, target)
        except SyntaxError as exc:
            problems.setdefault(target, []).append(f'SYNTAX {exc}'); continue
        std, third, local = [], [], []
        own = target[:-3].replace('/', '.')

        def resolve(name):
            stmt0 = _resolve(name)
            if stmt0 and (stmt0.startswith(f'from {own} import') or stmt0 == f'import {own}'):
                return None
            return stmt0

        def _resolve(name):
            if (old, name) in rel_alias:
                mod, srcname = rel_alias[(old, name)]
                if mod == '' and srcname in HOME:
                    pkg, _, leaf = HOME[srcname].rpartition('.')
                    return f'from {pkg} import {leaf}' + ('' if leaf == name else f' as {name}')
                inner = symbols.get(srcname)
                if inner:
                    same = [m for o, m in inner if o == old] or [m for o, m in inner]
                    return f'from {same[0]} import {srcname}' + ('' if srcname == name else f' as {name}')
                if mod and HOME.get(mod):
                    return f'from {HOME[mod]} import {srcname}' + ('' if srcname == name else f' as {name}')
                return f'!REL {mod}.{srcname} as {name}'
            if (old, name) in old_alias:
                return old_alias[(old, name)]
            cands = symbols.get(name)
            if cands:
                same = [m for o, m in cands if o == old]
                if len(same) == 1: return f'from {same[0]} import {name}'
                if len(cands) == 1: return f'from {cands[0][1]} import {name}'
                return f'!AMBIGUOUS {cands}'
            if name in abs_alias: return abs_alias[name]
            if name == 'logger': return None
            if hasattr(builtins, name): return None
            return f'!UNRESOLVED {name}'
        for name in sorted(free):
            stmt = resolve(name)
            if stmt is None: continue
            if stmt.startswith('!'):
                problems.setdefault(target, []).append(stmt); continue
            if stmt.startswith('import '):
                root = stmt.split()[1].split('.')[0]
                (std if root in STDLIB else third).append(stmt)
            elif stmt.startswith('from '):
                root = stmt.split()[1].split('.')[0]
                (std if root in STDLIB else (local if root in {'center','barcode','api','groupe','attendance','payment','money','exam','video','report','student','manager','assistant','teacher'} else third)).append(stmt)
            else:
                third.append(stmt)
        tail = ''
        if 'logger' in free:
            std.append('import logging'); tail = '\nlogger = logging.getLogger(__name__)\n'
        header = []
        for group in (std, third, local):
            if group:
                header.extend(sorted(set(group))); header.append('')
        text = '\n'.join(header) + tail + '\n' + src.rstrip() + '\n'
        path = NEW / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    return problems

if __name__ == '__main__':
    out, symbols, abs_alias, rel_alias, old_alias, leftovers = build()
    problems = emit(out, symbols, abs_alias, rel_alias, old_alias)
    print('FILES', len(out))
    print('LEFTOVERS', leftovers)
    for t, p in sorted(problems.items()):
        print('--', t, p)
