"""A student in more than one subject, and each subject paid on its own.

The rules this file protects:

* a student is enrolled in the subjects he attends, and every screen that lists
  a group's students reads those enrollments - the sheet, the cards, the exam
  grades, the reports and the phone's roster;
* the month is paid per subject: collecting one subject does not pay the other,
  and the unpaid list has one row per subject;
* a card still names the subject it is for, and a card for a subject he is not
  in is refused;
* the web form and the app both write the subjects, and a subject he leaves is
  switched off rather than deleted, so its history survives.
"""
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from center import services
from attendance.models.attendance import Attendance
from center.models.center import Center
from student.models.enrollment import Enrollment
from exam.models.exam import Exam
from exam.models.grade import Grade
from groupe.models.group import Group
from payment.models.payment import Payment
from center.models.reference import Reference
from student.models.student import Student
from payment.models.subscription import Subscription

User = get_user_model()


def make_group(name, code, fee="400", per=8):
    return Group.objects.create(
        name=name, code=code, monthly_fee=Decimal(fee), sessions_per_month=per,
        session_price=Decimal("60"), school_stage="secondary", school_grade="1",
    )


class SubjectsBase(TestCase):
    def setUp(self):
        center = Center.get()
        center.name = "سنتر النور"
        center.currency = "ج.م"
        center.save()
        for index, label in enumerate(
            ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"]
        ):
            Reference.objects.get_or_create(
                kind=Reference.KIND_WEEKDAY, key=str(index), defaults={"label": label, "sort": index}
            )

        self.maths = make_group("رياضيات", "M1", "400")
        self.english = make_group("إنجليزي", "E1", "350")
        self.physics = make_group("فيزياء", "P1", "500")

        self.ali = Student.objects.create(name="علي", code="1001", group=self.maths)
        self.mona = Student.objects.create(name="منى", code="1002", group=self.english)

        self.manager = User.objects.create_user(
            username="manager", password="manager-pass", first_name="خالد", is_staff=True
        )
        self.client.login(username="manager", password="manager-pass")

    def enroll(self, student, group, fee=None):
        row, _created = Enrollment.objects.get_or_create(student=student, group=group)
        if fee is not None:
            row.fee = Decimal(fee)
            row.active = True
            row.save()
        return row


class EnrollmentBasicsTests(SubjectsBase):
    def test_a_student_is_enrolled_in_his_main_subject_on_save(self):
        rows = list(self.ali.enrollments.filter(active=True).values_list("group__name", flat=True))
        self.assertEqual(rows, ["رياضيات"])

    def test_a_student_can_hold_several_subjects(self):
        self.enroll(self.ali, self.english)
        self.assertEqual(
            sorted(row.group.name for row in self.ali.enrollments.filter(active=True)),
            ["إنجليزي", "رياضيات"],
        )

    def test_a_student_with_no_enrollment_rows_is_still_on_his_group_sheet(self):
        # a row written before subjects existed: the model would enroll him now,
        # so the rows are removed to reproduce it.
        self.ali.enrollments.all().delete()
        self.ali.refresh_from_db()
        self.assertEqual([student.name for student in services.students_in_group(self.maths)], ["علي"])
        self.assertEqual(services.group_stats(self.maths)["total"], 1)

    def test_an_inactive_enrollment_is_off_the_roster(self):
        row = self.ali.enrollments.get(group=self.maths)
        row.active = False
        row.save(update_fields=["active"])
        self.assertEqual(list(services.students_in_group(self.maths)), [])


class ScreensFollowTheEnrollmentsTests(SubjectsBase):
    def setUp(self):
        super().setUp()
        self.enroll(self.ali, self.english)

    def test_the_second_subject_sheet_lists_him(self):
        response = self.client.get(f"/manage/groups/{self.english.pk}/sheet/")
        self.assertContains(response, "علي")
        self.assertEqual(services.group_stats(self.english)["total"], 2)

    def test_the_cards_page_prints_a_barcode_per_subject(self):
        response = self.client.get(f"/manage/cards/?group={self.english.pk}")
        body = response.content.decode()
        self.assertIn("1001#M1", body)
        self.assertIn("1001#E1", body)

    def test_the_exam_grades_of_the_second_subject_include_him(self):
        exam = Exam.objects.create(group=self.english, title="امتحان", date=services.today())
        response = self.client.get(f"/manage/exams/{exam.pk}/grades/")
        self.assertContains(response, "علي")

    def test_the_reports_count_him_in_both_subjects(self):
        rows = {row["group"].name: row for row in services.group_report()}
        self.assertEqual(rows["رياضيات"]["present"], 0)
        self.assertEqual(rows["إنجليزي"]["present"], 0)

    def test_the_scan_records_the_subject_the_card_names(self):
        answer = services.scan_student("1001#E1")
        self.assertEqual(answer["status"], "ok")
        self.assertEqual(answer["group"], self.english)
        self.assertTrue(Attendance.objects.filter(student=self.ali, group=self.english).exists())

    def test_a_card_for_a_subject_he_is_not_in_is_refused(self):
        answer = services.scan_student("1001#P1")
        self.assertEqual(answer["status"], "not_enrolled")
        self.assertFalse(Attendance.objects.filter(student=self.ali, group=self.physics).exists())

    def test_the_student_list_filters_by_any_of_his_subjects(self):
        response = self.client.get(f"/manage/students/?group={self.english.pk}")
        self.assertContains(response, "علي")
        self.assertContains(response, "منى")


class PerSubjectMoneyTests(SubjectsBase):
    def setUp(self):
        super().setUp()
        self.enroll(self.ali, self.english)

    def test_each_subject_carries_its_own_price(self):
        self.assertEqual(services.fee_for(self.ali, self.maths), Decimal("400"))
        self.assertEqual(services.fee_for(self.ali, self.english), Decimal("350"))

    def test_a_students_own_amount_for_one_subject_is_used(self):
        self.enroll(self.ali, self.english, fee="300")
        self.assertEqual(services.fee_for(self.ali, self.english), Decimal("300"))
        self.assertEqual(services.fee_for(self.ali, self.maths), Decimal("400"))

    def test_paying_one_subject_does_not_pay_the_other(self):
        services.collect_month(self.ali, group=self.maths)
        self.assertTrue(services.month_paid(self.ali, group=self.maths))
        self.assertFalse(services.month_paid(self.ali, group=self.english))

    def test_two_subjects_in_one_month_are_two_rows(self):
        services.collect_month(self.ali, group=self.maths)
        services.collect_month(self.ali, group=self.english)
        key = services.month_key()
        rows = Subscription.objects.filter(student=self.ali, month=key)
        self.assertEqual(rows.count(), 2)
        self.assertEqual(
            sorted(str(row.amount) for row in rows), ["350.00", "400.00"]
        )

    def test_the_unpaid_list_has_one_row_per_unpaid_subject(self):
        services.collect_month(self.ali, group=self.maths)
        rows = services.unpaid_rows()
        pairs = sorted((row["student"].code, row["group"].name) for row in rows)
        self.assertIn(("1001", "إنجليزي"), pairs)
        self.assertNotIn(("1001", "رياضيات"), pairs)
        self.assertIn(("1002", "إنجليزي"), pairs)

    def test_the_payments_page_collects_for_one_subject(self):
        response = self.client.post(
            "/manage/payments/collect/",
            {"student_id": self.ali.pk, "group_id": self.english.pk},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(services.month_paid(self.ali, group=self.english))
        self.assertFalse(services.month_paid(self.ali, group=self.maths))

    def test_the_collected_amount_is_the_subjects_price(self):
        _subscription, payment = services.collect_month(self.ali, group=self.english)
        self.assertEqual(payment.amount, Decimal("350"))
        self.assertIn("إنجليزي", payment.note)

    def test_a_student_with_two_subjects_owes_both(self):
        self.assertEqual(self.ali.monthly_due, Decimal("750"))


class StudentFormSubjectsTests(SubjectsBase):
    def form_data(self, **overrides):
        data = {
            "name": "علي",
            "code": "1001",
            "group": str(self.maths.pk),
            "phone": "",
            "guardian_phone": "",
            "pay_type": Student.PAY_MONTH,
            "session_price": "0",
            "monthly_fee": "0",
            "paid_through": "",
            "school_stage": "secondary",
            "school_grade": "1",
            "groups": [str(self.maths.pk)],
        }
        data.update(overrides)
        return data

    def test_the_form_saves_the_subjects_he_picked(self):
        self.client.post(
            f"/manage/students/{self.ali.pk}/edit/",
            self.form_data(groups=[str(self.maths.pk), str(self.english.pk)]),
        )
        self.assertEqual(
            sorted(row.group.name for row in self.ali.enrollments.filter(active=True)),
            ["إنجليزي", "رياضيات"],
        )

    def test_removing_a_subject_switches_it_off_and_keeps_its_history(self):
        self.enroll(self.ali, self.english)
        Attendance.objects.create(student=self.ali, group=self.english, date=services.today())
        self.client.post(
            f"/manage/students/{self.ali.pk}/edit/", self.form_data(groups=[str(self.maths.pk)])
        )
        row = Enrollment.objects.get(student=self.ali, group=self.english)
        self.assertFalse(row.active)
        self.assertTrue(Attendance.objects.filter(student=self.ali, group=self.english).exists())

    def test_the_main_subject_is_kept_even_if_it_was_not_ticked(self):
        self.client.post(
            f"/manage/students/{self.ali.pk}/edit/",
            self.form_data(groups=[str(self.english.pk)]),
        )
        self.assertTrue(
            Enrollment.objects.filter(student=self.ali, group=self.maths, active=True).exists()
        )

    def test_a_new_student_can_be_created_in_two_subjects(self):
        self.client.post(
            "/manage/students/new/",
            self.form_data(code="1010", name="سالي", groups=[str(self.maths.pk), str(self.physics.pk)]),
        )
        student = Student.objects.get(code="1010")
        self.assertEqual(
            sorted(row.group.name for row in student.enrollments.filter(active=True)),
            ["رياضيات", "فيزياء"],
        )


class AppSubjectsTests(SubjectsBase):
    def token(self):
        response = self.client.post(
            "/api/manage/login/",
            data=json.dumps({"username": "manager", "password": "manager-pass"}),
            content_type="application/json",
        )
        return response.json()["token"]

    def post(self, path, payload):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token()}",
        )

    def get(self, path):
        return self.client.get(path, HTTP_AUTHORIZATION=f"Bearer {self.token()}")

    def test_the_app_creates_a_student_in_two_subjects(self):
        response = self.post(
            "/api/manage/students/",
            {
                "name": "سالي",
                "code": "1010",
                "group_id": self.maths.pk,
                "group_ids": [self.maths.pk, self.physics.pk],
                "school_stage": "secondary",
                "school_grade": "1",
            },
        )
        self.assertEqual(response.status_code, 201, response.content)
        student = Student.objects.get(code="1010")
        self.assertEqual(student.enrollments.filter(active=True).count(), 2)

    def test_the_app_edits_the_subjects(self):
        self.enroll(self.ali, self.english)
        response = self.post(
            f"/api/manage/students/{self.ali.pk}/",
            {"name": "علي", "code": "1001", "group_id": self.maths.pk, "group_ids": [self.maths.pk]},
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(Enrollment.objects.get(student=self.ali, group=self.english).active)

    def test_the_student_payload_carries_every_subject(self):
        self.enroll(self.ali, self.english)
        body = self.get(f"/api/manage/students/{self.ali.pk}/").json()
        names = sorted(row["name"] for row in body["student"]["subjects"])
        self.assertEqual(names, ["إنجليزي", "رياضيات"])
        self.assertEqual(body["student"]["subject_count"], 2)

    def test_the_app_collects_for_one_subject(self):
        self.enroll(self.ali, self.english)
        response = self.post(
            "/api/manage/payments/collect/", {"student_id": self.ali.pk, "group_id": self.english.pk}
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(services.month_paid(self.ali, group=self.english))
        self.assertFalse(services.month_paid(self.ali, group=self.maths))

    def test_the_apps_unpaid_list_names_the_subject(self):
        self.enroll(self.ali, self.english)
        services.collect_month(self.ali, group=self.maths)
        body = self.get("/api/manage/payments/").json()
        pairs = {(row["code"], row["group"]) for row in body["unpaid"]}
        self.assertIn(("1001", "إنجليزي"), pairs)
        self.assertNotIn(("1001", "رياضيات"), pairs)

    def test_the_roster_of_a_subject_shows_its_own_students(self):
        self.enroll(self.ali, self.english)
        body = self.get(f"/api/manage/groups/{self.english.pk}/").json()
        codes = sorted(row["code"] for row in body["rows"])
        self.assertEqual(codes, ["1001", "1002"])


class StudentAppSubjectsTests(SubjectsBase):
    def setUp(self):
        super().setUp()
        self.enroll(self.ali, self.english)
        user = User.objects.create_user(username="1001", password="student-pass")
        self.ali.user = user
        self.ali.save(update_fields=["user"])
        response = self.client.post(
            "/api/login/",
            data=json.dumps({"code": "1001", "password": "student-pass"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.token = response.json()["token"]

    def get(self, path):
        return self.client.get(path, HTTP_AUTHORIZATION=f"Bearer {self.token}")

    def test_the_student_sees_both_subjects(self):
        body = self.get("/api/home/").json()
        names = sorted(row["name"] for row in body["student"]["subjects"])
        self.assertEqual(names, ["إنجليزي", "رياضيات"])

    def test_his_month_is_paid_per_subject(self):
        services.collect_month(self.ali, group=self.maths)
        body = self.get("/api/home/").json()
        paid = {row["name"]: row["paid"] for row in body["month"]["subjects"]}
        self.assertEqual(paid, {"رياضيات": True, "إنجليزي": False})
        self.assertEqual(body["month"]["unpaid_count"], 1)

    def test_his_card_has_a_barcode_per_subject(self):
        body = self.get("/api/card/").json()
        codes = sorted(row["code"] for row in body["barcodes"])
        self.assertEqual(codes, ["1001#E1", "1001#M1"])
