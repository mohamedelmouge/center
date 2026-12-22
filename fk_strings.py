"""Cross-app foreign keys become string references."""
import re
from pathlib import Path
NEW = Path('/tmp/work/new')
HOME = {
 'Center': 'center', 'Stage': 'center', 'Reference': 'center', 'Notice': 'center', 'NoticeRead': 'center',
 'ApiToken': 'api', 'Session': 'api', 'Device': 'api', 'Group': 'groupe', 'Schedule': 'groupe',
 'Student': 'student', 'Enrollment': 'student', 'Teacher': 'teacher', 'Assistant': 'assistant',
 'AssistantShift': 'assistant', 'AssistantMonthNotice': 'assistant', 'Subscription': 'payment',
 'Payment': 'payment', 'Expense': 'money', 'Revenue': 'money', 'Attendance': 'attendance',
 'SyncMark': 'attendance', 'Exam': 'exam', 'Grade': 'exam', 'Video': 'video',
}
APPS = {'api','assistant','attendance','barcode','center','exam','groupe','manager','money','payment',
        'report','student','teacher','video'}
changed = 0
for p in NEW.rglob('*.py'):
    if p.relative_to(NEW).parts[0] not in APPS: continue
    text = p.read_text(encoding='utf-8'); orig = text
    for name, app in HOME.items():
        text = re.sub(rf'\bmodels\.(ForeignKey|OneToOneField|ManyToManyField)\(\s*["\']center\.{name}["\']',
                      lambda mo: f'models.{mo.group(1)}("{app}.{name}"', text)
        text = re.sub(rf'\bmodels\.(ForeignKey|OneToOneField|ManyToManyField)\(\s*["\']{name}["\']',
                      lambda mo: f'models.{mo.group(1)}("{app}.{name}"', text)
        text = re.sub(rf'\bmodels\.(ForeignKey|OneToOneField|ManyToManyField)\(\s*{name},',
                      lambda mo: f'models.{mo.group(1)}("{app}.{name}",', text)
    if text != orig:
        p.write_text(text, encoding='utf-8'); changed += 1
print('fk rewritten', changed)
