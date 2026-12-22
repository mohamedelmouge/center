"""AST-accurate rewrite of model imports (handles multi-line import blocks)."""
import ast
from pathlib import Path
NEW = Path('/tmp/work/new')
HOME = {
 'Center': 'center.models.center', 'Stage': 'center.models.stage', 'Reference': 'center.models.reference',
 'Notice': 'center.models.notice', 'NoticeRead': 'center.models.notice',
 'ApiToken': 'api.models.token', 'Session': 'api.models.session', 'Device': 'api.models.device',
 'Group': 'groupe.models.group', 'Schedule': 'groupe.models.schedule',
 'Student': 'student.models.student', 'Enrollment': 'student.models.enrollment',
 'Teacher': 'teacher.models',
 'Assistant': 'assistant.models.assistant', 'AssistantShift': 'assistant.models.shift',
 'AssistantMonthNotice': 'assistant.models.notice',
 'Subscription': 'payment.models.subscription', 'Payment': 'payment.models.payment',
 'Expense': 'money.models.expense', 'Revenue': 'money.models.revenue',
 'Attendance': 'attendance.models.attendance', 'SyncMark': 'attendance.models.syncmark',
 'Exam': 'exam.models.exam', 'Grade': 'exam.models.grade', 'Video': 'video.models',
}
APPS = {'api','assistant','attendance','barcode','center','exam','groupe','manager','money','payment',
        'report','student','teacher','video'}
fixed = 0
for p in NEW.rglob('*.py'):
    if p.relative_to(NEW).parts[0] not in APPS: continue
    src = p.read_text(encoding='utf-8')
    try:
        tree = ast.parse(src)
    except SyntaxError:
        continue
    lines = src.splitlines()
    edits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('center.models'):
            repl = []
            if node.module.endswith('choices'):
                repl = ['from center.choices import ' + ', '.join(a.name for a in node.names)]
            else:
                for a in node.names:
                    mod = HOME.get(a.name)
                    repl.append(f'from {mod} import {a.name}' if mod else f'# UNKNOWN {a.name}')
            indent = lines[node.lineno - 1][:len(lines[node.lineno - 1]) - len(lines[node.lineno - 1].lstrip())]
            repl = [indent + r for r in repl]
            edits.append((node.lineno - 1, node.end_lineno, repl))
    if not edits:
        continue
    for start, end, repl in sorted(edits, reverse=True):
        lines[start:end] = repl
    p.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    fixed += 1
print('fixed', fixed)
