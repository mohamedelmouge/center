"""The counter assistant: attendance and collecting, never a money figure.

What this file protects:

* the manager makes the account from the accounts screen, with the classes it
  works on, and it is not a manager account;
* the app lets it scan attendance and collect a subscription from a card, and
  refuses everything that is money, settings or account work;
* no payload it receives carries revenue, expenses, net, a price or a total —
  the one exception is the amount on the card it is collecting;
* a class it was not given is out of reach, in the lists and on a scan.
"""
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from center import services
from api.models.token import ApiToken
from assistant.models.assistant import Assistant
from center.models.center import Center
from groupe.models.group import Group
from payment.models.payment import Payment
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher
from center.tests.helpers import MANAGER_PASSWORD, make_manager
from center.tests.test_manager_api import ManagerApiBase

User = get_user_model()


class AssistantAccountTests(TestCase):
    def setUp(self):
        center = Center.get()
        center.name = "سنتر النور"
        center.save()
        self.manager = make_manager()
        self.client.force_login(self.manager)
        self.stage = Stage.objects.create(name="ثانوي")
        self.teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(name="مجموعة أ", stage=self.stage, teacher=self.teacher)
        self.other = Group.objects.create(name="مجموعة ب", stage=self.stage, teacher=self.teacher)

    def create(self, groups=None, username="assistant1", password="Assistant!2026"):
        payload = {
            "name": "مساعد السنتر",
            "username": username,
            "password": password,
        }
        if groups:
            payload["groups"] = [group.pk for group in groups]
        return self.client.post(reverse("assistant_create"), payload)

    def test_the_manager_makes_the_account_from_the_program(self):
        response = self.create(groups=[self.group])
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="assistant1")
        self.assertFalse(user.is_staff)
        self.assertEqual(user.first_name, "مساعد السنتر")
        profile = user.assistant_profile
        self.assertEqual(list(profile.groups.all()), [self.group])

    def test_no_classes_means_every_class(self):
        self.create(groups=[])
        profile = User.objects.get(username="assistant1").assistant_profile
        self.assertEqual(profile.groups.count(), 0)
        self.assertTrue(profile.sees_group(self.other))

    def test_a_weak_password_is_refused(self):
        response = self.create(password="12345678")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.filter(username="assistant1").exists())

    def test_a_duplicate_username_is_refused(self):
        self.create()
        self.create(username="assistant1")
        self.assertEqual(User.objects.filter(username="assistant1").count(), 1)

    def test_the_manager_can_suspend_and_restart_the_account(self):
        self.create()
        profile = Assistant.objects.get()
        self.client.post(reverse("assistant_toggle"), {"assistant_id": profile.pk})
        profile.user.refresh_from_db()
        self.assertFalse(profile.user.is_active)
        self.client.post(reverse("assistant_toggle"), {"assistant_id": profile.pk})
        profile.user.refresh_from_db()
        self.assertTrue(profile.user.is_active)

    def test_the_assistant_has_no_web_portal(self):
        self.create()
        client = self.client_class()
        self.assertTrue(client.login(username="assistant1", password="Assistant!2026"))
        for path in ("/manage/", "/manage/money/", "/manage/students/", "/manage/settings/"):
            response = client.get(path)
            self.assertEqual(response.status_code, 403, path)

    def test_a_manager_can_still_open_the_money_page(self):
        response = self.client.get("/manage/money/")
        self.assertEqual(response.status_code, 200)


class AssistantApiTests(ManagerApiBase):
    def setUp(self):
        super().setUp()
        self.assistant_user = User.objects.create_user(
            username="assist", password="assist-pass", first_name="مساعد"
        )
        self.assistant = Assistant.objects.create(user=self.assistant_user)

    def assistant_token(self):
        row, _created = ApiToken.objects.get_or_create(
            key="assistant-token-key", defaults={"user": self.assistant_user}
        )
        return row.key

    def api_get(self, path, token=None):
        return self.get(path, token=token or self.assistant_token())

    def api_post(self, path, payload=None, token=None):
        return self.post(path, payload or {}, token=token or self.assistant_token())

    # -- what he may do ---------------------------------------------------
    def test_he_signs_in_and_reads_the_home_screen(self):
        response = self.client.post(
            "/api/manage/login/",
            data=json.dumps({"username": "assist", "password": "assist-pass"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["manager"]["assistant"])
        home = self.api_get("/api/manage/home/")
        self.assertEqual(home.status_code, 200)

    def test_he_sees_the_classes_and_the_students(self):
        self.assertEqual(self.api_get("/api/manage/groups/").status_code, 200)
        self.assertEqual(self.api_get("/api/manage/students/").status_code, 200)

    def test_he_marks_attendance_from_the_roster(self):
        response = self.api_post(
            "/api/manage/groups/%s/mark/" % self.group.pk,
            {"student_id": self.student_month.pk},
        )
        self.assertIn(response.status_code, (200, 201))

    def test_he_scans_a_card_for_attendance(self):
        response = self.api_post("/api/manage/attendance/scan/", {"code": "1001"})
        self.assertIn(response.status_code, (200, 409))

    def test_he_scans_a_card_and_collects_the_subscription(self):
        scan = self.api_post("/api/manage/payments/scan/", {"code": "1001"})
        self.assertEqual(scan.status_code, 200, scan.content)
        data = scan.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("fee", data)                       # the money he is collecting
        collect = self.api_post(
            "/api/manage/payments/collect/",
            {
                "student_id": data["student"]["id"],
                "group_id": data["group_id"],
                "month": data["month"]["key"],
                "amount": data["fee"]["value"],
            },
        )
        self.assertEqual(collect.status_code, 200, collect.content)
        self.assertTrue(Payment.objects.filter(student=self.student_month).exists())

    # -- what he may not do -----------------------------------------------
    def test_the_money_pages_are_refused(self):
        for path in (
            "/api/manage/payments/",
            "/api/manage/reports/",
        ):
            response = self.api_get(path)
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(response.json()["code"], "assistant_forbidden")

    def test_he_cannot_add_a_payment_by_hand(self):
        response = self.api_post(
            "/api/manage/payments/add/",
            {"student_id": self.student_month.pk, "amount": "100", "kind": "other"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_forbidden")

    def test_he_cannot_add_or_edit_a_student(self):
        self.assertEqual(
            self.api_post("/api/manage/students/", {"name": "حد جديد", "code": "7001"}).status_code,
            403,
        )
        self.assertEqual(
            self.api_post(
                "/api/manage/students/%s/" % self.student_month.pk, {"name": "اسم تاني"}
            ).status_code,
            403,
        )

    # -- no money figures anywhere ---------------------------------------
    def test_no_money_figure_reaches_him(self):
        home = self.api_get("/api/manage/home/").json()
        for key in ("revenue", "expenses", "net"):
            self.assertNotIn(key, home)
        self.assertNotIn("unpaid", home.get("counts", {}))

        groups = self.api_get("/api/manage/groups/").json()
        for row in groups["groups"]:
            self.assertNotIn("monthly_fee", row)
            self.assertNotIn("session_price", row)

        students = self.api_get("/api/manage/students/").json()
        for row in students["rows"]:
            for key in ("monthly_fee", "due_total", "session_price"):
                self.assertNotIn(key, row)
            for subject in row.get("subjects") or []:
                self.assertNotIn("due", subject)
            self.assertIn("paid", row)                   # paid or not is not a figure

        detail = self.api_get("/api/manage/students/%s/" % self.student_month.pk).json()
        self.assertNotIn("monthly_fee", detail.get("student", {}))

    def test_a_manager_still_gets_the_money(self):
        manager_token = self.token()
        home = self.get("/api/manage/home/", token=manager_token).json()
        self.assertIn("revenue", home)
        self.assertIn("net", home)

    # -- classes he was not given -----------------------------------------
    def test_a_class_he_was_not_given_is_out_of_reach(self):
        self.assistant.groups.set([self.group])
        listed = self.api_get("/api/manage/groups/").json()["groups"]
        self.assertEqual([row["id"] for row in listed], [self.group.pk])

        other = self.api_get("/api/manage/groups/%s/" % self.other_group.pk)
        self.assertEqual(other.status_code, 403)
        self.assertEqual(other.json()["code"], "assistant_scope")

    def test_a_card_from_another_class_is_refused(self):
        self.assistant.groups.set([self.group])
        response = self.api_post("/api/manage/attendance/scan/", {"code": "1003"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_scope")

    def test_collecting_for_a_student_in_another_class_is_refused(self):
        self.assistant.groups.set([self.group])
        response = self.api_post(
            "/api/manage/payments/collect/",
            {"student_id": self.student_other.pk, "amount": "100"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_scope")

    def test_his_students_list_only_holds_his_classes(self):
        self.assistant.groups.set([self.group])
        rows = self.api_get("/api/manage/students/").json()["rows"]
        codes = {row["code"] for row in rows}
        self.assertIn("1001", codes)
        self.assertNotIn("1003", codes)


class AddToGroupTests(ManagerApiBase):
    """Adding a student to a class from the class's own screen."""

    def test_the_api_puts_a_student_in_the_class(self):
        token = self.token()
        response = self.post(
            "/api/manage/groups/%s/enroll/" % self.group.pk,
            {"student_id": self.student_other.pk},
            token=token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["created"])
        self.assertTrue(
            self.student_other.enrollments.filter(group=self.group, active=True).exists()
        )
        codes = {row["code"] for row in response.json()["rows"]}
        self.assertIn("1003", codes)

    def test_adding_twice_is_not_an_error_and_makes_one_row(self):
        token = self.token()
        for _ in range(2):
            response = self.post(
                "/api/manage/groups/%s/enroll/" % self.group.pk,
                {"student_id": self.student_other.pk},
                token=token,
            )
            self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.student_other.enrollments.filter(group=self.group).count(), 1
        )

    def test_the_class_screen_offers_the_students_who_are_not_in_it(self):
        token = self.token()
        data = self.get("/api/manage/groups/%s/" % self.group.pk, token=token).json()
        codes = {row["code"] for row in data["candidates"]}
        self.assertIn("1003", codes)
        self.assertNotIn("1001", codes)      # already in the class

    def test_an_assistant_cannot_add_students(self):
        from django.contrib.auth import get_user_model
        from api.models.token import ApiToken
        from assistant.models.assistant import Assistant

        user = get_user_model().objects.create_user(username="a2", password="a2-pass")
        Assistant.objects.create(user=user)
        token = ApiToken.objects.create(key="a2-token", user=user).key
        response = self.post(
            "/api/manage/groups/%s/enroll/" % self.group.pk,
            {"student_id": self.student_other.pk},
            token=token,
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_forbidden")


class AddToGroupWebTests(TestCase):
    def setUp(self):
        center = Center.get()
        center.name = "سنتر النور"
        center.save()
        self.client.force_login(make_manager())
        stage = Stage.objects.create(name="ثانوي")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(name="مجموعة أ", stage=stage, teacher=teacher)
        self.other = Group.objects.create(name="مجموعة ب", stage=stage, teacher=teacher)
        self.student = Student.objects.create(code="1001", name="علي", group=self.other)

    def test_the_group_page_has_a_form_that_adds_a_student(self):
        response = self.client.post(
            reverse("group_enroll", args=[self.group.pk]), {"student_id": self.student.pk}
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.student.enrollments.filter(group=self.group, active=True).exists())
        body = self.client.get(reverse("group_sheet", args=[self.group.pk])).content.decode()
        self.assertIn("إضافة طالب للمجموعة", body)

    def test_a_student_without_a_main_class_gets_this_one(self):
        self.student.group = None
        self.student.save(update_fields=["group"])
        self.client.post(
            reverse("group_enroll", args=[self.group.pk]), {"student_id": self.student.pk}
        )
        self.student.refresh_from_db()
        self.assertEqual(self.student.group_id, self.group.pk)
