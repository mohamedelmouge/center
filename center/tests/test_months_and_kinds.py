"""A month is a number in the database, and a kind is a number with its word.

The rules this file protects:

* a month is stored as one number (202612 for December 2026) and still read
  back as the key the whole app speaks, so filters and exports keep working;
* the month's name comes from the calendar rows the center edits;
* a notice's kind and a phone's sync outcome are numbers, their words come from
  center/labels.json, and the app still receives the code it always received.
"""
from decimal import Decimal

from django.db import connection
from django.test import TestCase

from attendance.models.syncmark import SyncMark
from attendance.services import sync_marks
from center import services
from center.models.center import Center
from center.models.notice import Notice
from center.models.reference import Reference
from groupe.models.group import Group
from payment.models.subscription import Subscription
from student.models.student import Student


def make_center():
    center = Center.get()
    center.name = "سنتر الشهور"
    center.currency = "ج.م"
    center.save()
    for index, label in enumerate(
        ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
         "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    ):
        Reference.objects.get_or_create(
            kind=Reference.KIND_MONTH,
            key=f"{index + 1:02d}",
            defaults={"label": label, "sort": index},
        )


class MonthNumberTests(TestCase):
    def setUp(self):
        make_center()
        self.group = Group.objects.create(
            name="رياضيات", code="M1", monthly_fee=Decimal("400")
        )
        self.student = Student.objects.create(name="علي", code="1001", group=self.group)

    def stored(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT month FROM payment_subscription")
            return cursor.fetchone()[0]

    def test_the_database_holds_a_number(self):
        Subscription.objects.create(student=self.student, group=self.group, month="2026-12")
        self.assertEqual(self.stored(), 202612)

    def test_the_app_still_reads_the_key_it_always_read(self):
        Subscription.objects.create(student=self.student, group=self.group, month="2026-12")
        self.assertEqual(Subscription.objects.get().month, "2026-12")

    def test_a_filter_by_key_still_finds_the_row(self):
        Subscription.objects.create(student=self.student, group=self.group, month="2026-12")
        Subscription.objects.create(student=self.student, group=self.group, month="2026-11")
        self.assertEqual(Subscription.objects.filter(month="2026-12").count(), 1)

    def test_the_newest_month_comes_first(self):
        Subscription.objects.create(student=self.student, group=self.group, month="2026-09")
        Subscription.objects.create(student=self.student, group=self.group, month="2026-12")
        months = list(Subscription.objects.order_by("-month").values_list("month", flat=True))
        self.assertEqual(months, ["2026-12", "2026-09"])

    def test_the_month_name_is_the_one_the_center_edited(self):
        Subscription.objects.create(student=self.student, group=self.group, month="2026-12")
        self.assertEqual(services.month_label(Subscription.objects.get().month), "ديسمبر 2026")

    def test_paying_this_month_still_answers_yes(self):
        key = services.month_key()
        Subscription.objects.create(student=self.student, group=self.group, month=key)
        self.assertTrue(services.month_paid(self.student, key, self.group))


class KindNumberTests(TestCase):
    def setUp(self):
        make_center()

    def test_a_notice_kind_is_a_number_with_its_word(self):
        row = Notice.objects.create(kind="sync", title="رسالة")
        self.assertEqual(row.kind, Notice.KIND_SYNC)
        self.assertEqual(row.kind_code, "sync")
        self.assertEqual(row.kind_label, "مزامنة")

    def test_every_kind_has_a_word(self):
        for number, code in Notice.KIND_CODES.items():
            self.assertTrue(Notice.KIND_CODES[number])
            self.assertTrue(Notice.KIND_CHOICES[number - 1][1])
            self.assertEqual(Notice.KIND_NUMBERS[code], number)

    def test_a_sync_outcome_is_a_number_and_the_app_gets_the_code(self):
        row = SyncMark.objects.create(client_id="c1", outcome="synced")
        self.assertEqual(row.outcome, SyncMark.OUTCOME_SYNCED)
        self.assertEqual(row.outcome_code, "synced")
        self.assertEqual(row.outcome_label, "مسجّل")

    def test_a_rejected_mark_answers_with_the_word_the_phone_knows(self):
        results = sync_marks([{"client_id": ""}])
        self.assertEqual(results[0]["outcome"], "rejected")
