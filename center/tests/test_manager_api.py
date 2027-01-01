"""Tests for the JSON API behind the management mobile app.

The rules this file protects:

* a management endpoint answers only a live token whose account is an active
  manager — no token, a student's token and a deleted token are all refused;
* the writes go through the same rows and the same ``center.services`` rules the
  browser portal uses, so the phone cannot invent a second source of truth;
* a request may only touch the student and group it names, and the group must
  actually hold that student.
"""
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from center import services
from api.models.token import ApiToken
from attendance.models.attendance import Attendance
from center.models.center import Center
from money.models.expense import Expense
from groupe.models.group import Group
from payment.models.payment import Payment
from center.models.reference import Reference
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher
from groupe.models.schedule import Schedule

User = get_user_model()

WEEKDAYS = ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"]


class ManagerApiBase(TestCase):
    def setUp(self):
        cache.clear()
        center = Center.get()
        center.name = "سنتر النور"
        center.currency = "ج.م"
        center.save()

        self.today = services.today()
        for index, label in enumerate(WEEKDAYS):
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
            school_stage="secondary",
            school_grade="3",
        )
        Schedule.objects.create(group=self.group, weekday=Reference.objects.get(kind=Reference.KIND_WEEKDAY, key=str(services.js_weekday(self.today))))

        self.other_group = Group.objects.create(
            name="مجموعة ب", stage=self.stage, teacher=self.teacher, sessions_per_month=8,
            monthly_fee=400,
            school_stage="secondary", school_grade="3",
        )

        self.student_month = Student.objects.create(
            code="1001", name="أحمد علي", group=self.group,
        )
        self.student_session = Student.objects.create(
            code="1002", name="منى حسن", group=self.group,
        )
        self.student_other = Student.objects.create(
            code="1003", name="سيد كمال", group=self.other_group,
        )

        # The student's own login, to prove it cannot reach this surface.
        self.student_user = User.objects.create_user(username="1001", password="student-pass")
        self.student_month.user = self.student_user
        self.student_month.save(update_fields=["user"])

        self.manager = User.objects.create_user(
            username="manager", password="manager-pass", first_name="خالد", is_staff=True
        )

        Attendance.objects.create(student=self.student_month, group=self.group, date=self.today)
        Payment.objects.create(student=self.student_month, date=self.today, amount=480, kind=Payment.KIND_MONTH)
        Expense.objects.create(date=self.today, title="كهرباء", amount=200)

    # -- helpers ---------------------------------------------------------
    def sign_in(self, username="manager", password="manager-pass"):
        return self.client.post(
            "/api/manage/login/",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )

    def token(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["token"]

    def student_token(self):
        user = User.objects.create_user(username="s-1002", password="student-pass")
        self.student_session.user = user
        self.student_session.save(update_fields=["user"])
        row = ApiToken.objects.create(key="student-token-key", user=user)
        return row.key

    def get(self, path, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.get(path, **headers)

    def post(self, path, payload=None, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.post(
            path, data=json.dumps(payload or {}), content_type="application/json", **headers
        )


class GuardTests(ManagerApiBase):
    MANAGER_PATHS = [
        "/api/manage/me/",
        "/api/manage/home/",
        "/api/manage/groups/",
        f"/api/manage/groups/{1}/",
        "/api/manage/students/",
        "/api/manage/payments/",
        "/api/manage/reports/",
    ]

    def test_every_management_page_refuses_a_request_without_a_token(self):
        for path in self.MANAGER_PATHS:
            response = self.get(path)
            self.assertEqual(response.status_code, 401, path)
            self.assertEqual(response.json()["code"], "no_token", path)

    def test_every_management_page_refuses_a_students_token(self):
        token = self.student_token()
        for path in self.MANAGER_PATHS:
            response = self.get(path, token=token)
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(response.json()["code"], "not_manager", path)

    def test_writes_refuse_a_students_token(self):
        token = self.student_token()
        response = self.post(
            f"/api/manage/groups/{self.group.pk}/mark/",
            {"student_id": self.student_month.pk},
            token=token,
        )
        self.assertEqual(response.status_code, 403)
        response = self.post(
            "/api/manage/students/", {"name": "طالب جديد", "group_id": self.group.pk}, token=token
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Student.objects.filter(name="طالب جديد").exists())

    def test_a_management_token_is_refused_by_the_student_app(self):
        token = self.token()
        response = self.get("/api/home/", token=token)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_student")

    def test_an_unknown_token_is_refused(self):
        response = self.get("/api/manage/home/", token="not-a-real-token")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "bad_token")

    def test_an_account_that_loses_staff_access_loses_the_api_with_it(self):
        token = self.token()
        self.manager.is_staff = False
        self.manager.save(update_fields=["is_staff"])
        response = self.get("/api/manage/home/", token=token)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_manager")


class SignInTests(ManagerApiBase):
    def test_ping_needs_no_token_and_names_the_center(self):
        response = self.get("/api/manage/ping/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["app"], "manager")
        self.assertEqual(body["center"]["name"], "سنتر النور")

    def test_a_manager_signs_in_and_gets_a_device_token(self):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertTrue(body["token"])
        self.assertEqual(body["manager"]["name"], "خالد")
        self.assertEqual(body["center"]["name"], "سنتر النور")
        self.assertTrue(ApiToken.objects.filter(key=body["token"], user=self.manager).exists())

    def test_a_student_account_cannot_sign_in_here(self):
        response = self.sign_in(username="1001", password="student-pass")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_manager")
        self.assertFalse(ApiToken.objects.filter(user=self.student_user).exists())

    def test_a_wrong_password_is_refused(self):
        response = self.sign_in(password="wrong-password")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "bad_credentials")

    def test_a_suspended_manager_is_refused(self):
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        response = self.sign_in()
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "suspended")

    def test_repeated_failures_are_throttled(self):
        for _ in range(8):
            self.sign_in(password="wrong-password")
        response = self.sign_in(password="wrong-password")
        self.assertEqual(response.status_code, 429)
        # The real password is refused too while the brake is on.
        response = self.sign_in()
        self.assertEqual(response.status_code, 429)

    def test_sign_out_kills_the_token(self):
        token = self.token()
        response = self.post("/api/manage/logout/", token=token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.get("/api/manage/home/", token=token).status_code, 401)

    def test_sign_in_keeps_only_five_devices(self):
        for _ in range(7):
            self.sign_in()
        self.assertEqual(ApiToken.objects.filter(user=self.manager).count(), 5)


class DashboardTests(ManagerApiBase):
    def test_home_reports_the_months_numbers_from_the_database(self):
        token = self.token()
        response = self.get("/api/manage/home/", token=token)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        key = services.month_key()
        self.assertEqual(body["month"]["key"], key)
        self.assertEqual(body["revenue"]["value"], str(services.revenue_of(key)["total"]))
        self.assertEqual(body["expenses"]["value"], str(services.expenses_of(key)["total"]))
        self.assertEqual(body["counts"]["students"], 3)
        self.assertEqual(body["counts"]["groups"], 2)
        self.assertEqual(body["counts"]["unpaid"], 3)  # every student here is monthly and none has paid
        self.assertEqual([group["name"] for group in body["groups"]], ["مجموعة أ"])
        self.assertEqual(body["groups"][0]["present"], 1)
        self.assertEqual(body["groups"][0]["students"], 2)

    def test_me_reports_the_signed_in_manager(self):
        token = self.token()
        body = self.get("/api/manage/me/", token=token).json()
        self.assertEqual(body["manager"]["username"], "manager")
        self.assertEqual(body["center"]["name"], "سنتر النور")
        self.assertEqual(body["counts"]["students"], 3)

    def test_the_form_choices_come_from_the_model(self):
        token = self.token()
        body = self.get("/api/manage/me/", token=token).json()
        kinds = {item["value"]: item["label"] for item in body["options"]["payment_kinds"]}
        self.assertEqual(kinds, {"month": "اشتراك شهر", "other": "أخرى"})
        self.assertNotIn("pay_types", body["options"])


class GroupTests(ManagerApiBase):
    def test_group_sheet_lists_the_roster_with_todays_attendance(self):
        token = self.token()
        body = self.get(f"/api/manage/groups/{self.group.pk}/", token=token).json()
        self.assertEqual(body["group"]["name"], "مجموعة أ")
        self.assertEqual(body["stats"], {"total": 2, "present": 1, "absent": 1})
        rows = {row["code"]: row for row in body["rows"]}
        self.assertEqual(rows["1001"]["status"], "present")
        self.assertEqual(rows["1001"]["status_label"], "حضور")
        self.assertEqual(rows["1002"]["status"], "")
        self.assertEqual(rows["1002"]["remaining"], 8)

    def test_marking_a_student_writes_one_record_and_says_so_on_a_repeat(self):
        token = self.token()
        path = f"/api/manage/groups/{self.group.pk}/mark/"
        first = self.post(path, {"student_id": self.student_session.pk}, token=token)
        self.assertEqual(first.status_code, 200, first.content)
        self.assertTrue(first.json()["created"])
        self.assertEqual(first.json()["row"]["status"], "present")
        self.assertEqual(Attendance.objects.filter(student=self.student_session, date=self.today).count(), 1)

        second = self.post(path, {"student_id": self.student_session.pk}, token=token)
        self.assertEqual(second.status_code, 200)
        self.assertFalse(second.json()["created"])
        self.assertEqual(Attendance.objects.filter(student=self.student_session, date=self.today).count(), 1)

    def test_a_makeup_record_is_marked_as_a_makeup(self):
        token = self.token()
        response = self.post(
            f"/api/manage/groups/{self.group.pk}/mark/",
            {"student_id": self.student_session.pk, "status": "makeup"},
            token=token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["row"]["status"], "makeup")
        self.assertEqual(response.json()["row"]["status_label"], "تعويض")

    def test_a_student_from_another_group_cannot_be_marked_here(self):
        token = self.token()
        response = self.post(
            f"/api/manage/groups/{self.group.pk}/mark/",
            {"student_id": self.student_other.pk},
            token=token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "not_in_group")
        self.assertFalse(Attendance.objects.filter(student=self.student_other).exists())

    def test_an_unknown_student_or_group_is_a_404(self):
        token = self.token()
        self.assertEqual(
            self.post(f"/api/manage/groups/{self.group.pk}/mark/", {"student_id": 999999}, token=token).status_code,
            404,
        )
        self.assertEqual(self.get("/api/manage/groups/999999/", token=token).status_code, 404)
        self.assertEqual(
            self.post("/api/manage/groups/999999/mark/", {"student_id": self.student_month.pk}, token=token).status_code,
            404,
        )

    def test_deleting_a_record_removes_it(self):
        token = self.token()
        record = Attendance.objects.filter(student=self.student_month).first()
        response = self.post(f"/api/manage/attendance/{record.pk}/delete/", token=token)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(Attendance.objects.filter(pk=record.pk).exists())
        self.assertEqual(
            self.post(f"/api/manage/attendance/{record.pk}/delete/", token=token).status_code, 404
        )

    def test_groups_lists_every_group_with_its_counts(self):
        token = self.token()
        body = self.get("/api/manage/groups/", token=token).json()
        names = {group["name"]: group for group in body["groups"]}
        self.assertEqual(set(names), {"مجموعة أ", "مجموعة ب"})
        self.assertEqual(names["مجموعة أ"]["students"], 2)
        self.assertEqual(names["مجموعة أ"]["present"], 1)


class ScanTests(ManagerApiBase):
    def test_scanning_a_card_records_attendance_and_takes_no_money(self):
        token = self.token()
        response = self.post("/api/manage/attendance/scan/", {"code": "1002"}, token=token)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["student"]["code"], "1002")
        # billing is monthly: the answer carries no amount and nothing is paid
        self.assertNotIn("collected", body)
        self.assertTrue(Attendance.objects.filter(student=self.student_session, date=self.today).exists())
        self.assertEqual(Payment.objects.filter(student=self.student_session).count(), 0)

    def test_scanning_the_same_card_twice_says_already(self):
        token = self.token()
        self.post("/api/manage/attendance/scan/", {"code": "1002"}, token=token)
        response = self.post("/api/manage/attendance/scan/", {"code": "1002"}, token=token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "already")
        self.assertEqual(
            Attendance.objects.filter(student=self.student_session, date=self.today).count(), 1
        )

    def test_an_unknown_code_and_an_empty_code_are_refused(self):
        token = self.token()
        unknown = self.post("/api/manage/attendance/scan/", {"code": "999999"}, token=token)
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(unknown.json()["status"], "unknown")
        empty = self.post("/api/manage/attendance/scan/", {"code": "  "}, token=token)
        self.assertEqual(empty.status_code, 400)


class StudentTests(ManagerApiBase):
    def test_the_list_can_be_searched_by_name_and_by_code(self):
        token = self.token()
        by_name = self.get("/api/manage/students/?q=منى", token=token).json()
        self.assertEqual([row["code"] for row in by_name["rows"]], ["1002"])
        by_code = self.get("/api/manage/students/?q=1003", token=token).json()
        self.assertEqual([row["code"] for row in by_code["rows"]], ["1003"])
        everything = self.get("/api/manage/students/", token=token).json()
        self.assertEqual(everything["total"], 3)

    def test_a_new_student_gets_the_next_code(self):
        token = self.token()
        response = self.post(
            "/api/manage/students/",
            {"name": "هدى فتحي", "group_id": self.group.pk,
             "school_stage": "secondary", "school_grade": "3"},
            token=token,
        )
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual(body["student"]["code"], "1004")
        self.assertEqual(body["student"]["group"], "مجموعة أ")
        self.assertEqual(Student.objects.get(code="1004").group.monthly_fee, 480)

    def test_a_new_student_with_a_used_code_is_refused(self):
        token = self.token()
        response = self.post("/api/manage/students/", {"name": "اسم", "code": "1001"}, token=token)
        self.assertEqual(response.status_code, 400)
        self.assertIn("مستخدم بالفعل", response.json()["error"])

    def test_a_student_without_a_name_is_refused(self):
        token = self.token()
        self.assertEqual(self.post("/api/manage/students/", {"name": "  "}, token=token).status_code, 400)
        self.assertEqual(Student.objects.filter(name="اسم").count(), 0)

    def test_a_price_sent_with_a_student_is_ignored(self):
        # The price lives on the subject, so an old client sending one cannot
        # set a second price - the student gets his subject's price.
        token = self.token()
        response = self.post(
            "/api/manage/students/",
            {"name": "اسم", "group_id": self.group.pk, "monthly_fee": "999",
             "school_stage": "secondary", "school_grade": "3"},
            token=token,
        )
        self.assertIn(response.status_code, (200, 201), response.content)
        student = Student.objects.get(name="اسم")
        self.assertEqual(student.group.monthly_fee, self.group.monthly_fee)
        self.assertNotEqual(student.group.monthly_fee, Decimal("999"))

    def test_a_student_can_hold_more_than_one_subject(self):
        # A student sits in as many subjects as he likes; each one is its own
        # enrollment with the subject's own monthly price.
        token = self.token()
        response = self.post(
            "/api/manage/students/",
            {"name": "هدى", "group_id": self.group.pk,
             "group_ids": [self.group.pk, self.other_group.pk],
             "school_stage": "secondary", "school_grade": "3"},
            token=token,
        )
        self.assertEqual(response.status_code, 201, response.content)
        student = Student.objects.get(name="هدى")
        self.assertEqual(
            sorted(row.group.name for row in student.enrollments.filter(active=True)),
            ["مجموعة أ", "مجموعة ب"],
        )
        body = response.json()["student"]
        self.assertEqual(len(body["subjects"]), 2)
        self.assertEqual(
            {row["name"]: Decimal(row["due"]["value"]) for row in body["subjects"]},
            {"مجموعة أ": Decimal("480"), "مجموعة ب": Decimal("400")},
        )
        self.assertEqual(student.monthly_due, Decimal("880"))

    def test_adding_a_subject_to_a_student_is_one_small_call(self):
        # The app can add a subject without resending the student's whole record.
        token = self.token()
        response = self.post(
            f"/api/manage/students/{self.student_month.pk}/",
            {"group_ids": [self.group.pk, self.other_group.pk]},
            token=token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.student_month.refresh_from_db()
        self.assertEqual(self.student_month.name, "أحمد علي")
        self.assertEqual(
            sorted(row.group.name for row in self.student_month.enrollments.filter(active=True)),
            ["مجموعة أ", "مجموعة ب"],
        )

    def test_each_subject_is_collected_and_counted_on_its_own(self):
        token = self.token()
        self.post(
            f"/api/manage/students/{self.student_month.pk}/",
            {"group_ids": [self.group.pk, self.other_group.pk]},
            token=token,
        )
        unpaid = {(row["code"], row["group"]) for row in self.get("/api/manage/payments/", token=token).json()["unpaid"]}
        self.assertIn(("1001", "مجموعة أ"), unpaid)
        self.assertIn(("1001", "مجموعة ب"), unpaid)

        # Paying one subject pays that subject only.
        self.post(
            "/api/manage/payments/collect/",
            {"student_id": self.student_month.pk, "group_id": self.group.pk},
            token=token,
        )
        unpaid = {(row["code"], row["group"]) for row in self.get("/api/manage/payments/", token=token).json()["unpaid"]}
        self.assertNotIn(("1001", "مجموعة أ"), unpaid)
        self.assertIn(("1001", "مجموعة ب"), unpaid)

        self.post(
            "/api/manage/payments/collect/",
            {"student_id": self.student_month.pk, "group_id": self.other_group.pk},
            token=token,
        )
        unpaid = {(row["code"], row["group"]) for row in self.get("/api/manage/payments/", token=token).json()["unpaid"]}
        self.assertNotIn(("1001", "مجموعة ب"), unpaid)
        self.assertTrue(services.month_paid(self.student_month, group=self.other_group))
        self.assertTrue(services.month_paid(self.student_month, group=self.group))

    def test_a_student_can_be_edited_and_moved_to_another_group(self):
        token = self.token()
        response = self.post(
            f"/api/manage/students/{self.student_month.pk}/",
            {"name": "أحمد علي محمد", "group_id": self.other_group.pk, "phone": "01000000001"},
            token=token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.student_month.refresh_from_db()
        self.assertEqual(self.student_month.name, "أحمد علي محمد")
        self.assertEqual(self.student_month.group_id, self.other_group.pk)
        self.assertEqual(self.student_month.phone, "01000000001")
        # Fields the app did not send are left as they were, and the price now
        # follows the subject he moved to.
        self.assertEqual(self.student_month.main_due, self.other_group.monthly_fee)

    def test_the_detail_page_carries_the_students_own_rows(self):
        token = self.token()
        body = self.get(f"/api/manage/students/{self.student_month.pk}/", token=token).json()
        self.assertEqual(body["student"]["code"], "1001")
        self.assertEqual(len(body["payments"]), 1)
        self.assertEqual(len(body["attendance"]), 1)
        self.assertEqual(Decimal(body["paid_total"]["value"]), Decimal("480"))
        self.assertEqual(body["student"]["attended"], 1)

    def test_an_unknown_student_is_a_404(self):
        token = self.token()
        self.assertEqual(self.get("/api/manage/students/999999/", token=token).status_code, 404)
        self.assertEqual(
            self.post("/api/manage/students/999999/", {"name": "اسم"}, token=token).status_code, 404
        )


class PaymentTests(ManagerApiBase):
    def test_collecting_a_month_moves_the_student_forward(self):
        token = self.token()
        key = services.month_key()
        response = self.post(
            "/api/manage/payments/collect/", {"student_id": self.student_month.pk}, token=token
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.student_month.refresh_from_db()
        self.assertEqual(self.student_month.paid_through, key)
        self.assertTrue(Payment.objects.filter(student=self.student_month, kind=Payment.KIND_MONTH).count() >= 2)
        self.assertEqual(response.json()["student"]["paid"], True)

    def test_collecting_can_take_a_chosen_amount(self):
        # above the subject's price is allowed: the row carries what was taken
        token = self.token()
        response = self.post(
            "/api/manage/payments/collect/",
            {"student_id": self.student_month.pk, "amount": "500"},
            token=token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["payment"]["amount"]["value"], "500.00")

    def test_collecting_below_the_subjects_price_is_refused(self):
        # a row that reads "paid" with part of the money missing is worse than
        # a refusal: the screen says so and the month stays owed
        token = self.token()
        before = Payment.objects.filter(student=self.student_month).count()
        response = self.post(
            "/api/manage/payments/collect/",
            {"student_id": self.student_month.pk, "amount": "250"},
            token=token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("أقل من الاشتراك", response.json()["error"])
        self.assertEqual(Payment.objects.filter(student=self.student_month).count(), before)

    def test_a_bad_month_is_refused(self):
        token = self.token()
        response = self.post(
            "/api/manage/payments/collect/",
            {"student_id": self.student_month.pk, "month": "12-2026"},
            token=token,
        )
        self.assertEqual(response.status_code, 400)

    def test_a_payment_can_be_added_with_a_note(self):
        token = self.token()
        response = self.post(
            "/api/manage/payments/add/",
            {"student_id": self.student_session.pk, "amount": "120", "kind": "other", "note": "كتاب"},
            token=token,
        )
        self.assertEqual(response.status_code, 201, response.content)
        payment = Payment.objects.get(student=self.student_session, note="كتاب")
        self.assertEqual(payment.amount, 120)
        self.assertEqual(payment.kind, Payment.KIND_OTHER)

    def test_a_zero_or_unknown_payment_is_refused(self):
        token = self.token()
        self.assertEqual(
            self.post(
                "/api/manage/payments/add/", {"student_id": self.student_session.pk, "amount": "0"}, token=token
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                "/api/manage/payments/add/",
                {"student_id": self.student_session.pk, "amount": "50", "kind": "nonsense"},
                token=token,
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                "/api/manage/payments/add/",
                {"student_id": self.student_session.pk, "amount": "50", "date": "31-12-2026"},
                token=token,
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post("/api/manage/payments/add/", {"student_id": 999999, "amount": "50"}, token=token).status_code,
            404,
        )

    def test_the_payments_page_lists_the_unpaid_and_the_months_rows(self):
        token = self.token()
        body = self.get("/api/manage/payments/", token=token).json()
        self.assertEqual(Decimal(body["collected"]["value"]), Decimal("480"))
        self.assertEqual(Decimal(body["expenses"]["value"]), Decimal("200"))
        self.assertEqual(Decimal(body["net"]["value"]), Decimal("280"))
        unpaid = {row["code"] for row in body["unpaid"]}
        self.assertEqual(unpaid, {"1001", "1002", "1003"})
        self.assertEqual(len(body["rows"]), 1)

        # After collecting, the student leaves the unpaid list.
        self.post("/api/manage/payments/collect/", {"student_id": self.student_month.pk}, token=token)
        body = self.get("/api/manage/payments/", token=token).json()
        self.assertEqual({row["code"] for row in body["unpaid"]}, {"1002", "1003"})


class ReportTests(ManagerApiBase):
    def test_the_report_adds_up_the_same_way_the_web_page_does(self):
        token = self.token()
        body = self.get("/api/manage/reports/", token=token).json()
        key = services.month_key()
        self.assertEqual(body["revenue"]["total"]["value"], str(services.revenue_of(key)["total"]))
        self.assertEqual(body["expenses"]["total"]["value"], str(services.expenses_of(key)["total"]))
        self.assertEqual(body["net"]["value"], str(services.net_of(key)))
        self.assertEqual(body["attendance_rate"], services.attendance_rate(key))
        self.assertEqual(len(body["groups"]), 2)
        self.assertEqual(body["teachers"][0]["name"], "أ. سامي")
        self.assertEqual(body["teachers"][0]["due"]["value"], "80.00")
        self.assertEqual(body["absent"][0]["code"], "1002")


class EmptyCenterTests(TestCase):
    """A fresh install with no rows must answer, not crash."""

    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user(username="manager", password="manager-pass", is_staff=True)
        response = self.client.post(
            "/api/manage/login/",
            data=json.dumps({"username": "manager", "password": "manager-pass"}),
            content_type="application/json",
        )
        self.token = response.json()["token"]

    def get(self, path):
        return self.client.get(path, HTTP_AUTHORIZATION=f"Bearer {self.token}")

    def test_the_management_pages_answer_on_an_empty_database(self):
        for path in ["/api/manage/home/", "/api/manage/groups/", "/api/manage/students/",
                     "/api/manage/payments/", "/api/manage/reports/"]:
            response = self.get(path)
            self.assertEqual(response.status_code, 200, path)

    def test_a_student_can_be_added_before_any_group_exists(self):
        response = self.client.post(
            "/api/manage/students/",
            data=json.dumps({"name": "أول طالب", "school_stage": "primary", "school_grade": "1"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Student.objects.get().code, "1001")
