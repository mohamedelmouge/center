import re
from pathlib import Path
NEW = Path('/tmp/work/new')
MODELS = ['Reference','Center','Stage','Group','Schedule','Teacher','Assistant','AssistantShift',
          'AssistantMonthNotice','Student','Enrollment','Subscription','Payment','Expense','Revenue',
          'Attendance','SyncMark','Exam','Grade','Video','Notice','NoticeRead','ApiToken','Session','Device']
files = [p for p in sorted((NEW/'center/models').glob('*.py')) if p.name not in ('__init__.py','choices.py')]
mod = {p.stem: p for p in files}
graph = {}
for stem, p in mod.items():
    graph[stem] = {m for m in mod if re.search(r'from center\.models\.' + m + r' import', p.read_text(encoding='utf-8'))}
for stem, p in mod.items():
    lines = p.read_text(encoding='utf-8').splitlines()
    deferred, keep = [], []
    for l in lines:
        mo = re.match(r'from center\.models\.(\w+) import (.+)$', l)
        if mo and any(t.strip() in MODELS for t in mo.group(2).split(',')):
            target = mo.group(1)
            if stem in graph.get(target, set()):   # mutual: defer
                deferred.append(l); continue
        keep.append(l)
    body = '\n'.join(keep)
    for m in MODELS:
        body = re.sub(r'\bmodels\.(ForeignKey|OneToOneField|ManyToManyField)\(\s*' + m + r'\b',
                      lambda mo: f'models.{mo.group(1)}("center.{m}"', body)
    out = body.rstrip() + '\n'
    if deferred:
        out += '\n\n# Imported last: these two model modules refer to each other.\n' + '\n'.join(deferred) + '\n'
    if stem in ('students', 'groups'):
        out = re.sub(r'from center\.models\.choices import .*\n', '', out)
        out = 'from center.models.choices import SCHOOL_GRADES, SCHOOL_STAGE_CHOICES\n' + out
    p.write_text(out, encoding='utf-8')
print('patched models', {k: sorted(v) for k, v in graph.items() if v})
