"""The thirteen findings from the outside review, each with the case it named.

Every test here fails on the code before the fix and passes after it.
"""
import json
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from accounts.models import AccountRequest, AccountSecurity
from assistant.models.assistant import Assistant
from attendance.models.attendance import Attendance
from center import services
from center.models.center import Center
from center.models.reference import Reference
from center.models.stage import Stage
from center.tests.test_manager_api import ManagerApiBase
from exam.models.attempt import Attempt
from exam.models.exam import Exam
from exam.models.paper import PaperQuestion
from exam.models.question import Question
from groupe.models.group import Group
from groupe.models.subject import Subject
from money.models.revenue import Revenue
from payment.models.payment import Payment
from payment.models.subscription import Subscription
from printing.models.job import PrintJob
from student.models.student import Student
from teacher.models import Teacher

User = get_user_model()


class TwoGroupsBase(ManagerApiBase):
    """A center with two classes, a manager and an assistant."""

    def setUp(self):
        super().setUp()
        self.assistant_user = User.objects.create_user(username="assist", password="assist-pass")
        self.assistant = Assistant.objects.create(user=self.assistant_user)
        self.assistant.groups.set([self.group])
        # a student of his own with no payment yet, so the money tests start clean
        self.payer = Student.objects.create(code="1099", name="طالب جديد", group=self.group)

    def assistant_post(self, path, payload):
        row, _ = self._token(self.assistant_user)
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer %s" % row.key,
        )

    def _token(self, user):
        from api.models import ApiToken

        return ApiToken.objects.get_or_create(key="tok-%s" % user.pk, defaults={"user": user})


class OnePaymentPerMonthTests(TwoGroupsBase):
    """2. Collecting the same month twice must not count the money twice."""

    def test_collecting_twice_makes_one_payment(self):
        for _ in range(2):
            response = self.assistant_post(
                "/api/manage/payments/collect/",
                {"student_id": self.payer.pk},
            )
            self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Payment.objects.filter(student=self.payer).count(), 1)
        from money import services as money_services

        paid = money_services.revenue_of()["payments"]
        self.assertEqual(
            sum(row.amount for row in paid if row.student_id == self.payer.pk), Decimal("480.00")
        )

    def test_a_second_collection_corrects_the_amount_instead_of_adding_one(self):
        from payment import services as payment_services

        payment_services.collect_month(self.payer, amount=Decimal("500"))
        payment_services.collect_month(self.payer, amount=Decimal("480"))
        rows = Payment.objects.filter(student=self.payer)
        self.assertEqual(rows.count(), 1)
        self.assertEqual(rows.first().amount, Decimal("480.00"))


class AssistantCollectionTests(TwoGroupsBase):
    """3. The counter takes the subject's price, in a subject it may touch."""

    def test_a_group_outside_his_classes_is_refused(self):
        response = self.assistant_post(
            "/api/manage/payments/collect/",
            {"student_id": self.payer.pk, "group_id": self.other_group.pk},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_scope")

    def test_a_subject_the_student_does_not_sit_is_refused(self):
        other_subject = Subject.objects.create(name="فيزياء")
        stranger = Group.objects.create(name="فيزياء أ", subject=other_subject)
        self.assistant.groups.set([self.group, stranger])
        response = self.assistant_post(
            "/api/manage/payments/collect/",
            {"student_id": self.payer.pk, "group_id": stranger.pk},
        )
        self.assertEqual(response.status_code, 400)

    def test_the_amount_he_sends_is_ignored(self):
        response = self.assistant_post(
            "/api/manage/payments/collect/",
            {"student_id": self.payer.pk, "amount": "1"},
        )
        self.assertEqual(response.status_code, 200, response.content)
        payment = Payment.objects.get(student=self.payer)
        self.assertEqual(payment.amount, Decimal("480.00"))

    def test_the_message_he_gets_carries_no_figure(self):
        response = self.assistant_post(
            "/api/manage/payments/collect/",
            {"student_id": self.payer.pk},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("480", response.json()["message"])

    def test_a_manager_may_still_set_the_amount(self):
        # the figure is his to type - but a monthly collection is the month
        # settled, so it cannot be less than the subject's price
        from api.models import ApiToken

        row, _ = ApiToken.objects.get_or_create(key="manager-token", defaults={"user": self.manager})
        response = self.client.post(
            "/api/manage/payments/collect/",
            data=json.dumps({"student_id": self.payer.pk, "amount": "500"}),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer %s" % row.key,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Payment.objects.get(student=self.payer).amount, Decimal("500.00"))

    def test_a_manager_cannot_mark_a_month_paid_for_less_than_its_price(self):
        from api.models import ApiToken

        row, _ = ApiToken.objects.get_or_create(key="manager-token", defaults={"user": self.manager})
        response = self.client.post(
            "/api/manage/payments/collect/",
            data=json.dumps({"student_id": self.payer.pk, "amount": "300"}),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer %s" % row.key,
        )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(Payment.objects.filter(student=self.payer).exists())


class TrueFalseGradingTests(TestCase):
    """4. An empty or nonsense answer is not "false"."""

    def setUp(self):
        self.question = Question.objects.create(
            text="الأرض مسطحة", kind=2, answer="false", active=True
        )

    def test_an_empty_answer_is_wrong_against_a_false_key(self):
        self.assertFalse(self.question.correct(""))

    def test_nonsense_is_wrong_against_a_false_key(self):
        self.assertFalse(self.question.correct("banana"))

    def test_the_written_word_false_is_right(self):
        for value in ("false", "خطأ", "غلط", "0", "لا"):
            self.assertTrue(self.question.correct(value), value)

    def test_true_is_still_wrong_against_a_false_key(self):
        self.assertFalse(self.question.correct("صح"))


class BulkAndSyncScopeTests(TwoGroupsBase):
    """5. The bulk scan and the offline sync hold to his classes too."""

    def test_bulk_scan_refuses_a_card_from_another_class(self):
        response = self.assistant_post(
            "/api/manage/attendance/scan-bulk/", {"codes": ["1003"]}
        )
        self.assertEqual(response.status_code, 200, response.content)
        row = response.json()["results"][0]
        self.assertEqual(row["status"], "out_of_scope")
        self.assertEqual(Attendance.objects.filter(student=self.student_other).count(), 0)

    def test_bulk_scan_still_records_his_own_class(self):
        response = self.assistant_post(
            "/api/manage/attendance/scan-bulk/", {"codes": ["1001"]}
        )
        self.assertEqual(response.json()["results"][0]["status"], "ok")

    def test_offline_sync_refuses_a_card_from_another_class(self):
        mark = {
            "client_id": "c-1",
            "card": "1003",
            "date": services.today().isoformat(),
            "slot": 1,
        }
        response = self.assistant_post("/api/manage/sync/marks/", {"marks": [mark]})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["results"][0]["outcome"], "rejected")
        self.assertEqual(response.json()["results"][0]["reason"], "out_of_scope")
        self.assertEqual(Attendance.objects.filter(student=self.student_other).count(), 0)


class DeletePaymentTests(TwoGroupsBase):
    """6. Deleting the payment takes the month back off "paid"."""

    def test_the_month_is_unpaid_again_after_deleting_the_payment(self):
        from payment import services as payment_services

        subscription, payment = payment_services.collect_month(self.payer)
        self.assertTrue(payment_services.month_paid(self.payer))
        manager = Client()
        manager.force_login(self.manager)
        manager.post("/manage/payments/%d/delete/" % payment.pk)
        self.assertFalse(payment_services.month_paid(self.payer))
        self.payer.refresh_from_db()
        self.assertFalse(self.payer.paid_through)


class RemainingSessionsTests(TestCase):
    """7. The allowance and the count are the same subject."""

    def test_a_second_subject_does_not_eat_the_first_ones_lessons(self):
        from payment import services as payment_services
        from student.models.enrollment import Enrollment

        center = Center.get()
        center.name = "سنتر"
        center.save()
        subject_a = Subject.objects.create(name="رياضيات")
        subject_b = Subject.objects.create(name="فيزياء")
        group_a = Group.objects.create(name="أ", subject=subject_a, sessions_per_month=8)
        group_b = Group.objects.create(name="ب", subject=subject_b, sessions_per_month=8)
        student = Student.objects.create(code="2001", name="طالب", group=group_a)
        Enrollment.objects.get_or_create(student=student, group=group_a, defaults={"active": True})
        Enrollment.objects.get_or_create(student=student, group=group_b, defaults={"active": True})
        day = services.today()
        Attendance.objects.create(student=student, group=group_a, date=day)
        Attendance.objects.create(student=student, group=group_b, date=day)
        # one lesson of the first subject, so seven are left of its eight
        self.assertEqual(payment_services.remaining_sessions(student), 7)


class MediaTests(TwoGroupsBase):
    """1. A printed statement is the manager's, and only his center's."""

    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)
        self.override = override_settings(MEDIA_ROOT=self.media, SERVE_STATIC_FILES=True)
        self.override.enable()
        self.addCleanup(self.override.disable)

    def write(self, relative, body=b"%PDF-1.4 test"):
        import os

        path = os.path.join(self.media, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(body)

    def test_a_printed_statement_needs_a_login(self):
        self.write("prints/local/statement.pdf")
        self.assertEqual(self.client.get("/media/prints/local/statement.pdf").status_code, 404)

    def test_a_student_cannot_read_a_printed_statement(self):
        self.write("prints/local/statement.pdf")
        client = Client()
        client.force_login(self.student_user)
        self.assertEqual(client.get("/media/prints/local/statement.pdf").status_code, 404)

    def test_the_manager_reads_his_own_statement(self):
        self.write("prints/local/statement.pdf")
        manager = Client()
        manager.force_login(self.manager)
        response = manager.get("/media/prints/local/statement.pdf")
        self.assertEqual(response.status_code, 200)

    def test_a_center_cannot_read_another_centers_print(self):
        from unittest import mock

        from django.http import Http404

        from smart_center_app import serving

        self.write("prints/other-center/statement.pdf")
        request = type("R", (), {"user": self.manager})()
        with mock.patch("control.current.get_alias", return_value="nour"):
            with self.assertRaises(Http404):
                serving.uploaded_file(request, "prints/other-center/statement.pdf")

    def test_the_logo_stays_open_for_the_sign_in_screen(self):
        self.write("logo/center.png", b"\x89PNG\r\n\x1a\n")
        self.assertEqual(self.client.get("/media/logo/center.png").status_code, 200)

    def test_a_video_file_needs_an_account_and_a_right_to_it(self):
        self.write("videos/lesson.mp4", b"data")
        self.assertEqual(self.client.get("/media/videos/lesson.mp4").status_code, 404)
        from video.models import SOURCE_FILE, Video

        Video.objects.create(
            title="درس", group=self.group, source=SOURCE_FILE, file="videos/lesson.mp4"
        )
        client = Client()
        client.force_login(self.student_user)
        self.assertEqual(client.get("/media/videos/lesson.mp4").status_code, 200)

    def test_the_path_cannot_climb_out_of_the_folder(self):
        manager = Client()
        manager.force_login(self.manager)
        self.assertIn(
            manager.get("/media/prints/../../../etc/passwd").status_code, (400, 404)
        )


class ZeroDurationTests(TestCase):
    """9. A duration of zero means no clock, not no time at all."""

    def setUp(self):
        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})
        subject = Subject.objects.create(name="رياضيات")
        self.group = Group.objects.create(name="أ", subject=subject)
        self.student = Student.objects.create(code="3001", name="طالب", group=self.group)

    def make_exam(self, duration, closes_at=None):
        exam = Exam.objects.create(
            title="امتحان", group=self.group, max_score=10, mode=2, date=services.today(),
            duration_minutes=duration, closes_at=closes_at,
        )
        question = Question.objects.create(text="س", kind=1, answer="أ", active=True)
        PaperQuestion.objects.create(exam=exam, question=question, order=1, points=10)
        return exam

    def test_a_zero_duration_sitting_is_still_open_a_minute_later(self):
        from exam.services.sitting import start_attempt

        exam = self.make_exam(0)
        attempt = start_attempt(exam, self.student)
        later = attempt.started_at + timedelta(minutes=1)
        self.assertGreater(attempt.seconds_left(later), 0)
        self.assertTrue(attempt.is_open(later))

    def test_a_closing_time_ends_the_open_ended_sitting(self):
        from exam.services.sitting import start_attempt

        closes = timezone.now() + timedelta(hours=2)
        exam = self.make_exam(0, closes_at=closes)
        attempt = start_attempt(exam, self.student)
        self.assertEqual(attempt.deadline_at, closes)


class SecondSubjectExamTests(TestCase):
    """10. A student's other subject has exams too."""

    def setUp(self):
        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})
        from student.models.enrollment import Enrollment

        subject_a = Subject.objects.create(name="رياضيات")
        subject_b = Subject.objects.create(name="فيزياء")
        self.group_a = Group.objects.create(name="أ", subject=subject_a)
        self.group_b = Group.objects.create(name="ب", subject=subject_b)
        self.student = Student.objects.create(code="4001", name="طالب", group=self.group_a)
        Enrollment.objects.get_or_create(student=self.student, group=self.group_a, defaults={"active": True})
        Enrollment.objects.get_or_create(student=self.student, group=self.group_b, defaults={"active": True})
        user = User.objects.create_user(username="4001", password="student-pass")
        self.student.user = user
        self.student.save(update_fields=["user"])
        self.exam_b = Exam.objects.create(
            title="امتحان الفيزياء", group=self.group_b, max_score=10, mode=2,
            date=services.today(),
        )
        question = Question.objects.create(text="س", kind=1, answer="أ", active=True)
        PaperQuestion.objects.create(exam=self.exam_b, question=question, order=1, points=10)

    def test_the_second_subject_exam_is_listed(self):
        from student.app.exams import _exams_for

        titles = [row["title"] for row in _exams_for(self.student)]
        self.assertIn("امتحان الفيزياء", titles)

    def test_he_can_start_the_second_subject_exam(self):
        from api.models import ApiToken

        row, _ = ApiToken.objects.get_or_create(key="s-token", defaults={"user": self.student.user})
        response = self.client.post(
            "/api/exams/%d/start/" % self.exam_b.pk,
            data="{}",
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer %s" % row.key,
        )
        self.assertEqual(response.status_code, 200, response.content)


class VideoRoleTests(TwoGroupsBase):
    """11. Uploading a video is the manager's work."""

    def test_a_student_cannot_upload_a_video(self):
        client = Client()
        client.force_login(self.student_user)
        from django.core.files.uploadedfile import SimpleUploadedFile

        response = client.post(
            "/manage/videos/upload/",
            {"title": "درس", "file": SimpleUploadedFile("x.mp4", b"data")},
        )
        self.assertEqual(response.status_code, 403)


class BuilderQuestionTests(TwoGroupsBase):
    """12. The exam builder checks the question it is handed."""

    def setUp(self):
        super().setUp()
        self.exam = Exam.objects.create(
            title="امتحان", group=self.group, max_score=10, mode=1, date=services.today()
        )
        self.other_subject = Subject.objects.create(name="فيزياء")
        self.other = Group.objects.create(name="فيزياء أ", subject=self.other_subject)
        self.foreign = Question.objects.create(
            text="سؤال لمجموعة تانية", kind=1, answer="أ", active=True, group=self.other
        )
        self.retired = Question.objects.create(
            text="سؤال متوقف", kind=1, answer="أ", active=False, group=self.group
        )

    def test_a_question_from_another_group_is_refused(self):
        manager = Client()
        manager.force_login(self.manager)
        manager.post(
            "/manage/exams/%d/paper/" % self.exam.pk,
            {"action": "add", "question": self.foreign.pk},
        )
        self.assertEqual(PaperQuestion.objects.filter(exam=self.exam).count(), 0)

    def test_an_inactive_question_is_refused(self):
        manager = Client()
        manager.force_login(self.manager)
        manager.post(
            "/manage/exams/%d/paper/" % self.exam.pk,
            {"action": "add", "question": self.retired.pk},
        )
        self.assertEqual(PaperQuestion.objects.filter(exam=self.exam).count(), 0)


class ResetLimitPerCenterTests(TestCase):
    """13. A wrong code in one center does not lock another center's account."""

    def test_the_counter_carries_the_center(self):
        from accounts import selfservice
        from control import current
        from django.test import RequestFactory

        request = RequestFactory().post("/account/reset/", REMOTE_ADDR="192.168.1.20")
        current.set_alias("nour")
        self.addCleanup(current.clear)
        first = selfservice._reset_key(request, "sara")
        current.set_alias("another")
        second = selfservice._reset_key(request, "sara")
        self.assertNotEqual(first, second)
        self.assertIn("nour", first)


class NavKeepsTheCenterTests(TestCase):
    """8. Links and redirects stay inside the center the page was opened on."""

    databases = {"default", "control"}

    def setUp(self):
        from control.models import CenterFile

        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})
        self.slug = "nour-000001"
        from control.models import CenterRequest

        request_row = CenterRequest.objects.create(name="سنتر", owner_name="صاحب", phone="0100")
        self.row = CenterFile.objects.create(
            slug=self.slug, name="سنتر", owner_username="boss", path=":memory:",
            request=request_row,
        )

    def test_the_sidebar_links_carry_the_center(self):
        from center.context.nav import manager_nav_items

        request = type("R", (), {"center": self.row})()
        urls = [item["url"] for item in manager_nav_items(request)]
        self.assertTrue(urls)
        for url in urls:
            self.assertTrue(url.startswith("/c/%s/" % self.slug), url)

    def test_a_redirect_goes_back_into_the_center(self):
        from control.middleware import _keep_inside
        from django.http import HttpResponseRedirect

        response = _keep_inside(HttpResponseRedirect("/students/"), self.slug)
        self.assertEqual(response["Location"], "/c/%s/students/" % self.slug)

    def test_a_shared_path_is_left_alone(self):
        from control.middleware import _keep_inside
        from django.http import HttpResponseRedirect

        response = _keep_inside(HttpResponseRedirect("/api/ping/"), self.slug)
        self.assertEqual(response["Location"], "/api/ping/")

    def test_a_single_center_install_is_untouched(self):
        from center.context.nav import manager_nav_items

        urls = [item["url"] for item in manager_nav_items(None)]
        self.assertTrue(urls)
        for url in urls:
            self.assertFalse(url.startswith("/c/"), url)


class BarePanelPathTests(TestCase):
    """On a hub, the panel is only reachable through a center's own address."""

    databases = {"default", "control"}

    def setUp(self):
        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})
        manager = User.objects.create_user(username="boss2", password="Manager!2026x")
        manager.is_staff = True
        manager.save(update_fields=["is_staff"])

    def test_a_bare_panel_path_is_refused_once_a_center_exists(self):
        from control.models import CenterFile, CenterRequest

        request_row = CenterRequest.objects.create(name="سنتر", owner_name="ص", phone="0100")
        CenterFile.objects.create(
            slug="nour-000002", name="سنتر", owner_username="boss", path=":memory:",
            request=request_row,
        )
        client = Client()
        client.force_login(User.objects.get(username="boss2"))
        self.assertEqual(client.get("/manage/").status_code, 404)
        self.assertEqual(client.get("/manage/students/").status_code, 404)
        # the hub's own pages and the shared surfaces still answer
        self.assertNotEqual(client.get("/control/").status_code, 404)

    def test_a_single_center_install_is_untouched(self):
        client = Client()
        client.force_login(User.objects.get(username="boss2"))
        self.assertEqual(client.get("/manage/").status_code, 200)
