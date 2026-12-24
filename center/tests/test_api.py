"""Tests for the JSON API behind the student mobile app.

Two students, two accounts: every test that reads a record proves the caller
gets their own rows and nothing else, and that a management account cannot use
this surface at all.
"""
import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase

from center import services
from api.models.token import ApiToken
from attendance.models.attendance import Attendance
from center.models.center import Center
from exam.models.exam import Exam
from exam.models.grade import Grade
from groupe.models.group import Group
from payment.models.payment import Payment
from center.models.reference import Reference
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher
from groupe.models.schedule import Schedule
from payment.models.subscription import Subscription

User = get_user_model()


class ApiTestBase(TestCase):
    def setUp(self):
        cache.clear()
        center = Center.get()
        center.name = "سنتر النور"
        center.currency = "ج.م"
        center.save()

        # Reference rows are what turn a month number into a name, so the API's
        # labels come from the database like every other screen.
        today = services.today()
        # Migration 0002 seeds the month names; relabel this one so the tests
        # prove the API reads its labels from the table, not from a constant.
        Reference.objects.update_or_create(
            kind=Reference.KIND_MONTH, key=today.strftime("%m"), defaults={"label": "شهر الاختبار", "sort": 1}
        )
        for index, label in enumerate(["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"]):
            Reference.objects.get_or_create(
                kind=Reference.KIND_WEEKDAY, key=str(index), defaults={"label": label, "sort": index}
            )

        self.stage = Stage.objects.create(name="الصف الثالث الثانوي", sort=1)
        self.teacher = Teacher.objects.create(name="أ. سامي", subject="رياضة", session_pay=80)
        self.group = Group.objects.create(
            name="مجموعة أ",
            stage=self.stage,
            teacher=self.teacher,
            sessions_per_month=8,
            monthly_fee=480,
        )
        Schedule.objects.create(group=self.group, weekday=Reference.objects.get(kind=Reference.KIND_WEEKDAY, key="6"))

        self.student_a = Student.objects.create(
            code="1001", name="أحمد علي", group=self.group, paid_through=today.strftime("%Y-%m"), user=self._user("1001", "pass-1001-a"),
        )
        # the month is a Subscription row; paid_through is only the shorthand
        Subscription.objects.create(
            student=self.student_a, month=today.strftime("%Y-%m"), amount=480, paid_on=today
        )
        self.student_b = Student.objects.create(
            code="1002", name="منى حسن", group=self.group, user=self._user("1002", "pass-1002-b"),
        )
        self.manager = User.objects.create_user(username="manager", password="manager-pass", is_staff=True)

        # One attendance record and one payment each, so a leak is visible.
        Attendance.objects.create(student=self.student_a, group=self.group, date=today)
        Attendance.objects.create(student=self.student_b, group=self.group, date=today)
        Payment.objects.create(student=self.student_a, date=today, amount=480, kind=Payment.KIND_MONTH, note="اشتراك أ")
        Payment.objects.create(student=self.student_b, date=today, amount=60, kind=Payment.KIND_OTHER, note="حصة ب")

        exam = Exam.objects.create(group=self.group, title="امتحان التفاضل", date=today, max_score=20)
        Grade.objects.create(exam=exam, student=self.student_a, score=15)
        Grade.objects.create(exam=exam, student=self.student_b, score=8)

    @staticmethod
    def _user(username, password):
        return User.objects.create_user(username=username, password=password)

    # -- helpers ---------------------------------------------------------
    def sign_in(self, username="1001", password="pass-1001-a"):
        response = self.client.post(
            "/api/login/",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )
        return response

    def sign_in_number(self, number, password, field="code"):
        """Sign in the way the app does: the student number, then the password."""
        payload = {"password": password}
        if field:
            payload[field] = number
        return self.client.post(
            "/api/login/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def token_for_number(self, number, password):
        response = self.sign_in_number(number, password)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["token"]

    def token_for(self, username="1001", password="pass-1001-a"):
        response = self.sign_in(username, password)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["token"]

    def get(self, path, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.get(path, **headers)

    def post(self, path, payload=None, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.post(
            path,
            data=json.dumps(payload or {}),
            content_type="application/json",
            **headers,
        )


class SignInTests(ApiTestBase):
    def test_ping_needs_no_token(self):
        response = self.get("/api/ping/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["center"]["name"], "سنتر النور")

    def test_login_returns_a_token_and_the_student(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["student"]["code"], "1001")
        self.assertNotIn("name", body["student"])
        self.assertEqual(body["center"]["name"], "سنتر النور")
        self.assertEqual(ApiToken.objects.filter(user=self.student_a.user).count(), 1)

    def test_login_wrong_password_is_refused(self):
        response = self.sign_in(password="wrong-password")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "bad_credentials")
        self.assertEqual(ApiToken.objects.count(), 0)

    def test_login_missing_fields(self):
        response = self.post("/api/login/", {"username": ""})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "missing")

    def test_login_bad_json(self):
        response = self.client.post("/api/login/", data="not json", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "bad_json")

    def test_login_refuses_a_management_account(self):
        response = self.sign_in("manager", "manager-pass")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "manager_account")

    def test_login_refuses_an_account_without_a_student_row(self):
        User.objects.create_user(username="stranger", password="stranger-pass")
        response = self.sign_in("stranger", "stranger-pass")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "no_student")

    def test_login_refuses_a_suspended_account(self):
        self.student_a.user.is_active = False
        self.student_a.user.save()
        response = self.sign_in()
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "suspended")

    def test_login_works_without_a_csrf_token(self):
        strict = Client(enforce_csrf_checks=True)
        response = strict.post(
            "/api/login/",
            data=json.dumps({"username": "1001", "password": "pass-1001-a"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

    def test_repeated_failures_are_braked(self):
        for _ in range(8):
            self.sign_in(password="nope")
        response = self.sign_in(password="nope")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["code"], "too_many")

    def test_old_devices_drop_off(self):
        for _ in range(7):
            self.sign_in()
        self.assertEqual(ApiToken.objects.filter(user=self.student_a.user).count(), 5)


class AccessTests(ApiTestBase):
    def test_every_private_endpoint_needs_a_token(self):
        for path in ["/api/home/", "/api/attendance/", "/api/grades/", "/api/payments/", "/api/card/"]:
            with self.subTest(path=path):
                response = self.get(path)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["code"], "no_token")

    def test_a_bad_token_is_refused(self):
        response = self.get("/api/home/", token="0" * 64)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "bad_token")

    def test_a_management_token_cannot_read_the_student_api(self):
        token = ApiToken.objects.create(key="a" * 64, user=self.manager)
        response = self.get("/api/home/", token=token.key)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_student")

    def test_sign_out_kills_the_token(self):
        token = self.token_for()
        self.assertEqual(self.post("/api/logout/", token=token).status_code, 200)
        self.assertEqual(self.get("/api/home/", token=token).status_code, 401)

    def test_a_student_session_cannot_open_management_writes(self):
        self.assertTrue(self.client.login(username="1001", password="pass-1001-a"))
        for path in ["/manage/students/new/", "/manage/payments/add/", "/manage/settings/backup/"]:
            with self.subTest(path=path):
                response = self.client.post(path, {})
                self.assertEqual(response.status_code, 403)

    def test_the_api_answers_cors_preflight(self):
        response = self.client.options(
            "/api/home/",
            HTTP_ORIGIN="null",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization",
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response["Access-Control-Allow-Origin"], "*")
        self.assertIn("Authorization", response["Access-Control-Allow-Headers"])

    def test_api_answers_carry_the_cors_header(self):
        response = self.get("/api/ping/")
        self.assertEqual(response["Access-Control-Allow-Origin"], "*")

    def test_the_web_portals_are_not_opened_up(self):
        response = self.get("/login/")
        self.assertNotIn("Access-Control-Allow-Origin", response)


class OwnRowsTests(ApiTestBase):
    def test_home_shows_the_caller_only(self):
        token = self.token_for()
        body = self.get("/api/home/", token=token).json()
        self.assertEqual(body["student"]["code"], "1001")
        self.assertEqual([row["note"] for row in body["payments"]], ["اشتراك أ"])
        self.assertNotIn("منى حسن", json.dumps(body, ensure_ascii=False))

    def test_a_student_id_in_the_url_changes_nothing(self):
        token = self.token_for()
        body = self.get(f"/api/home/?student={self.student_b.pk}&code=1002", token=token).json()
        self.assertEqual(body["student"]["code"], "1001")

    def test_attendance_is_scoped_and_labelled(self):
        token = self.token_for()
        body = self.get("/api/attendance/", token=token).json()
        self.assertEqual(len(body["records"]), 1)
        self.assertEqual(body["records"][0]["status_label"], "حضور")
        self.assertEqual(body["month"]["per_month"], 8)
        self.assertEqual(body["month"]["attended"], 1)
        self.assertEqual(body["month"]["remaining"], 7)
        self.assertTrue(body["months"][0]["label"])

    def test_grades_are_scoped_and_averaged(self):
        token = self.token_for()
        body = self.get("/api/grades/", token=token).json()
        self.assertEqual(len(body["rows"]), 1)
        self.assertEqual(body["rows"][0]["title"], "امتحان التفاضل")
        self.assertEqual(body["rows"][0]["score"], "15.00")
        self.assertEqual(body["average"], 75)

    def test_payments_are_scoped_and_money_uses_the_center_currency(self):
        token = self.token_for()
        body = self.get("/api/payments/", token=token).json()
        self.assertEqual(len(body["rows"]), 1)
        self.assertEqual(body["rows"][0]["amount"]["value"], "480.00")
        self.assertIn("ج.م", body["rows"][0]["amount"]["label"])
        self.assertTrue(body["month"]["paid"])
        self.assertEqual(body["month"]["paid_through_label"].startswith("شهر الاختبار"), True)

    def test_the_payload_carries_no_per_session_price(self):
        # Billing is monthly only, so nothing the phone receives offers a
        # per-lesson price and the month is always paid or not paid.
        token = self.token_for("1002", "pass-1002-b")
        body = self.get("/api/payments/", token=token).json()
        self.assertIs(body["month"]["paid"], False)
        self.assertNotIn("session_price", json.dumps(body))
        self.assertNotIn("pay_type", json.dumps(body))

    def test_the_card_returns_the_students_own_code(self):
        token = self.token_for()
        body = self.get("/api/card/", token=token).json()
        self.assertEqual(body["student"]["code"], "1001")
        self.assertIn("<svg", body["svg"])
        self.assertNotIn("1002", body["svg"])

    def test_empty_database_pages_still_answer(self):
        Attendance.objects.all().delete()
        Payment.objects.all().delete()
        Grade.objects.all().delete()
        token = self.token_for()
        for path in ["/api/home/", "/api/attendance/", "/api/grades/", "/api/payments/", "/api/card/"]:
            with self.subTest(path=path):
                response = self.get(path, token=token)
                self.assertEqual(response.status_code, 200)

    def test_currency_change_shows_up_in_the_api(self):
        center = Center.get()
        center.currency = "ر.س"
        center.save()
        token = self.token_for()
        body = self.get("/api/payments/", token=token).json()
        self.assertIn("ر.س", body["rows"][0]["amount"]["label"])


class StudentNumberSignInTests(ApiTestBase):
    """The app signs in with the student number, and the number is the identity.

    The number is resolved against Student.code in the database, so a student
    whose account username is something else still signs in with their number.
    The password stays required: the number on its own opens nothing.
    """

    def test_the_number_signs_in_even_when_the_username_is_different(self):
        self.student_a.user.username = "ahmed.ali"
        self.student_a.user.save(update_fields=["username"])

        response = self.sign_in_number("1001", "pass-1001-a")

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["student"]["code"], "1001")
        self.assertEqual(ApiToken.objects.get().user, self.student_a.user)

    def test_the_number_alone_does_not_open_the_account(self):
        for payload in ({"code": "1001"}, {"code": "1001", "password": ""}, {"code": "", "password": "pass-1001-a"}):
            with self.subTest(payload=payload):
                response = self.client.post(
                    "/api/login/", data=json.dumps(payload), content_type="application/json"
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "missing")
        self.assertEqual(ApiToken.objects.count(), 0)

    def test_the_wrong_password_with_the_right_number_is_refused(self):
        response = self.sign_in_number("1001", "wrong-password")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "bad_credentials")
        self.assertEqual(ApiToken.objects.count(), 0)

    def test_an_unknown_number_is_refused(self):
        response = self.sign_in_number("9999", "pass-1001-a")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "bad_credentials")
        self.assertEqual(ApiToken.objects.count(), 0)

    def test_the_number_is_trimmed(self):
        response = self.sign_in_number("  1001 ", "pass-1001-a")
        self.assertEqual(response.status_code, 200, response.content)

    def test_each_number_reads_only_its_own_rows(self):
        token = self.token_for_number("1002", "pass-1002-b")

        body = self.get("/api/home/", token=token).json()

        self.assertEqual(body["student"]["code"], "1002")
        self.assertEqual([row["note"] for row in body["payments"]], ["حصة ب"])
        self.assertNotIn("اشتراك أ", json.dumps(body, ensure_ascii=False))

    def test_a_number_in_the_query_changes_nothing(self):
        token = self.token_for_number("1002", "pass-1002-b")
        body = self.get("/api/home/?code=1001&username=1001", token=token).json()
        self.assertEqual(body["student"]["code"], "1002")

    def test_no_endpoint_sends_the_student_name(self):
        token = self.token_for_number("1001", "pass-1001-a")
        for path in ["/api/home/", "/api/attendance/", "/api/grades/", "/api/payments/", "/api/card/"]:
            with self.subTest(path=path):
                response = self.get(path, token=token)
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertNotIn("name", body["student"])
                text = json.dumps(body, ensure_ascii=False)
                self.assertNotIn("أحمد علي", text)
                self.assertNotIn("منى حسن", text)

    def test_the_card_carries_the_number_and_no_name(self):
        token = self.token_for_number("1001", "pass-1001-a")
        body = self.get("/api/card/", token=token).json()
        self.assertEqual(body["student"]["code"], "1001")
        self.assertIn("<svg", body["svg"])
        self.assertNotIn("أحمد علي", json.dumps(body, ensure_ascii=False))

    def test_a_number_without_a_login_account_is_refused(self):
        Student.objects.create(code="1003", name="سارة محمد", group=self.group)

        response = self.sign_in_number("1003", "any-password")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "no_account")
        self.assertEqual(ApiToken.objects.count(), 0)

    def test_a_suspended_student_is_refused_by_number(self):
        self.student_a.user.is_active = False
        self.student_a.user.save(update_fields=["is_active"])

        response = self.sign_in_number("1001", "pass-1001-a")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "suspended")

    def test_a_management_username_is_still_refused(self):
        response = self.sign_in_number("manager", "manager-pass")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "manager_account")

    def test_the_previous_field_name_still_works(self):
        response = self.sign_in_number("1001", "pass-1001-a", field="username")
        self.assertEqual(response.status_code, 200, response.content)

    def test_a_username_that_is_not_a_number_still_needs_its_password(self):
        self.student_a.user.username = "ahmed.ali"
        self.student_a.user.save(update_fields=["username"])

        self.assertEqual(self.sign_in_number("ahmed.ali", "nope").status_code, 401)
        self.assertEqual(self.sign_in_number("ahmed.ali", "pass-1001-a").status_code, 200)

    def test_repeated_failures_on_a_number_are_braked(self):
        for _ in range(8):
            self.sign_in_number("1001", "nope")
        response = self.sign_in_number("1001", "nope")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["code"], "too_many")
