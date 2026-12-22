"""AST splitter: old center monolith -> domain/person modules with fixed imports."""
import ast, builtins, sys
from pathlib import Path

OLD = Path('/tmp/work/old')
NEW = Path('/tmp/work/new')

# ---------------------------------------------------------------- target map
# old file -> {target file: [symbols]}  ('*' = module-level assignments/docstring)
MAP = {}

MAP['center/models.py'] = {
 'center/models/center.py': ['Reference', 'Center', 'Stage'],
 'center/models/groups.py': ['Group', 'Schedule'],
 'center/models/people.py': ['Teacher', 'Assistant', 'AssistantShift', 'AssistantMonthNotice'],
 'center/models/students.py': ['Student', 'Enrollment'],
 'center/models/money.py': ['Subscription', 'Payment', 'Expense', 'Revenue'],
 'center/models/attendance.py': ['Attendance', 'SyncMark'],
 'center/models/exams.py': ['Exam', 'Grade'],
 'center/models/videos.py': ['Video'],
 'center/models/notices.py': ['Notice', 'NoticeRead'],
 'center/models/tokens.py': ['ApiToken', 'Session'],
 'center/models/devices.py': ['Device'],
}

MAP['center/services.py'] = {
 'center/services/dates.py': ['js_weekday','today','now_time','month_key','month_bounds','month_label',
                              'date_label','weekday_label','next_session_date','month_after'],
 'center/services/format.py': ['*','currency','format_money','_round1','_num'],
 'center/services/school.py': ['school_grade_options','clean_school','SchoolMismatch','school_match'],
 'center/services/codes.py': ['next_student_code','next_group_code','split_card','card_code','card_lookup'],
 'center/services/counts.py': ['counts','recent_activity'],
 'groupe/services.py': ['enrolled_students','students_in_group','enrolled_count','is_enrolled',
                        'sync_enrollments','add_to_group','groups_today','group_stats','attendance_map',
                        'session_for'],
 'attendance/services.py': ['record_attendance','scan_student','scan_many','mark_present','mark_makeup',
                            'record_makeup','sync_marks','_sync_one','_reject'],
 'payment/services.py': ['attended_this_month','sessions_per_month','remaining_sessions','fee_for',
                         'month_paid','monthly_fee','unpaid_rows','unpaid_count','owed_month',
                         'collect_month','student_paid_total','student_payments_by_month'],
 'money/services.py': ['revenue_of','expenses_of','net_of','day_revenue'],
 'exam/services.py': ['student_grade_rows','student_average'],
 'video/services.py': ['youtube_id','video_thumb','student_videos','video_row'],
 'report/services.py': ['teacher_sessions','teacher_due','attendance_rate','group_report','absent_ranking',
                        'manager_snapshot','student_attendance_by_month'],
 'assistant/services.py': ['late_minutes','shift_row','open_shift','last_open_shift','assistant_check_in',
                           'assistant_check_out','assistant_day_state','assistant_month_stats','assistant_log',
                           'assistant_month_body','send_assistant_month_notice','ensure_assistant_month_notices',
                           'assistants_overview'],
}

MAP['center/views.py'] = {
 'center/views.py': ['home','_form_errors'],
 'manager/dashboard/views.py': ['dashboard'],
 'manager/attendance/views.py': ['attendance_page','attendance_scan','attendance_bulk','attendance_delete',
                                 'group_sheet','group_mark','group_makeup','group_whatsapp'],
 'manager/students/views.py': ['students_page','student_form','student_delete'],
 'manager/groups/views.py': ['groups_page','group_form','group_delete','group_enroll'],
 'manager/exams/views.py': ['exams_page','exam_form','exam_grades','exam_delete'],
 'manager/payments/views.py': ['payments_page','payment_add','payment_collect','payment_delete'],
 'manager/money/views.py': ['money_page','expense_add','revenue_add','expense_delete','revenue_delete'],
 'manager/teachers/views.py': ['teachers_page','teacher_form','teacher_delete','_filter_school','_by_school'],
 'manager/reports/views.py': ['reports_page'],
 'manager/cards/views.py': ['cards_page'],
 'manager/videos/views.py': ['videos_page','video_add','video_toggle','video_delete'],
 'manager/settings/views.py': ['settings_page','_month_options','stage_add','stage_delete','backup','wipe'],
 'manager/apps/views.py': ['app_publish','student_app_publish','app_latest','app_download','student_app_latest',
                           'student_app_download','_release','_student_release','_read_app_version',
                           '_read_student_app'],
 'manager/devices/views.py': ['device_target'],
 'manager/assistants/views.py': ['assistants_page','assistant_shift_start','assistant_notice'],
}

MAP['center/accounts.py'] = {
 'center/auth/views.py': ['login_view','logout_view','setup_view','_fail_key','_record_failure','_safe_next',
                          '_landing_for','_any_manager_exists'],
 'manager/accounts/views.py': ['accounts_page','_account_error','account_create','account_password',
                               'account_toggle','account_delete','assistant_create','assistant_toggle'],
}

MAP['center/access.py'] = {
 'center/access/roles.py': ['student_profile','assistant_profile','role_of','manager_count'],
 'center/access/guards.py': ['_login_redirect','_denied','management_required','student_required'],
}

MAP['center/context.py'] = {
 'center/context/nav.py': ['manager_nav_items','student_nav_items','nav_items'],
 'center/context/active.py': ['_mark_active'],
 'center/context/context.py': ['center_context'],
}

MAP['center/portal.py'] = {
 'student/home/views.py': ['_me','_next_session_for','home'],
 'student/attendance/views.py': ['attendance_page'],
 'student/grades/views.py': ['grades_page'],
 'student/payments/views.py': ['payments_page'],
 'student/card/views.py': ['card_page'],
}

MAP['center/api.py'] = {
 'student/app/auth.py': ['api_student','ping','_account_for_number','login','logout'],
 'student/app/home.py': ['home','_student_payload','_month_summary','_months_with_labels'],
 'student/app/sync.py': ['sync_snapshot'],
 'student/app/attendance.py': ['attendance','_attendance_rows'],
 'student/app/grades.py': ['grades','_grade_rows'],
 'student/app/payments.py': ['payments','_payment_rows'],
 'student/app/card.py': ['card'],
 'student/app/videos.py': ['videos','_video_payload'],
}

MAP['center/api_manager.py'] = {
 'manager/app/base.py': ['_body','_invalid','_parse_money','_parse_date','api_manager','_manager_only',
                         '_assistant','_group_in_scope','_student_in_scope','_scoped_group_ids',
                         '_strip_money','_manager_payload','_touch_device'],
 'manager/app/auth.py': ['ping','login','logout','me'],
 'manager/app/dashboard.py': ['home','_month_payload','_day_payload'],
 'manager/app/groups.py': ['groups','_day_from_request','group_detail','group_enroll','group_mark',
                           '_group_payload','_roster_rows'],
 'manager/app/attendance.py': ['attendance_scan_bulk','attendance_scan','attendance_makeup','attendance_delete',
                               '_attendance_row'],
 'manager/app/students.py': ['students','student_detail','_student_from_body','_apply_subjects',
                             '_attended_counts','_subject_rows','_student_row','_SchoolProbe'],
 'manager/app/payments.py': ['payments','_unpaid_row','payment_collect','payment_add','payment_scan',
                             '_payment_row'],
 'manager/app/reports.py': ['reports'],
 'manager/app/sync.py': ['sync_snapshot','sync_marks'],
 'assistant/app/shifts.py': ['assistant_me','assistant_checkin','assistant_checkout','_shift_message',
                             '_shift_payload'],
 'assistant/app/notices.py': ['notices','notices_read'],
 'assistant/app/roster.py': ['assistants','assistant_detail','_assistant_public'],
}

MAP['center/apibase.py'] = {
 'api/json.py': ['json_response','error'],
 'api/tokens.py': ['token_from','issue_token','fail_key','record_failure','money_payload','center_payload',
                   'date_payload'],
}

MAP['center/forms.py'] = {
 'manager/settings/forms.py': ['CenterForm','StageForm'],
 'teacher/forms.py': ['TeacherForm'],
 'groupe/forms.py': ['GroupForm','ScheduleForm','clean_schedule_formset'],
 'student/forms.py': ['StudentForm'],
 'exam/forms.py': ['_TodayForm','ExamForm'],
 'payment/forms.py': ['PaymentForm'],
 'money/forms.py': ['ExpenseForm','RevenueForm'],
 'center/auth/forms.py': ['LoginForm','ManagerSetupForm'],
 'student/account/forms.py': ['StudentAccountForm','StudentPasswordForm'],
 'assistant/forms.py': ['AssistantForm'],
}

MAP['center/qr.py'] = {
 'barcode/qr/tables.py': ['_build_tables','_rs_generator','_rs_remainder','_capacity_bytes','_choose_version',
                          '_codewords','_interleave'],
 'barcode/qr/encoder.py': ['_multiply','_blank','_place_finder','_place_alignment','_place_timing',
                           '_reserve_format','_draw_format','_place_data','_mask_bit','_apply_mask','_penalty',
                           'qr_matrix'],
 'barcode/qr/render.py': ['qr_svg'],
}

MAP['center/barcode.py'] = {
 'barcode/code128.py': ['*','code128_values','barcode_svg'],
}

MAP['center/demo.py'] = {
 'center/demo/people.py': ['_weekday_ref','*'],
 'center/demo/groups.py': ['groups'],
 'center/demo/students.py': ['students'],
 'center/demo/money.py': ['money'],
 'center/demo/exams.py': ['exams'],
 'center/demo/videos.py': ['videos'],
}

# old module name -> new dotted module (for `from . import X` / `from .X import Y` fallbacks)
HOME = {
 'services': 'center.services', 'access': 'center.access', 'context': 'center.context',
 'models': 'center.models', 'qr': 'barcode.qr', 'barcode': 'barcode.code128',
 'apibase': 'api.tokens', 'demo': 'center.demo',
 'forms': None, 'views': None, 'accounts': None, 'api': None, 'api_manager': None,
 'portal': None, 'urls': None, 'tests': None,
}

SPECIAL_DEFS = {'logger': ('import logging', 'logger = logging.getLogger(__name__)')}

# ---------------------------------------------------------------- extraction
def items_of(path):
    src = Path(path).read_text(encoding='utf-8')
    lines = src.splitlines()
    tree = ast.parse(src)
    out = {'doc': ast.get_docstring(tree, clean=False), 'imports': [], 'defs': {}, 'assigns': []}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            out['imports'].append((node.lineno, node.end_lineno, ast.get_source_segment(src, node)))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = min([node.lineno] + [d.lineno for d in getattr(node, 'decorator_list', [])])
            out['defs'][node.name] = ('\n'.join(lines[start-1:node.end_lineno]), start)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            names = []
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    names.append(t.id)
                elif isinstance(t, (ast.Tuple, ast.List)):
                    names += [e.id for e in t.elts if isinstance(e, ast.Name)]
            seg = '\n'.join(lines[node.lineno-1:node.end_lineno])
            out['assigns'].append((names, seg, node.lineno))
    return out

def alias_table(all_items):
    """name -> import statement, from every old module header."""
    table = {}
    clash = []
    for path, it in all_items.items():
        for _, _, seg in it['imports']:
            node = ast.parse(seg).body[0]
            if isinstance(node, ast.Import):
                for a in node.names:
                    name = a.asname or a.name.split('.')[0]
                    stmt = f"import {a.name}" + (f" as {a.asname}" if a.asname else "")
                    if name in table and table[name] != stmt: clash.append((name, table[name], stmt))
                    table.setdefault(name, stmt)
            else:
                mod = node.module or ''
                level = '.' * node.level
                for a in node.names:
                    if a.name == '*': continue
                    name = a.asname or a.name
                    stmt = f"from {level}{mod} import {a.name}" + (f" as {a.asname}" if a.asname else "")
                    if name in table and table[name] != stmt: clash.append((name, table[name], stmt))
                    table.setdefault(name, stmt)
    return table, clash

def free_names(source, filename):
    import symtable
    top = symtable.symtable(source, filename, 'exec')
    defined = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported()}
    free = set()
    def walk(t):
        for s in t.get_symbols():
            if s.is_global() and s.is_referenced() and s.get_name() not in defined:
                free.add(s.get_name())
        for c in t.get_children():
            walk(c)
    walk(top)
    for s in top.get_symbols():
        if s.is_referenced() and not s.is_assigned() and not s.is_imported():
            free.add(s.get_name())
    return free

# ---------------------------------------------------------------- emit
STDLIB = set(sys.stdlib_module_names)

def build():
    all_items = {p: items_of(OLD / p) for p in MAP}
    aliases, clashes = alias_table(all_items)
    symbols = {}
    for old, targets in MAP.items():
        for target, names in targets.items():
            mod = target[:-3].replace('/', '.')
            for n in names:
                if n == '*': continue
                symbols[n] = mod
    leftovers = []
    out = {}
    for old, targets in MAP.items():
        it = all_items[old]
        plan = {t: [] for t in targets}
        star_target = None
        for t, names in targets.items():
            if '*' in names: star_target = t
        for name, seg in it['defs'].items():
            hit = [t for t, ns in targets.items() if name in ns]
            if not hit: leftovers.append((old, name)); continue
            plan[hit[0]].append((it['defs'] and 0, name, seg))
        for names, seg, line in it['assigns']:
            hit = [t for t, ns in targets.items() if any(n in ns for n in names)]
            if hit:
                for t in hit: plan[t].append((line, names[0], seg))
            elif star_target:
                plan[star_target].append((line, names[0] if names else '_', seg))
            else:
                leftovers.append((old, names))
        for t, segs in plan.items():
            segs.sort(key=lambda s: (s[0] if isinstance(s[0], int) else 0))
            body = '\n\n\n'.join(s[2] for s in segs)
            out[t] = body
    return out, symbols, aliases, clashes, leftovers

def emit(out, symbols, aliases):
    NEW.mkdir(parents=True, exist_ok=True)
    problems = {}
    for target, body in out.items():
        src = body if body.strip() else 'pass\n'
        try:
            free = free_names(src, target)
        except SyntaxError as exc:
            problems.setdefault(target, []).append(f'SYNTAX {exc}')
            continue
        std, third, local = [], [], []
        for name in sorted(free):
            if name in symbols:
                mod = symbols[name]
                local.append(f'from {mod} import {name}')
            elif name in aliases:
                stmt = aliases[name]
                if stmt.startswith('from .') or stmt.startswith('from . '):
                    problems.setdefault(target, []).append(f'REL {name}: {stmt}')
                else:
                    (std if stmt.split()[1].split('.')[0] in STDLIB else third).append(stmt)
            elif name == 'logger':
                std.append('import logging')
                third.append('logger = logging.getLogger(__name__)')
            elif hasattr(builtins, name):
                continue
            else:
                problems.setdefault(target, []).append(f'UNRESOLVED {name}')
        header = []
        for group in (std, third, local):
            if group:
                header.extend(sorted(set(group)))
                header.append('')
        text = '\n'.join(header) + '\n' + src.rstrip() + '\n'
        path = NEW / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    return problems

if __name__ == '__main__':
    out, symbols, aliases, clashes, leftovers = build()
    problems = emit(out, symbols, aliases)
    print('FILES', len(out))
    print('LEFTOVERS', leftovers)
    print('CLASHES', clashes)
    for t, p in problems.items():
        print('--', t, p)
