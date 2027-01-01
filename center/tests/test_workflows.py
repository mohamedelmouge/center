"""End-to-end workflows, driven through the app's own pages.

Each test posts the same form a person would use and then checks the rows that
landed in the database, so the assertions are about persisted records rather
than about rendered markup alone.
"""
from datetime import timedelta
from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse

from center import services
from center.tests.helpers import MANAGER_PASSWORD, make_manager
from attendance.models.attendance import Attendance
from center.models.center import Center
from exam.models.exam import Exam
from money.models.expense import Expense
from exam.models.grade import Grade
from groupe.models.group import Group
from payment.models.payment import Payment
from center.models.reference import Reference
from money.models.revenue import Revenue
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher


class WorkflowBase(TestCase):
    def setUp(self):
        self.center = Center.get()
        self.center.name = "سنتر الاختبار"
        self.center.owner = "المدير"
        self.center.currency = "ج.م"
        self.center.phone_code = "20"
        self.center.code_start = 1001
        self.center.save()
        self.stage = Stage.objects.create(name="ثانوي", sort=1)
        self.teacher = Teacher.objects.create(
            name="أ. تجريبي", subject="رياضيات", phone="01000000000", session_pay=Decimal("120")
        )
        self.today = services.today()
        self.month = services.month_key(self.today)
        self.manager = make_manager()
        self.assertTrue(self.client.login(username=self.manager.username, password=MANAGER_PASSWORD))

    def weekday_pks(self, *days):
        return [Reference.objects.get(kind="weekday", key=str(services.js_weekday(day))).pk for day in days]

    def make_group(self, name="مجموعة تجريبية", fee="400", weekdays=None):
        # The center runs two lessons a week: the form takes two (day, time) pairs.
        days = weekdays if weekdays is not None else self.weekday_pks(self.today)
        data = {
            "name": name,
            "stage": self.stage.pk,
            "teacher": self.teacher.pk,
            "sessions_per_month": "8",
            "monthly_fee": fee,
            "school_stage": "secondary",
            "school_grade": "1",
            "schedule-TOTAL_FORMS": "7",
            "schedule-INITIAL_FORMS": "0",
            "schedule-MIN_NUM_FORMS": "0",
            "schedule-MAX_NUM_FORMS": "7",
        }
        for index in range(7):
            if index < len(days):
                data[f"schedule-{index}-weekday"] = days[index]
                data[f"schedule-{index}-time"] = "16:00" if index == 0 else "18:00"
            else:
                data[f"schedule-{index}-weekday"] = ""
                data[f"schedule-{index}-time"] = ""
        response = self.client.post(reverse("group_new"), data, follow=True)
        self.assertEqual(response.status_code, 200)
        return Group.objects.get(name=name)

    def make_student(self, group, name="طالب تجريبي", code="1001"):
        response = self.client.post(
            reverse("student_new"),
            {
                "name": name,
                "code": code,
                "group": group.pk,
                "phone": "01000000001",
                "guardian_phone": "01000000002",
                "school_stage": "secondary",
                "school_grade": "1",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        return Student.objects.get(code=code)


class GroupAndStudentTests(WorkflowBase):
    def test_group_created_through_the_app_is_stored_with_its_schedule(self):
        group = self.make_group()
        self.assertEqual(group.sessions_per_month, 8)
        self.assertEqual(group.monthly_fee, Decimal("400.00"))
        self.assertEqual(group.weekday_keys(), [str(services.js_weekday(self.today))])
        self.assertEqual(group.teacher, self.teacher)

    def test_two_classes_of_the_same_subject_share_one_name_row(self):
        # The subject's name is stored once; the classes point at it by number.
        Group.objects.create(name="رياضيات", code="S1", sessions_per_month=8)
        Group.objects.create(name="رياضيات", code="S2", sessions_per_month=8)
        from groupe.models.subject import Subject

        self.assertEqual(Subject.objects.filter(name="رياضيات").count(), 1)
        self.assertEqual(Group.objects.filter(subject__name="رياضيات").count(), 2)
        self.assertEqual(Subject.objects.get(name="رياضيات").groups.count(), 2)

    def test_group_edit_updates_the_row(self):
        group = self.make_group()
        response = self.client.post(
            reverse("group_edit", args=[group.pk]),
            {
                "name": "اسم جديد",
                "stage": self.stage.pk,
                "teacher": self.teacher.pk,
                "schedule-TOTAL_FORMS": "7",
                "schedule-INITIAL_FORMS": "1",
                "schedule-MIN_NUM_FORMS": "0",
                "schedule-MAX_NUM_FORMS": "7",
                "schedule-0-weekday": self.weekday_pks(self.today)[0],
                "schedule-0-time": "17:30",
                "schedule-0-id": group.schedule_rows()[0].pk,
                "schedule-1-weekday": self.weekday_pks(self.today + timedelta(days=1))[0],
                "schedule-1-time": "19:00",
                "schedule-1-id": "",
                "sessions_per_month": "10",
                "monthly_fee": "500",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        group.refresh_from_db()
        self.assertEqual(group.name, "اسم جديد")
        self.assertEqual(group.sessions_per_month, 10)
        self.assertEqual(len(group.weekday_keys()), 2)

    def test_student_code_is_offered_from_the_database_not_a_constant(self):
        group = self.make_group()
        first = self.client.get(reverse("student_new"))
        self.assertContains(first, 'value="1001"')
        self.make_student(group, name="الأول", code="1001")
        second = self.client.get(reverse("student_new"))
        self.assertContains(second, 'value="1002"')
        self.make_student(group, name="التاني", code="1002")
        third = self.client.get(reverse("student_new"))
        self.assertContains(third, 'value="1003"')

    def test_duplicate_code_is_refused_with_a_clear_message(self):
        group = self.make_group()
        self.make_student(group, name="الأول", code="1001")
        response = self.client.post(
            reverse("student_new"),
            {
                "name": "طالب مكرر",
                "code": "1001",
                "group": group.pk,
                "paid_through": "",
            },
            follow=True,
        )
        self.assertEqual(Student.objects.filter(code="1001").count(), 1)
        self.assertContains(response, "الكود مستخدم بالفعل")

    def test_student_search_and_group_filter_read_from_the_database(self):
        group_a = self.make_group(name="مجموعة أ")
        group_b = self.make_group(name="مجموعة ب")
        self.make_student(group_a, name="سلمى إبراهيم", code="1001")
        self.make_student(group_b, name="كريم وليد", code="1002")
        response = self.client.get(reverse("students"), {"q": "سلمى"})
        self.assertContains(response, "سلمى إبراهيم")
        self.assertNotContains(response, "كريم وليد")
        response = self.client.get(reverse("students"), {"group": group_b.pk})
        self.assertContains(response, "كريم وليد")
        self.assertNotContains(response, "سلمى إبراهيم")


class AttendanceScanTests(WorkflowBase):
    def test_scan_records_attendance_and_takes_no_money(self):
        group = self.make_group()
        student = self.make_student(group, code="1004")
        response = self.client.post(reverse("attendance_scan"), {"code": "1004"}, follow=True)
        self.assertEqual(response.status_code, 200)
        record = Attendance.objects.get(student=student, date=self.today)
        self.assertEqual(record.group, group)
        self.assertEqual(record.status, Attendance.STATUS_PRESENT)
        self.assertIsNotNone(record.time)
        # billing is monthly, so a lesson never writes a payment
        self.assertEqual(Payment.objects.filter(student=student).count(), 0)
        self.assertContains(response, student.name)
        self.assertContains(response, "تم تسجيل الحضور")

    def test_second_scan_does_not_duplicate_the_record(self):
        group = self.make_group()
        student = self.make_student(group, code="1005")
        self.client.post(reverse("attendance_scan"), {"code": "1005"}, follow=True)
        response = self.client.post(reverse("attendance_scan"), {"code": "1005"}, follow=True)
        self.assertEqual(Attendance.objects.filter(student=student).count(), 1)
        self.assertContains(response, "مسجل حضور بالفعل")

    def test_unknown_code_writes_nothing_and_says_so(self):
        response = self.client.post(reverse("attendance_scan"), {"code": "9999"}, follow=True)
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertContains(response, "كود غير موجود")

    def test_monthly_payer_sees_the_collect_button_then_becomes_paid(self):
        group = self.make_group(fee="400")
        student = self.make_student(group, code="1006")
        response = self.client.post(reverse("attendance_scan"), {"code": "1006"}, follow=True)
        self.assertContains(response, "الشهر غير مدفوع")
        self.assertContains(response, "تحصيل اشتراك")
        self.assertEqual(Payment.objects.count(), 0)

        response = self.client.post(
            reverse("payment_collect"), {"student_id": student.pk}, follow=True
        )
        self.assertEqual(response.status_code, 200)
        student.refresh_from_db()
        self.assertEqual(student.paid_through, self.month)
        payment = Payment.objects.get(student=student)
        self.assertEqual(payment.amount, Decimal("400.00"))
        self.assertEqual(payment.kind, Payment.KIND_MONTH)

        response = self.client.get(reverse("students"))
        self.assertContains(response, "مدفوع")

    def test_attendance_persists_for_a_brand_new_client_session(self):
        group = self.make_group()
        student = self.make_student(group, code="1007")
        self.client.post(reverse("attendance_scan"), {"code": "1007"}, follow=True)
        # A second, separately signed-in session reads the row back from the database.
        fresh = Client()
        self.assertTrue(fresh.login(username=self.manager.username, password=MANAGER_PASSWORD))
        response = fresh.get(reverse("group_sheet", args=[group.pk]))
        self.assertContains(response, student.name)
        self.assertContains(response, "حاضر")
        self.assertEqual(Attendance.objects.filter(student=student).count(), 1)

    def test_marking_and_deleting_attendance_from_the_group_sheet(self):
        group = self.make_group()
        student = self.make_student(group, code="1008")
        self.client.post(
            reverse("group_mark", args=[group.pk]),
            {"student_id": student.pk, "status": "present"},
            follow=True,
        )
        record = Attendance.objects.get(student=student, group=group)
        self.assertEqual(record.status, Attendance.STATUS_PRESENT)
        self.client.post(reverse("attendance_delete", args=[record.pk]), follow=True)
        self.assertEqual(Attendance.objects.filter(student=student).count(), 0)

    def test_makeup_registers_a_student_from_another_group(self):
        group_a = self.make_group(name="مجموعة أ")
        group_b = self.make_group(name="مجموعة ب")
        student = self.make_student(group_a, name="طالب تعويض", code="1009")
        self.client.post(
            reverse("group_makeup", args=[group_b.pk]), {"student_id": student.pk}, follow=True
        )
        record = Attendance.objects.get(student=student, group=group_b)
        self.assertEqual(record.status, Attendance.STATUS_MAKEUP)

    def test_sessions_left_counts_only_this_month(self):
        from center.services import month_bounds

        group = self.make_group()
        student = self.make_student(group, code="1010")
        # two days inside this month, whatever today's date is - "yesterday" is
        # in the previous month on the first of the month
        first, last = month_bounds(self.month)
        Attendance.objects.create(student=student, group=group, date=first)
        Attendance.objects.create(student=student, group=group, date=last)
        Attendance.objects.create(
            student=student, group=group, date=self.today - timedelta(days=90)
        )
        self.assertEqual(services.remaining_sessions(student), 6)

    def test_whatsapp_link_uses_the_country_code_from_settings(self):
        group = self.make_group()
        student = self.make_student(group, code="1011")
        self.client.post(reverse("attendance_scan"), {"code": "1011"}, follow=True)
        response = self.client.get(reverse("group_whatsapp", args=[group.pk]) + "?kind=present")
        self.assertContains(response, "https://wa.me/20")
        self.assertContains(response, student.name)


class ExamTests(WorkflowBase):
    def test_grades_are_saved_then_updated_without_duplicates(self):
        group = self.make_group()
        first = self.make_student(group, name="الأول", code="1012")
        second = self.make_student(group, name="التاني", code="1013")
        response = self.client.post(
            reverse("exam_new"),
            {"title": "امتحان الوحدة", "group": group.pk, "date": self.today.isoformat(), "max_score": "20"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        exam = Exam.objects.get(title="امتحان الوحدة")
        self.client.post(
            reverse("exam_grades", args=[exam.pk]),
            {f"score_{first.pk}": "17", f"score_{second.pk}": "12"},
            follow=True,
        )
        self.assertEqual(Grade.objects.filter(exam=exam).count(), 2)
        self.assertEqual(Grade.objects.get(exam=exam, student=first).score, Decimal("17.00"))
        self.client.post(
            reverse("exam_grades", args=[exam.pk]), {f"score_{first.pk}": "19"}, follow=True
        )
        self.assertEqual(Grade.objects.filter(exam=exam).count(), 1)
        self.assertEqual(Grade.objects.get(exam=exam, student=first).score, Decimal("19.00"))

    def test_score_above_the_maximum_is_refused(self):
        group = self.make_group()
        student = self.make_student(group, code="1014")
        exam = Exam.objects.create(group=group, title="امتحان", date=self.today, max_score=Decimal("20"))
        response = self.client.post(
            reverse("exam_grades", args=[exam.pk]), {f"score_{student.pk}": "50"}, follow=True
        )
        self.assertEqual(Grade.objects.filter(exam=exam).count(), 0)
        self.assertContains(response, "الدرجة لازم تكون بين")


class MoneyTests(WorkflowBase):
    def test_expense_and_revenue_move_the_totals_shown(self):
        self.client.post(
            reverse("expense_add"),
            {"date": self.today.isoformat(), "title": "إيجار", "amount": "1200", "category": "إيجار"},
            follow=True,
        )
        self.client.post(
            reverse("revenue_add"),
            {"date": self.today.isoformat(), "title": "مذكرات", "amount": "300", "category": "مذكرات"},
            follow=True,
        )
        self.assertEqual(Expense.objects.count(), 1)
        self.assertEqual(Revenue.objects.count(), 1)
        self.assertEqual(services.expenses_of(self.month)["total"], Decimal("1200.00"))
        self.assertEqual(services.revenue_of(self.month)["total"], Decimal("300.00"))
        self.assertEqual(services.net_of(self.month), Decimal("-900.00"))
        response = self.client.get(reverse("money"))
        self.assertContains(response, "1,200")
        self.assertContains(response, "300")

    def test_teacher_due_counts_distinct_attendance_days(self):
        from center.services import month_bounds

        group = self.make_group()
        first = self.make_student(group, name="الأول", code="1015")
        second = self.make_student(group, name="التاني", code="1016")
        # two different days of this month, not "today" and "two days ago"
        day_one, day_two = month_bounds(self.month)
        Attendance.objects.create(student=first, group=group, date=day_one)
        Attendance.objects.create(student=second, group=group, date=day_one)
        Attendance.objects.create(student=first, group=group, date=day_two)
        self.assertEqual(services.teacher_sessions(self.teacher, self.month), 2)
        self.assertEqual(services.teacher_due(self.teacher, self.month), Decimal("240.00"))
        response = self.client.get(reverse("teachers"))
        self.assertContains(response, "240")

    def test_currency_change_shows_up_on_every_page(self):
        group = self.make_group()
        self.make_student(group, code="1017")
        response = self.client.post(
            reverse("settings"),
            {"name": "سنتر الاختبار", "owner": "المدير", "currency": "ريال", "phone_code": "966", "code_start": "1001"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Center.get().currency, "ريال")
        response = self.client.get(reverse("students"))
        self.assertContains(response, "ريال")
        self.assertNotContains(response, "ج.م")


class ReportAndDeliveryTests(WorkflowBase):
    def test_report_month_filter_uses_the_requested_month(self):
        group = self.make_group()
        student = self.make_student(group, code="1018")
        Attendance.objects.create(student=student, group=group, date=self.today)
        this_month = self.client.get(reverse("reports"), {"month": self.month})
        self.assertContains(this_month, student.name)
        old_month = self.client.get(reverse("reports"), {"month": "2020-01"})
        self.assertEqual(old_month.status_code, 200)

    def test_backup_download_contains_the_rows(self):
        group = self.make_group()
        self.make_student(group, code="1019")
        response = self.client.get(reverse("backup"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        payload = response.json()
        self.assertEqual(len(payload["tables"]["students"]), 1)
        self.assertEqual(payload["tables"]["students"][0]["code"], "1019")
        self.assertEqual(len(payload["tables"]["groups"]), 1)

    def test_wipe_empties_the_business_tables(self):
        group = self.make_group()
        student = self.make_student(group, code="1020")
        Attendance.objects.create(student=student, group=group, date=self.today)
        response = self.client.post(reverse("wipe"), follow=True)
        self.assertEqual(response.status_code, 200)
        for model in (Student, Group, Attendance, Payment, Teacher, Stage):
            self.assertEqual(model.objects.count(), 0, model.__name__)

    def test_demo_data_is_optional_and_flagged_as_sample(self):
        response = self.client.get(reverse("dashboard"))
        self.assertNotContains(response, "البيانات المعروضة تجريبية")
        self.client.post(reverse("load_demo"), follow=True)
        self.assertTrue(Center.get().demo_data)
        self.assertEqual(Student.objects.count(), 14)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "البيانات المعروضة تجريبية")
        self.client.post(reverse("wipe"), follow=True)
        self.assertFalse(Center.get().demo_data)
        self.assertEqual(Student.objects.count(), 0)

    def test_cards_page_renders_a_barcode_per_student(self):
        group = self.make_group()
        self.make_student(group, name="الأول", code="1021")
        self.make_student(group, name="التاني", code="1022")
        response = self.client.get(reverse("cards"), {"group": group.pk})
        self.assertEqual(response.content.decode().count('<div class="id-card">'), 2)
        self.assertContains(response, "1021")
