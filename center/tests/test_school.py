"""The student's stage and year, and the class's own stage and year.

What this file protects:

* the two choices are the same everywhere: primary/prep/secondary, and the year
  inside a stage is 1-6 for primary and 1-3 for the others;
* a year that does not fit its stage never reaches a row, and never stops a save
  for the students and classes that already exist;
* the old free-text stage on a class is matched to the new choices where it can
  be, and left alone where it cannot.
"""
import importlib.util
import pathlib
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from center import services
from center.models import Center, Group, Reference, Stage, Student, Teacher
from center.tests.helpers import MANAGER_PASSWORD, make_manager
from center.tests.test_manager_api import ManagerApiBase


class SchoolChoiceTests(TestCase):
    def test_primary_has_six_years_and_the_rest_three(self):
        self.assertEqual(len(services.school_grade_options("primary")), 6)
        self.assertEqual(len(services.school_grade_options("prep")), 3)
        self.assertEqual(len(services.school_grade_options("secondary")), 3)
        self.assertEqual(services.school_grade_options(""), [])

    def test_a_year_that_does_not_fit_its_stage_is_dropped(self):
        self.assertEqual(services.clean_school("prep", "5"), ("prep", ""))
        self.assertEqual(services.clean_school("secondary", "3"), ("secondary", "3"))
        self.assertEqual(services.clean_school("", "3"), ("", ""))
        self.assertEqual(services.clean_school("nonsense", "1"), ("", ""))


class StudentSchoolFormTests(TestCase):
    def setUp(self):
        center = Center.get()
        center.currency = "ج.م"
        center.save()
        self.client.force_login(make_manager())
        stage = Stage.objects.create(name="ثانوي")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(name="مجموعة أ", stage=stage, teacher=teacher)

    def post(self, **extra):
        payload = {
            "name": "علي",
            "code": "1001",
            "group": self.group.pk,
            "pay_type": Student.PAY_MONTH,
            "session_price": "0",
            "monthly_fee": "0",
        }
        payload.update(extra)
        return self.client.post(reverse("student_new"), payload)

    def test_the_form_saves_the_stage_and_the_year(self):
        response = self.post(school_stage="secondary", school_grade="2")
        self.assertEqual(response.status_code, 302)
        student = Student.objects.get(code="1001")
        self.assertEqual(student.school_stage, "secondary")
        self.assertEqual(student.school_grade, "2")
        self.assertEqual(student.school_label(), "الثانية الثانوي")

    def test_a_year_outside_the_stage_is_refused(self):
        response = self.post(school_stage="prep", school_grade="6")
        self.assertEqual(response.status_code, 200)          # back on the form
        self.assertFalse(Student.objects.filter(code="1001").exists())

    def test_a_new_student_must_say_his_stage_and_year(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Student.objects.filter(code="1001").exists())

    def test_an_old_student_keeps_them_empty_while_he_is_edited(self):
        # The students from before these two fields exist must stay editable.
        old = Student.objects.create(name="قديم", code="0555", group=self.group)
        response = self.client.post(
            reverse("student_edit", args=[old.pk]),
            {"name": "قديم", "code": "0555", "group": self.group.pk,
             "pay_type": Student.PAY_MONTH, "session_price": "0", "monthly_fee": "0"},
        )
        self.assertEqual(response.status_code, 302)
        old.refresh_from_db()
        self.assertEqual((old.school_stage, old.school_grade), ("", ""))

    def test_the_form_shows_the_stage_before_the_year(self):
        body = self.client.get(reverse("student_new")).content.decode()
        self.assertLess(body.index('name="school_stage"'), body.index('name="school_grade"'))


class GroupSchoolFormTests(TestCase):
    def setUp(self):
        center = Center.get()
        center.currency = "ج.م"
        center.save()
        self.client.force_login(make_manager())
        self.stage = Stage.objects.create(name="ثانوي")
        self.teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")

    def post(self, **extra):
        # The class form also takes its weekly lessons (one row per lesson).
        day = Reference.objects.filter(kind="weekday").order_by("sort").first()
        payload = {
            "name": "مجموعة أ",
            "stage": self.stage.pk,
            "teacher": self.teacher.pk,
            "sessions_per_month": "8",
            "session_price": "60",
            "monthly_fee": "480",
            "schedule-TOTAL_FORMS": "1",
            "schedule-INITIAL_FORMS": "0",
            "schedule-MIN_NUM_FORMS": "0",
            "schedule-MAX_NUM_FORMS": "7",
            "schedule-0-weekday": day.pk if day else "",
            "schedule-0-time": "16:00",
        }
        payload.update(extra)
        return self.client.post(reverse("group_new"), payload)

    def test_a_new_class_keeps_its_stage_and_year(self):
        response = self.post(school_stage="primary", school_grade="4")
        self.assertEqual(response.status_code, 302, response.content)
        group = Group.objects.get(name="مجموعة أ")
        self.assertEqual(group.school_label(), "الرابعة الابتدائي")

    def test_the_old_text_stage_is_still_saved(self):
        self.post(school_stage="secondary", school_grade="1")
        group = Group.objects.get(name="مجموعة أ")
        self.assertEqual(group.stage_id, self.stage.pk)     # nothing moved
        self.assertEqual(group.school_stage, "secondary")


class OldStageMatchingTests(TestCase):
    def setUp(self):
        self.stage_text = {
            "ثانوي": Stage.objects.create(name="ثانوي"),
            "الثالث الثانوي": Stage.objects.create(name="الثالث الثانوي"),
            "ابتدائى": Stage.objects.create(name="ابتدائى"),
            "مش معروف": Stage.objects.create(name="مش معروف"),
        }

    def run_mapping(self):
        path = sorted(pathlib.Path("center/migrations").glob("0015_*.py"))[-1]
        spec = importlib.util.spec_from_file_location("mig0015", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        class Apps:
            @staticmethod
            def get_model(app, model):
                return Group

        module.match_old_stages(Apps(), None)

    def test_a_written_stage_is_matched(self):
        plain = Group.objects.create(name="أ", stage=self.stage_text["ثانوي"])
        full = Group.objects.create(name="ب", stage=self.stage_text["الثالث الثانوي"])
        primary = Group.objects.create(name="ج", stage=self.stage_text["ابتدائى"])
        unknown = Group.objects.create(name="د", stage=self.stage_text["مش معروف"])
        self.run_mapping()
        for group in (plain, full, primary, unknown):
            group.refresh_from_db()
        self.assertEqual((plain.school_stage, plain.school_grade), ("secondary", ""))
        self.assertEqual((full.school_stage, full.school_grade), ("secondary", "3"))
        self.assertEqual((primary.school_stage, primary.school_grade), ("primary", ""))
        self.assertEqual((unknown.school_stage, unknown.school_grade), ("", ""))
        self.assertEqual(unknown.stage_id, self.stage_text["مش معروف"].pk)


class StudentSchoolApiTests(ManagerApiBase):
    def test_the_api_saves_the_stage_and_the_year(self):
        token = self.token()
        response = self.post(
            "/api/manage/students/",
            {
                "name": "طالب جديد",
                "code": "7001",
                "group_id": self.group.pk,
                "school_stage": "secondary",
                "school_grade": "3",
            },
            token=token,
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["student"]["school_label"], "الثالثة الثانوي")

    def test_the_api_refuses_a_new_student_without_a_stage_or_year(self):
        token = self.token()
        response = self.post(
            "/api/manage/students/",
            {"name": "من غير مرحلة", "code": "7002"},
            token=token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("مطلوبين", response.json()["error"])
        self.assertFalse(Student.objects.filter(code="7002").exists())

    def test_the_api_refuses_a_year_outside_the_stage(self):
        token = self.token()
        response = self.post(
            "/api/manage/students/",
            {"name": "طالب", "code": "7002", "school_stage": "prep", "school_grade": "6"},
            token=token,
        )
        self.assertEqual(response.status_code, 400)

    def test_the_list_can_be_filtered_by_stage(self):
        token = self.token()
        self.student_month.school_stage = "secondary"
        self.student_month.school_grade = "1"
        self.student_month.save(update_fields=["school_stage", "school_grade"])
        data = self.get("/api/manage/students/?school_stage=secondary", token=token).json()
        codes = {row["code"] for row in data["rows"]}
        self.assertIn("1001", codes)
        self.assertNotIn("1002", codes)

    def test_the_class_payload_carries_its_own_stage(self):
        self.group.school_stage = "secondary"
        self.group.school_grade = "2"
        self.group.save(update_fields=["school_stage", "school_grade"])
        token = self.token()
        data = self.get("/api/manage/groups/", token=token).json()
        row = next(item for item in data["groups"] if item["id"] == self.group.pk)
        self.assertEqual(row["school_label"], "الثانية الثانوي")


class ReportsSchoolFilterTests(TestCase):
    def setUp(self):
        center = Center.get()
        center.currency = "ج.م"
        center.save()
        self.client.force_login(make_manager())
        stage = Stage.objects.create(name="ثانوي")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(name="مجموعة أ", stage=stage, teacher=teacher, monthly_fee=480)
        self.a = Student.objects.create(
            code="1001", name="علي", group=self.group, school_stage="secondary", school_grade="1"
        )
        self.b = Student.objects.create(
            code="1002", name="منى", group=self.group, school_stage="prep", school_grade="2"
        )

    def test_the_report_page_offers_the_filter(self):
        body = self.client.get(reverse("reports")).content.decode()
        self.assertIn('name="school_stage"', body)
        self.assertIn('name="school_grade"', body)

    def test_the_filter_keeps_only_that_stage_in_the_unpaid_list(self):
        response = self.client.get(reverse("reports"), {"school_stage": "secondary"})
        unpaid = response.context["unpaid"]
        codes = {row["student"].code for row in unpaid}
        self.assertIn("1001", codes)
        self.assertNotIn("1002", codes)

    def test_the_breakdown_counts_every_stage(self):
        body = self.client.get(reverse("reports")).content.decode()
        self.assertIn("الطلاب حسب المرحلة والسنة", body)
        self.assertIn("ابتدائي", body)


class GroupEnrollSchoolMatchTests(ManagerApiBase):
    """A student joins a class only when his stage and year are the class's."""

    def setUp(self):
        super().setUp()
        self.other = Group.objects.create(
            name="مجموعة ثانية", teacher=self.teacher,
            school_stage="secondary", school_grade="3",
        )

    def student(self, stage, grade, name="طالب"):
        return Student.objects.create(
            name=name, code=str(9000 + Student.objects.count() + 1), group=None,
            school_stage=stage, school_grade=grade,
        )

    def enroll(self, student, group=None, token=None):
        return self.post(
            f"/api/manage/groups/{(group or self.other).pk}/enroll/",
            {"student_id": student.pk},
            token=token or self.token(),
        )

    def test_the_same_stage_and_year_joins(self):
        student = self.student("secondary", "3")
        response = self.enroll(student)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["created"])
        self.assertEqual(response.json()["warning"], "")

    def test_a_different_year_is_refused_with_the_difference(self):
        student = self.student("secondary", "1")
        response = self.enroll(student)
        self.assertEqual(response.status_code, 400)
        message = response.json()["error"]
        self.assertIn("السنة مختلفة", message)
        self.assertIn("الأولى الثانوي", message)
        self.assertIn("الثالثة الثانوي", message)
        self.assertFalse(student.enrollments.filter(group=self.other).exists())

    def test_a_different_stage_is_refused(self):
        student = self.student("primary", "3")
        response = self.enroll(student)
        self.assertEqual(response.status_code, 400)
        self.assertIn("ابتدائي", response.json()["error"])
        self.assertIn("ثانوي", response.json()["error"])

    def test_an_old_student_with_no_stage_still_joins_with_a_warning(self):
        student = self.student("", "")
        response = self.enroll(student)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["created"])
        self.assertIn("مش متسجلة", response.json()["warning"])

    def test_a_class_with_no_stage_refuses_him_and_says_why(self):
        plain = Group.objects.create(name="مجموعة قديمة", teacher=self.teacher)
        student = self.student("secondary", "3")
        response = self.enroll(student, group=plain)
        self.assertEqual(response.status_code, 400)
        self.assertIn("مش متسجلة", response.json()["error"])
        self.assertFalse(student.enrollments.filter(group=plain).exists())

    def test_an_old_student_still_joins_a_class_with_no_stage(self):
        plain = Group.objects.create(name="مجموعة قديمة", teacher=self.teacher)
        student = self.student("", "")
        response = self.enroll(student, group=plain)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("مش متسجلة", response.json()["warning"])

    def test_the_class_screen_says_who_cannot_join(self):
        self.student("secondary", "1", name="سنة تانية")
        self.student("secondary", "3", name="سنة تالتة")
        body = self.get(f"/api/manage/groups/{self.other.pk}/", token=self.token()).json()
        by_name = {row["name"]: row["can_join"] for row in body["candidates"]}
        self.assertFalse(by_name["سنة تانية"])
        self.assertTrue(by_name["سنة تالتة"])


class StudentFormGroupMatchTests(TestCase):
    def setUp(self):
        center = Center.get()
        center.currency = "ج.م"
        center.save()
        self.client.force_login(make_manager())
        self.stage = Stage.objects.create(name="ثانوي")
        self.teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(
            name="مجموعة ثالثة", stage=self.stage, teacher=self.teacher,
            school_stage="secondary", school_grade="3",
        )

    def post(self, **extra):
        payload = {
            "name": "علي", "code": "1001", "group": self.group.pk,
            "pay_type": Student.PAY_MONTH, "session_price": "0", "monthly_fee": "0",
        }
        payload.update(extra)
        return self.client.post(reverse("student_new"), payload)

    def test_the_form_refuses_a_student_of_another_year(self):
        response = self.post(school_stage="secondary", school_grade="1")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Student.objects.filter(code="1001").exists())

    def test_the_form_takes_him_when_the_year_is_the_same(self):
        response = self.post(school_stage="secondary", school_grade="3")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Student.objects.filter(code="1001").exists())
