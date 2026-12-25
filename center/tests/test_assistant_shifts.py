"""The assistant's own attendance: the two buttons, the log, the month figure.

What this file protects:

* «تسجيل حضور» and «تسجيل انصراف» are the assistant's own rows, written by the
  assistant's account only — a manager's token cannot press them for him;
* a second press of حضور while he is inside does not open a second row, and
  انصراف never writes an end time nobody saw: a forgotten day stays open and the
  month figure reports it;
* the month's إحصاء (days, hours, average arrival, lateness) is computed once in
  ``center.services`` for the app and the portal;
* the month-end notice reaches the manager once per assistant per finished
  month, and the same month is never announced twice;
* nothing here hands the assistant a manager page, and no money figure appears
  in his payloads.
"""
import json
from datetime import  datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from center import services
from assistant.models.assistant import Assistant
from assistant.models.notice import AssistantMonthNotice
from assistant.models.shift import AssistantShift
from center.models.notice import Notice
from center.tests.test_manager_api import ManagerApiBase

User = get_user_model()

PASSWORD = "Assistant!2026"


def make_assistant(username="assistant1", name="مساعد السنتر", shift_start=None, active=True):
    user = User.objects.create_user(username=username, password=PASSWORD, first_name=name)
    if not active:
        user.is_active = False
        user.save(update_fields=["is_active"])
    return Assistant.objects.create(user=user, shift_start=shift_start)


def at(day, hour, minute=0):
    """A local time on that day, as the server stores it."""
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


class AssistantShiftApiTests(ManagerApiBase):
    def setUp(self):
        super().setUp()
        self.assistant = make_assistant()
        self.assistant_token = self._token_for(self.assistant.user)

    def _token_for(self, user):
        response = self.client.post(
            "/api/manage/login/",
            data=json.dumps({"username": user.username, "password": PASSWORD}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["token"]

    def test_check_in_opens_one_row(self):
        response = self.post("/api/manage/assistant/checkin/", {}, token=self.assistant_token)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["today"]["state"], "in")
        self.assertTrue(body["today"]["open_since"])
        self.assertEqual(AssistantShift.objects.count(), 1)
        self.assertIn("حضور", body["message"])

    def test_a_second_check_in_does_not_open_a_second_row(self):
        self.post("/api/manage/assistant/checkin/", {}, token=self.assistant_token)
        response = self.post("/api/manage/assistant/checkin/", {}, token=self.assistant_token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "already")
        self.assertEqual(AssistantShift.objects.count(), 1)

    def test_check_out_closes_the_row(self):
        self.post("/api/manage/assistant/checkin/", {}, token=self.assistant_token)
        response = self.post("/api/manage/assistant/checkout/", {}, token=self.assistant_token)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["today"]["state"], "out")
        row = AssistantShift.objects.get()
        self.assertIsNotNone(row.checked_out_at)

    def test_check_out_without_a_check_in_says_so(self):
        response = self.post("/api/manage/assistant/checkout/", {}, token=self.assistant_token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "none")
        self.assertEqual(AssistantShift.objects.count(), 0)

    def test_a_forgotten_day_stays_open_and_is_reported(self):
        yesterday = services.today() - timedelta(days=1)
        AssistantShift.objects.create(
            assistant=self.assistant,
            work_date=yesterday,
            checked_in_at=at(yesterday, 15, 0),
        )
        response = self.post("/api/manage/assistant/checkout/", {}, token=self.assistant_token)
        self.assertEqual(response.json()["status"], "stale")
        self.assertEqual(AssistantShift.objects.filter(checked_out_at__isnull=True).count(), 1)

    def test_a_manager_cannot_press_the_buttons(self):
        token = self.token()
        for path in ("/api/manage/assistant/checkin/", "/api/manage/assistant/checkout/"):
            response = self.post(path, {}, token=token)
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(response.json()["code"], "not_assistant")
        self.assertEqual(AssistantShift.objects.count(), 0)

    def test_the_assistant_gets_his_own_log_without_money(self):
        services.assistant_check_in(self.assistant, when=at(services.today(), 15, 5))
        response = self.get("/api/manage/assistant/me/", token=self.assistant_token)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["assistant"]["username"], "assistant1")
        self.assertEqual(len(body["log"]), 1)
        self.assertEqual(body["log"][0]["in"], "15:05")
        text = json.dumps(body)
        for word in ("revenue", "expenses", "net", "collected", "amount"):
            self.assertNotIn(word, text)

    def test_the_assistant_cannot_read_the_roster_of_assistants(self):
        response = self.get("/api/manage/assistants/", token=self.assistant_token)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_forbidden")
        response = self.get(
            "/api/manage/assistants/%d/" % self.assistant.pk, token=self.assistant_token
        )
        self.assertEqual(response.status_code, 403)

    def test_the_manager_sees_who_is_in_today(self):
        services.assistant_check_in(self.assistant, when=at(services.today(), 15, 0))
        response = self.get("/api/manage/assistants/", token=self.token())
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(len(body["assistants"]), 1)
        row = body["assistants"][0]
        self.assertEqual(row["name"], "مساعد السنتر")
        self.assertEqual(row["today"]["state"], "in")
        self.assertEqual(row["month"]["days"], 1)

    def test_the_manager_opens_one_assistants_month(self):
        today = services.today()
        services.assistant_check_in(self.assistant, when=at(today, 15, 0))
        services.assistant_check_out(self.assistant, when=at(today, 19, 30))
        response = self.get(
            "/api/manage/assistants/%d/" % self.assistant.pk, token=self.token()
        )
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["month"]["days"], 1)
        self.assertEqual(body["month"]["hours"], 4.5)
        self.assertEqual(body["log"][0]["out"], "19:30")

    def test_the_home_screen_carries_the_two_buttons_state(self):
        services.assistant_check_in(self.assistant, when=at(services.today(), 15, 0))
        response = self.get("/api/manage/home/", token=self.assistant_token)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["shift"]["state"], "in")
        self.assertEqual(body["shift"]["open_since"], "15:00")
        self.assertNotIn("revenue", json.dumps(body))


class AssistantMonthTests(TestCase):
    def setUp(self):
        self.today = services.today()
        self.assistant = make_assistant(shift_start=time(15, 0))

    def test_days_hours_average_and_lateness(self):
        month = self.today.strftime("%Y-%m")
        first, _last = services.month_bounds(month)
        for offset, (hour, minute, out_hour, out_minute) in enumerate(
            [(15, 0, 18, 0), (15, 5, 18, 0), (15, 40, 19, 0)]
        ):
            day = first + timedelta(days=offset)
            shift = AssistantShift.objects.create(
                assistant=self.assistant,
                work_date=day,
                checked_in_at=at(day, hour, minute),
                checked_out_at=at(day, out_hour, out_minute),
            )
            self.assertEqual(shift.minutes(), (out_hour * 60 + out_minute) - (hour * 60 + minute))
        stats = services.assistant_month_stats(self.assistant, month)
        self.assertEqual(stats["days"], 3)
        self.assertEqual(stats["hours"], 9.3)
        self.assertEqual(stats["avg_hours"], 3.1)
        self.assertEqual(stats["avg_in"], "15:15")
        # 15:00 and 15:05 are inside the ten-minute grace; 15:40 is 30 late.
        self.assertEqual(stats["late_days"], 1)
        self.assertEqual(stats["late_avg"], 30)

    def test_no_start_time_means_no_lateness_figure(self):
        plain = make_assistant(username="plain")
        day = services.today()
        AssistantShift.objects.create(
            assistant=plain,
            work_date=day,
            checked_in_at=at(day, 22, 0),
            checked_out_at=at(day, 23, 0),
        )
        stats = services.assistant_month_stats(plain)
        self.assertEqual(stats["late_days"], 0)
        self.assertEqual(stats["shift_start"], "")

    def test_the_notice_is_sent_once_after_the_month_ends(self):
        last_month = (services.month_bounds(services.month_key())[0] - timedelta(days=3)).strftime("%Y-%m")
        first, _last = services.month_bounds(last_month)
        AssistantShift.objects.create(
            assistant=self.assistant,
            work_date=first,
            checked_in_at=at(first, 15, 0),
            checked_out_at=at(first, 18, 0),
        )
        created = services.ensure_assistant_month_notices()
        self.assertEqual(len(created), 1)
        notice = created[0]
        self.assertEqual(notice.kind, Notice.KIND_ASSISTANT_MONTH)
        self.assertIn("مساعد السنتر", notice.title)
        self.assertIn("1 يوم حضور", notice.body)
        self.assertIn("3 ساعة", notice.body)
        # a second visit does not announce it again
        self.assertEqual(services.ensure_assistant_month_notices(), [])
        self.assertEqual(AssistantMonthNotice.objects.count(), 1)

    def test_the_current_month_is_not_announced(self):
        day = services.today()
        AssistantShift.objects.create(
            assistant=self.assistant,
            work_date=day,
            checked_in_at=at(day, 15, 0),
            checked_out_at=at(day, 18, 0),
        )
        self.assertEqual(services.ensure_assistant_month_notices(), [])
        self.assertEqual(Notice.objects.count(), 0)

    def test_a_month_with_no_attendance_sends_nothing(self):
        self.assertEqual(services.ensure_assistant_month_notices(), [])
        self.assertEqual(Notice.objects.count(), 0)

    def test_an_open_day_is_counted_as_missing_not_as_hours(self):
        day = services.today()
        AssistantShift.objects.create(
            assistant=self.assistant, work_date=day, checked_in_at=at(day, 15, 0)
        )
        stats = services.assistant_month_stats(self.assistant)
        self.assertEqual(stats["missing"], 1)
        self.assertEqual(stats["hours"], 0)
        self.assertIn("من غير انصراف", services.assistant_month_body(self.assistant))


class AssistantAttendancePagesTests(ManagerApiBase):
    def test_the_manager_opens_the_page_and_the_assistant_is_refused(self):
        assistant = make_assistant()
        day = services.today()
        AssistantShift.objects.create(
            assistant=assistant,
            work_date=day,
            checked_in_at=at(day, 15, 0),
            checked_out_at=at(day, 18, 30),
        )
        client = self.client
        client.force_login(self.manager)
        response = client.get(reverse("assistants"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "مساعد السنتر")
        self.assertContains(response, "3.5")
        response = client.get(reverse("assistants") + "?assistant=%d" % assistant.pk)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "15:00")
        self.assertContains(response, "18:30")

        client.logout()
        client.force_login(assistant.user)
        self.assertEqual(client.get(reverse("assistants")).status_code, 403)

    def test_the_manager_sends_one_month_by_hand(self):
        assistant = make_assistant()
        day = services.today()
        AssistantShift.objects.create(
            assistant=assistant,
            work_date=day,
            checked_in_at=at(day, 15, 0),
            checked_out_at=at(day, 18, 0),
        )
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("assistant_notice"),
            {"assistant_id": assistant.pk, "month": services.month_key()},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Notice.objects.filter(kind=Notice.KIND_ASSISTANT_MONTH).count(), 1)
        # pressing it again does not duplicate the month
        self.client.post(
            reverse("assistant_notice"),
            {"assistant_id": assistant.pk, "month": services.month_key()},
        )
        self.assertEqual(Notice.objects.filter(kind=Notice.KIND_ASSISTANT_MONTH).count(), 1)

    def test_the_manager_sets_the_start_time_from_the_page(self):
        assistant = make_assistant()
        self.assertIsNone(assistant.shift_start)
        day = services.today()
        AssistantShift.objects.create(
            assistant=assistant,
            work_date=day,
            checked_in_at=at(day, 16, 30),
            checked_out_at=at(day, 19, 0),
        )
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("assistant_shift_start"),
            {"assistant_id": assistant.pk, "shift_start": "15:00", "month": services.month_key()},
        )
        self.assertEqual(response.status_code, 302)
        assistant.refresh_from_db()
        self.assertEqual(assistant.shift_start.strftime("%H:%M"), "15:00")
        stats = services.assistant_month_stats(assistant)
        self.assertEqual(stats["late_days"], 1)
        self.assertEqual(stats["late_avg"], 80)

    def test_the_notice_reaches_the_app_feed(self):
        assistant = make_assistant()
        last_month = (services.month_bounds(services.month_key())[0] - timedelta(days=3)).strftime("%Y-%m")
        first, _last = services.month_bounds(last_month)
        AssistantShift.objects.create(
            assistant=assistant,
            work_date=first,
            checked_in_at=at(first, 15, 0),
            checked_out_at=at(first, 18, 0),
        )
        response = self.get("/api/manage/notices/", token=self.token())
        self.assertEqual(response.status_code, 200, response.content)
        items = response.json()["items"]
        kinds = [item["kind"] for item in items]
        self.assertIn(Notice.KIND_CODES[Notice.KIND_ASSISTANT_MONTH], kinds)
