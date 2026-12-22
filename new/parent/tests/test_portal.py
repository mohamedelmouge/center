"""The parent portal: two children, one login, read-only except the comment thread."""
import json
from datetime import date, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from attendance.models.attendance import Attendance
from center.models.center import Center
from center.models.notice import Notice
from center.models.stage import Stage
from comments.models import Comment
from comments.models import ROLE_CENTER
from comments.models import ROLE_PARENT
from groupe.models.group import Group
from payment.models.payment import Payment
from parent.models import ParentLink, ParentProfile
from parent.tests.helpers import make_parent, make_student
from student.models.student import Student


class ParentBase(TestCase):
    def setUp(self):
        Center.get()
        self.stage = Stage.objects.create(name="ثانوي")
        self.group = Group.objects.create(name="مجموعة أ", code="G1", stage=self.stage, monthly_fee=Decimal("500"))
        self.ali = make_student("علي", "1001", self.group)
        self.sara = make_student("سارة", "1002", self.group)
        self.parent = make_parent("أبو علي", "01000000001", "Parent!2026")
        ParentLink.objects.create(parent=self.parent, student=self.ali)
        Attendance.objects.create(student=self.ali, group=self.group, date=date.today(), time=time(16, 0))
        Payment.objects.create(student=self.ali, amount=Decimal("500"), date=date.today(), kind=Payment.KIND_MONTH)


class PortalPagesTests(ParentBase):
    def test_a_parent_sees_the_children_linked_to_him_only(self):
        client = Client()
        client.force_login(self.parent.user)
        response = client.get(reverse("parent_home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "علي")
        self.assertNotContains(response, "سارة")

    def test_linking_a_second_child_makes_him_switchable(self):
        ParentLink.objects.create(parent=self.parent, student=self.sara)
        client = Client()
        client.force_login(self.parent.user)
        response = client.get(reverse("parent_home") + f"?child={self.sara.pk}")
        self.assertContains(response, "سارة")
        self.assertEqual(response.context["child"], self.sara)

    def test_a_child_that_is_not_his_is_ignored(self):
        other = make_student("حد تاني", "1003", self.group)
        client = Client()
        client.force_login(self.parent.user)
        response = client.get(reverse("parent_home") + f"?child={other.pk}")
        self.assertNotEqual(response.context["child"], other)

    def test_every_screen_renders_for_a_parent(self):
        client = Client()
        client.force_login(self.parent.user)
        for name in ["parent_home", "parent_attendance", "parent_payments", "parent_grades", "parent_notices"]:
            with self.subTest(name=name):
                self.assertEqual(client.get(reverse(name)).status_code, 200)

    def test_a_manager_account_cannot_open_the_parent_portal(self):
        manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        manager.is_staff = True
        manager.save()
        client = Client()
        client.force_login(manager)
        self.assertEqual(client.get(reverse("parent_home")).status_code, 403)

    def test_a_student_account_cannot_open_the_parent_portal(self):
        from center.tests.helpers import make_student_account

        account = make_student_account(self.ali)
        client = Client()
        client.force_login(account)
        self.assertEqual(client.get(reverse("parent_home")).status_code, 403)


class SameNumbersTests(ParentBase):
    def test_the_parent_and_the_student_see_the_same_attendance_and_money(self):
        from student.app.payload import _attendance_rows, _payment_rows

        client = Client()
        client.force_login(self.parent.user)
        response = client.get(reverse("parent_attendance"))
        parent_rows = response.context["attendance"]
        self.assertEqual(parent_rows, _attendance_rows(self.ali))

        response = client.get(reverse("parent_payments"))
        self.assertEqual(response.context["payments"], _payment_rows(self.ali))


class CommentTests(ParentBase):
    def test_a_comment_reaches_the_center_and_makes_a_notice(self):
        client = Client()
        client.force_login(self.parent.user)
        payment = Payment.objects.filter(student=self.ali).first()
        from comments import services as comment_services

        row, state = comment_services.add(
            self.parent.user, self.ali, "payment", payment.pk, "دفعت الشهر ده", client_id="dev-1"
        )
        self.assertEqual(state, "created")
        self.assertEqual(row.author_role, ROLE_PARENT)
        self.assertTrue(Notice.objects.filter(kind="parent_comment").exists())
        self.assertEqual(comment_services.counts_for(self.ali), 1)

    def test_the_same_client_id_twice_writes_one_comment(self):
        from comments import services as comment_services

        first, _ = comment_services.add(self.parent.user, self.ali, "payment", 1, "نفس الرسالة", client_id="dev-2")
        second, state = comment_services.add(self.parent.user, self.ali, "payment", 1, "نفس الرسالة", client_id="dev-2")
        self.assertEqual(state, "duplicate")
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Comment.objects.filter(client_id="dev-2").count(), 1)

    def test_the_center_reply_is_marked_as_the_centers(self):
        from comments import services as comment_services

        comment_services.add(self.parent.user, self.ali, "grade", 1, "ليه الدرجة قليلة؟", client_id="dev-3")
        reply, _state = comment_services.add(None, self.ali, "grade", 1, "الامتحان كان صعب", role=ROLE_CENTER)
        self.assertEqual(reply.author_role, ROLE_CENTER)
        self.assertEqual(comment_services.threads_for_student(self.ali).count(), 2)


class ApiTests(ParentBase):
    def login(self, phone="01000000001", password="Parent!2026"):
        return self.client.post(
            "/api/parent/login/", data=json.dumps({"phone": phone, "password": password}),
            content_type="application/json",
        )

    def test_login_returns_a_token_and_the_children(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("token", body)
        self.assertEqual(len(body["children"]), 1)
        self.assertEqual(body["children"][0]["code"], "1001")

    def test_a_wrong_password_is_refused(self):
        self.assertEqual(self.login(password="wrong-one").status_code, 401)

    def test_the_token_is_needed(self):
        self.assertEqual(self.client.get("/api/parent/home/").status_code, 401)

    def test_home_returns_only_the_linked_child(self):
        token = self.login().json()["token"]
        response = self.client.get("/api/parent/home/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["student"]["code"], "1001")

    def test_a_student_token_cannot_use_the_parent_api(self):
        from center.tests.helpers import make_student_account
        from api.tokens import issue_token

        account = make_student_account(self.ali)
        token = issue_token(account)
        response = self.client.get("/api/parent/home/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 403)

    def test_a_comment_through_the_api_is_idempotent(self):
        token = self.login().json()["token"]
        payload = {"child": self.ali.pk, "entity": "attendance", "entity_id": 1, "body": "ابني غايب ليه؟", "client_id": "phone-1"}
        first = self.client.post("/api/parent/comments/add/", data=json.dumps(payload),
                                 content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {token}")
        second = self.client.post("/api/parent/comments/add/", data=json.dumps(payload),
                                  content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.json()["state"], "duplicate")
        self.assertEqual(Comment.objects.count(), 1)

    def test_sync_carries_every_child(self):
        ParentLink.objects.create(parent=self.parent, student=self.sara)
        token = self.login().json()["token"]
        response = self.client.get("/api/parent/sync/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["children"]), 2)
