"""Point every import at the app that now owns the model, and make cross-app FKs string references."""
import re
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
changed = 0
for p in NEW.rglob('*.py'):
    if p.relative_to(NEW).parts[0] not in APPS: continue
    text = p.read_text(encoding='utf-8')
    orig = text
    def repl(mo):
        names = [n.strip() for n in mo.group(1).replace('(', '').replace(')', '').split(',') if n.strip()]
        lines = []
        for n in names:
            mod = HOME.get(n)
            lines.append(f'from {mod} import {n}' if mod else f'# UNKNOWN {n}')
        return '\n'.join(lines)
    text = re.sub(r'^from center\.models(?:\.\w+)? import (\(?[^)\n]*\)?)$', repl, text, flags=re.M)
    text = re.sub(r'^from center\.models\.choices import (.+)$', r'from center.choices import \1', text, flags=re.M)
    # cross-app foreign keys as strings
    for name, mod in HOME.items():
        app = mod.split('.')[0]
        text = re.sub(rf'\bmodels\.(ForeignKey|OneToOneField|ManyToManyField)\(\s*["\']center\.{name}["\']',
                      lambda mo: f'models.{mo.group(1)}("{app}.{name}"', text)
        text = re.sub(rf'\bmodels\.(ForeignKey|OneToOneField|ManyToManyField)\(\s*["\']{name}["\']',
                      lambda mo: f'models.{mo.group(1)}("{app}.{name}"', text)
        text = re.sub(rf'\bmodels\.(ForeignKey|OneToOneField|ManyToManyField)\(\s*{name},',
                      lambda mo: f'models.{mo.group(1)}("{app}.{name}",', text)
    if text != orig:
        p.write_text(text, encoding='utf-8')
        changed += 1
print('files rewritten', changed)
