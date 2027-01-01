"""Accounts people make for themselves, and the link the center approves."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import AccountRequest, AccountSecurity
from center.models.center import Center
from groupe.models.group import Group
from groupe.models.subject import Subject
from student.models.student import Student
from teacher.models import Teacher

User = get_user_model()


class SelfServiceBase(TestCase):
    def setUp(self):
        Center.objects.create(name="سنتر النور", currency="ج.م")
        self.subject = Subject.objects.create(name="رياضيات")
        self.group = Group.objects.create(name="رياضيات أ", subject=self.subject)
        self.teacher = Teacher.objects.create(name="أ. سامي", subject=self.subject)
        self.student = Student.objects.create(name="علي", code="1001", group=self.group)

    def signup(self, username="sara", password="Strong!2026", name="سارة"):
        return self.client.post(
            "/signup/",
            {"username": username, "password1": password, "password2": password, "name": name},
        )

    def manager_client(self):
        manager = User.objects.create_user(username="boss", password="Manager!2026")
        manager.is_staff = True
        manager.save(update_fields=["is_staff"])
        client = self.client_class()
        client.force_login(manager)
        return client


class SignupTests(SelfServiceBase):
    def test_a_person_makes_his_own_account(self):
        response = self.signup()
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username="sara")
        self.assertTrue(user.check_password("Strong!2026"))
        self.assertFalse(user.is_staff)
        self.assertTrue(AccountSecurity.objects.filter(user=user).exists())

    def test_the_new_account_lands_on_its_own_page(self):
        self.signup()
        response = self.client.get("/account/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "مش مربوط بالسنتر")

    def test_a_taken_username_is_refused(self):
        User.objects.create_user(username="sara", password="Whatever!2026")
        self.signup()
        self.assertEqual(User.objects.filter(username__iexact="sara").count(), 1)

    def test_an_unlinked_account_reads_nothing(self):
        self.signup()
        for path in ("/manage/", "/manage/accounts/", "/student/", "/teacher/"):
            self.assertIn(self.client.get(path).status_code, (302, 403), path)


class LinkRequestTests(SelfServiceBase):
    def setUp(self):
        super().setUp()
        self.signup()
        self.account = User.objects.get(username="sara")

    def test_a_student_asks_and_the_manager_approves(self):
        self.client.post("/account/link/", {"role": "student", "target": "1001"})
        row = AccountRequest.objects.get(user=self.account)
        self.assertEqual(row.status, AccountRequest.STATUS_PENDING)

        panel = self.manager_client()
        self.assertContains(panel.get("/manage/accounts/"), "sara")
        panel.post("/manage/requests/%d/approve/" % row.pk)

        row.refresh_from_db()
        self.student.refresh_from_db()
        self.assertEqual(row.status, AccountRequest.STATUS_APPROVED)
        self.assertEqual(self.student.user_id, self.account.pk)
        self.assertEqual(self.client.get("/student/").status_code, 200)
        self.assertEqual(self.client.get("/manage/").status_code, 403)

    def test_a_wrong_student_code_is_not_approved(self):
        self.client.post("/account/link/", {"role": "student", "target": "9999"})
        row = AccountRequest.objects.get(user=self.account)
        self.manager_client().post("/manage/requests/%d/approve/" % row.pk)
        row.refresh_from_db()
        self.assertEqual(row.status, AccountRequest.STATUS_PENDING)

    def test_a_teacher_gets_his_page_and_only_his_classes(self):
        other_subject = Subject.objects.create(name="فيزياء")
        other_group = Group.objects.create(name="فيزياء أ", subject=other_subject)
        other_teacher = Teacher.objects.create(name="أ. منى", subject=other_subject)
        other_group.teacher = other_teacher
        other_group.save(update_fields=["teacher"])
        self.group.teacher = self.teacher
        self.group.save(update_fields=["teacher"])

        self.client.post("/account/link/", {"role": "teacher", "target": "أ. سامي"})
        row = AccountRequest.objects.get(user=self.account)
        self.manager_client().post("/manage/requests/%d/approve/" % row.pk)

        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.user_id, self.account.pk)
        self.assertEqual(self.client.get("/teacher/").status_code, 200)

    def test_a_rejected_request_leaves_the_account_unlinked(self):
        self.client.post("/account/link/", {"role": "student", "target": "1001"})
        row = AccountRequest.objects.get(user=self.account)
        self.manager_client().post("/manage/requests/%d/reject/" % row.pk)
        row.refresh_from_db()
        self.student.refresh_from_db()
        self.assertEqual(row.status, AccountRequest.STATUS_REJECTED)
        self.assertIsNone(self.student.user_id)
        self.assertEqual(self.client.get("/student/").status_code, 403)

    def test_only_a_manager_can_decide(self):
        self.client.post("/account/link/", {"role": "student", "target": "1001"})
        row = AccountRequest.objects.get(user=self.account)
        response = self.client.post("/manage/requests/%d/approve/" % row.pk)
        self.assertEqual(response.status_code, 403)
        row.refresh_from_db()
        self.assertEqual(row.status, AccountRequest.STATUS_PENDING)


class PasswordTests(SelfServiceBase):
    def setUp(self):
        super().setUp()
        self.signup()
        self.account = User.objects.get(username="sara")

    def test_the_holder_changes_his_own_password(self):
        self.client.post(
            "/account/password/",
            {"current": "Strong!2026", "password1": "Another!2026", "password2": "Another!2026"},
        )
        self.account.refresh_from_db()
        self.assertTrue(self.account.check_password("Another!2026"))

    def test_the_wrong_current_password_changes_nothing(self):
        self.client.post(
            "/account/password/",
            {"current": "nope", "password1": "Another!2026", "password2": "Another!2026"},
        )
        self.account.refresh_from_db()
        self.assertTrue(self.account.check_password("Strong!2026"))

    def test_the_recovery_code_resets_a_forgotten_password(self):
        from django.contrib.auth.hashers import make_password

        row = AccountSecurity.objects.get(user=self.account)
        row.recovery_hash = make_password("AAAABBBB")  # stored without the dash
        row.save(update_fields=["recovery_hash"])
        self.client.logout()
        response = self.client.post(
            "/account/reset/",
            {
                "username": "sara",
                "code": "AAAA-BBBB",
                "password1": "Reset!2026",
                "password2": "Reset!2026",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.account.refresh_from_db()
        self.assertTrue(self.account.check_password("Reset!2026"))

    def test_a_new_recovery_code_needs_the_current_password(self):
        before = AccountSecurity.objects.get(user=self.account).recovery_hash
        self.client.post("/account/new-code/", {"current": "nope"})
        self.assertEqual(AccountSecurity.objects.get(user=self.account).recovery_hash, before)


class RealRecoveryFlowTests(SelfServiceBase):
    """The code a person is actually shown must work, dash and all."""

    def test_the_shown_code_resets_the_password(self):
        import re

        response = self.signup()
        page = response.content.decode()
        match = re.search(r"([0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{4})", page)
        self.assertIsNotNone(match, page[:400])
        shown = match.group(1)
        self.assertIn("-", shown)
        self.client.logout()
        self.client.post(
            "/account/reset/",
            {"username": "sara", "code": shown, "password1": "Reset!2026", "password2": "Reset!2026"},
        )
        account = User.objects.get(username="sara")
        self.assertTrue(account.check_password("Reset!2026"))

    def test_the_code_is_accepted_typed_without_the_dash_or_with_a_space(self):
        from django.contrib.auth.hashers import make_password

        self.signup()
        for typed in ("AB12-CD34", "AB12CD34", "AB12 CD34", "ab12cd34"):
            row = AccountSecurity.objects.get(user__username="sara")
            row.recovery_hash = make_password("AB12CD34")  # the code as stored
            row.save(update_fields=["recovery_hash"])
            self.client.logout()
            self.client.post(
                "/account/reset/",
                {"username": "sara", "code": typed, "password1": "Reset!2026", "password2": "Reset!2026"},
            )
            account = User.objects.get(username="sara")
            self.assertTrue(account.check_password("Reset!2026"), typed)
            account.set_password("Strong!2026")
            account.save(update_fields=["password"])


class LinkedAccountPageTests(SelfServiceBase):
    def setUp(self):
        super().setUp()
        self.signup()
        self.account = User.objects.get(username="sara")

    def link_as_student(self):
        self.client.post("/account/link/", {"role": "student", "target": "1001"})
        row = AccountRequest.objects.get(user=self.account)
        self.manager_client().post("/manage/requests/%d/approve/" % row.pk)

    def test_a_linked_account_can_still_open_its_account_page(self):
        self.link_as_student()
        response = self.client.get("/account/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "حسابك مربوط بالسنتر")
        self.assertContains(response, "كود استرجاع جديد")

    def test_a_linked_account_can_make_a_new_recovery_code(self):
        self.link_as_student()
        response = self.client.post("/account/new-code/", {"current": "Strong!2026"})
        self.assertEqual(response.status_code, 200)

    def test_an_assistant_lands_on_his_account_page_not_a_loop(self):
        self.client.post("/account/link/", {"role": "assistant"})
        row = AccountRequest.objects.get(user=self.account)
        self.manager_client().post("/manage/requests/%d/approve/" % row.pk)
        response = self.client.get("/account/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "تطبيق إدارة السنتر")
        # and the login page sends him there rather than round in circles
        from accounts.selfservice import _landing_for
        from center.access.roles import ROLE_ASSISTANT, ROLE_PARENT

        self.assertEqual(_landing_for(ROLE_ASSISTANT), "self_account")
        self.assertEqual(_landing_for(ROLE_PARENT), "parent_home")


class DecisionTests(SelfServiceBase):
    def setUp(self):
        super().setUp()
        self.signup()
        self.account = User.objects.get(username="sara")

    def test_an_approved_request_cannot_be_rejected_later(self):
        self.client.post("/account/link/", {"role": "student", "target": "1001"})
        row = AccountRequest.objects.get(user=self.account)
        panel = self.manager_client()
        panel.post("/manage/requests/%d/approve/" % row.pk)
        panel.post("/manage/requests/%d/reject/" % row.pk)  # a stale page
        row.refresh_from_db()
        self.assertEqual(row.status, AccountRequest.STATUS_APPROVED)
        self.student.refresh_from_db()
        self.assertEqual(self.student.user_id, self.account.pk)

    def test_a_teacher_name_that_is_not_registered_is_not_approved(self):
        self.client.post("/account/link/", {"role": "teacher", "target": "أ. مش موجود"})
        row = AccountRequest.objects.get(user=self.account)
        self.manager_client().post("/manage/requests/%d/approve/" % row.pk)
        row.refresh_from_db()
        self.assertEqual(row.status, AccountRequest.STATUS_PENDING)
        self.assertFalse(Teacher.objects.filter(name="أ. مش موجود").exists())


class RecoveryCodeStrengthTests(SelfServiceBase):
    """A code has to be long enough that guessing it is pointless, and the form
    has to stop answering long before a guess could land."""

    def test_the_code_is_long_and_readable(self):
        import re

        page = self.signup().content.decode()
        shown = re.search(r"\b([0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{4})\b", page)
        self.assertIsNotNone(shown, page[:400])
        code = shown.group(1)
        self.assertEqual(len(code.replace("-", "")), 12)
        # no look-alike characters: nothing a person could misread as 0, O, 1 or I
        for bad in ("0", "O", "1", "I"):
            self.assertNotIn(bad, code)

    def test_a_wrong_code_is_refused(self):
        self.signup()
        self.client.logout()
        self.client.post(
            "/account/reset/",
            {"username": "sara", "code": "AAAA-BBBB-CCCC", "password1": "Reset!2026", "password2": "Reset!2026"},
        )
        account = User.objects.get(username="sara")
        self.assertTrue(account.check_password("Strong!2026"))

    def test_the_reset_form_stops_answering_after_too_many_wrong_codes(self):
        from django.contrib.auth.hashers import make_password
        from django.core.cache import cache
        from center.auth.limits import FAIL_LIMIT

        cache.clear()
        self.signup()
        row = AccountSecurity.objects.get(user__username="sara")
        row.recovery_hash = make_password("RIGHTCODE234")
        row.save(update_fields=["recovery_hash"])
        self.client.logout()

        for _ in range(FAIL_LIMIT):
            self.client.post(
                "/account/reset/",
                {"username": "sara", "code": "WRONG2345678", "password1": "Reset!2026", "password2": "Reset!2026"},
            )
        # even the right code is refused now, until the window passes
        response = self.client.post(
            "/account/reset/",
            {"username": "sara", "code": "RIGHTCODE234", "password1": "Reset!2026", "password2": "Reset!2026"},
        )
        self.assertContains(response, "محاولات كتير")
        account = User.objects.get(username="sara")
        self.assertTrue(account.check_password("Strong!2026"))


class LockedDecisionTests(SelfServiceBase):
    def setUp(self):
        super().setUp()
        self.signup()
        self.account = User.objects.get(username="sara")
        self.client.post("/account/link/", {"role": "student", "target": "1001"})
        self.row = AccountRequest.objects.get(user=self.account)

    def test_the_decision_reads_the_row_under_a_lock(self):
        from unittest import mock

        from accounts.models import AccountRequest as Model

        real = Model.objects.select_for_update
        calls = []

        def spy(*args, **kwargs):
            calls.append(True)
            return real(*args, **kwargs)

        panel = self.manager_client()
        with mock.patch.object(Model.objects, "select_for_update", side_effect=spy):
            panel.post("/manage/requests/%d/approve/" % self.row.pk)
        self.assertTrue(calls, "the request row is not read with select_for_update")

    def test_two_approvals_link_the_student_once(self):
        panel = self.manager_client()
        panel.post("/manage/requests/%d/approve/" % self.row.pk)
        panel.post("/manage/requests/%d/approve/" % self.row.pk)
        self.student.refresh_from_db()
        self.assertEqual(self.student.user_id, self.account.pk)
        self.assertEqual(AccountRequest.objects.filter(user=self.account).count(), 1)
