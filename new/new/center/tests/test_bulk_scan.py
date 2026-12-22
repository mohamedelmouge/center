"""Bulk attendance: several cards in one pass.

The manager scans the cards of a group one after another. Every card is
answered on its own - recorded, already there, not enrolled, or unknown - and a
card repeated inside the same pass is not recorded twice.
"""
from decimal import Decimal

from django.test import TestCase

from center import services
from attendance.models.attendance import Attendance
from center.models.center import Center
from groupe.models.group import Group
from center.models.reference import Reference
from groupe.models.schedule import Schedule
from student.models.student import Student
from center.tests.helpers import MANAGER_PASSWORD, make_manager


class BulkScanTests(TestCase):
    def setUp(self):
        Center.objects.create(name="سنتر", owner="خالد")
        self.stage = None
        self.group = Group.objects.create(name="رياضيات أولى", code="B1",
                                          sessions_per_month=8, session_price=Decimal("60"),
                                          monthly_fee=Decimal("400"))
        self.other = Group.objects.create(name="إنجليزي تالتة", code="B2",
                                          sessions_per_month=8, session_price=Decimal("50"),
                                          monthly_fee=Decimal("350"))
        weekday = Reference.objects.get(kind=Reference.KIND_WEEKDAY,
                                        key=str(services.js_weekday(services.today())))
        Schedule.objects.create(group=self.group, weekday=weekday, time="16:00")
        self.a = Student.objects.create(name="أحمد", code="2001", group=self.group,
                                        pay_type=Student.PAY_MONTH, monthly_fee=Decimal("400"))
        self.b = Student.objects.create(name="منى", code="2002", group=self.group,
                                        pay_type=Student.PAY_SESSION, session_price=Decimal("60"))
        for student in (self.a, self.b):
            # the model enrolls a student in his main group on save; this is
            # the same row, kept here so the test says what it needs.
            student.enrollments.get_or_create(group=self.group)

    def test_every_card_gets_its_own_answer(self):
        answer = services.scan_many(["2001#B1", "2002#B1", "9999", "2001#B2"])
        self.assertEqual(answer["count"], 4)
        self.assertEqual(answer["ok"], 2)
        statuses = [row["status"] for row in answer["results"]]
        self.assertEqual(statuses, ["ok", "ok", "unknown", "not_enrolled"])
        self.assertEqual(Attendance.objects.filter(date=services.today()).count(), 2)

    def test_the_same_card_twice_in_one_pass_is_not_recorded_twice(self):
        answer = services.scan_many(["2001#B1", "2001#B1"])
        self.assertEqual([row["status"] for row in answer["results"]], ["ok", "already"])
        self.assertEqual(Attendance.objects.filter(student=self.a).count(), 1)

    def test_a_session_payer_pays_once_per_card(self):
        services.scan_many(["2002#B1"])
        record = Attendance.objects.get(student=self.b)
        self.assertEqual(record.collected, Decimal("60.00"))

    def test_the_manager_page_records_a_whole_list(self):
        manager = make_manager()
        self.client.login(username=manager.username, password=MANAGER_PASSWORD)
        response = self.client.post(
            "/manage/attendance/bulk/", {"codes": "2001#B1 2002#B1 9999"}, follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Attendance.objects.filter(date=services.today()).count(), 2)
        self.assertContains(response, "كود غير موجود")

    def test_the_api_answers_each_card(self):
        manager = make_manager()
        login = self.client.post("/api/manage/login/",
                                 data={"username": manager.username, "password": MANAGER_PASSWORD},
                                 content_type="application/json")
        token = login.json()["token"]
        response = self.client.post(
            "/api/manage/attendance/scan-bulk/",
            data={"codes": ["2001#B1", "9999"]},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["ok"], 1)
        self.assertEqual(body["skipped"], 1)
        self.assertEqual(body["results"][0]["student"], "أحمد")
        self.assertEqual(body["results"][1]["status"], "unknown")


class ScheduleRuleTests(TestCase):
    """The group's own settings carry the number of weekly lessons and their days."""

    def setUp(self):
        Center.objects.create(name="سنتر")
        self.days = list(Reference.objects.filter(kind=Reference.KIND_WEEKDAY).order_by("sort")[:3])

    def post(self, rows):
        data = {
            "name": "مجموعة", "sessions_per_month": 8, "session_price": "60", "monthly_fee": "400",
            "school_stage": "secondary", "school_grade": "1",
            "schedule-TOTAL_FORMS": "7", "schedule-INITIAL_FORMS": "0",
            "schedule-MIN_NUM_FORMS": "0", "schedule-MAX_NUM_FORMS": "7",
        }
        for index in range(7):
            if index < len(rows):
                data[f"schedule-{index}-weekday"] = rows[index][0]
                data[f"schedule-{index}-time"] = rows[index][1]
            else:
                data[f"schedule-{index}-weekday"] = ""
                data[f"schedule-{index}-time"] = ""
        return self.client.post("/manage/groups/new/", data, follow=True)

    def test_the_same_day_twice_is_refused(self):
        manager = make_manager()
        self.client.login(username=manager.username, password=MANAGER_PASSWORD)
        response = self.post([(self.days[0].pk, "16:00"), (self.days[0].pk, "18:00")])
        self.assertContains(response, "متكرر")
        self.assertEqual(Group.objects.count(), 0)

    def test_a_group_can_have_three_lessons_a_week(self):
        manager = make_manager()
        self.client.login(username=manager.username, password=MANAGER_PASSWORD)
        response = self.post([(self.days[0].pk, "16:00"), (self.days[1].pk, "18:00"),
                              (self.days[2].pk, "20:00")])
        self.assertEqual(response.status_code, 200)
        group = Group.objects.get(name="مجموعة")
        self.assertEqual(len(group.schedule_rows()), 3)
        self.assertEqual([row.weekday for row in group.schedule_rows()], self.days)

    def test_a_lesson_needs_both_a_day_and_a_time(self):
        manager = make_manager()
        self.client.login(username=manager.username, password=MANAGER_PASSWORD)
        response = self.post([(self.days[0].pk, "")])
        self.assertContains(response, "محتاجة يوم وميعاد")
        self.assertEqual(Group.objects.count(), 0)

    def test_a_group_with_no_lessons_is_refused(self):
        manager = make_manager()
        self.client.login(username=manager.username, password=MANAGER_PASSWORD)
        response = self.post([])
        self.assertContains(response, "حصة واحدة على الأقل")
        self.assertEqual(Group.objects.count(), 0)


class SubscriptionPriceTests(TestCase):
    """The subject's monthly price in its settings is what collection uses."""

    def setUp(self):
        Center.objects.create(name="سنتر")
        self.group = Group.objects.create(name="رياضيات", code="P1", monthly_fee=Decimal("400"),
                                          sessions_per_month=8)
        self.plain = Student.objects.create(name="طالب", code="3001", group=self.group,
                                            pay_type=Student.PAY_MONTH)
        self.own = Student.objects.create(name="طالب تاني", code="3002", group=self.group,
                                          pay_type=Student.PAY_MONTH, monthly_fee=Decimal("350"))

    def test_the_subject_price_is_the_default(self):
        subscription, _payment = services.collect_month(self.plain)
        self.assertEqual(subscription.amount, Decimal("400.00"))

    def test_a_student_with_his_own_amount_keeps_it(self):
        subscription, _payment = services.collect_month(self.own)
        self.assertEqual(subscription.amount, Decimal("350.00"))

    def test_collecting_twice_is_one_row_not_two_months(self):
        services.collect_month(self.plain)
        services.collect_month(self.plain)
        self.assertEqual(self.plain.subscriptions.count(), 1)
