"""The screens stay fast when the center grows.

The rules this file protects:

* the students list shows one page at a time, says how many matched, and asks
  the database the same number of questions whatever the size of the page;
* the dashboard numbers are kept until something changes, and a write drops
  what was kept so a screen never shows a number that is out of date;
* the words of the calendar are read once and kept in process, and a rename
  still shows up;
* the unpaid number on the dashboard is the same answer as the unpaid list.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext

from center import services
from center.models.center import Center
from center.models.reference import Reference
from center.services import cache
from center.services import refs
from groupe.models.group import Group
from payment.models.subscription import Subscription
from student.models.enrollment import Enrollment
from student.models.student import Student

User = get_user_model()


def make_center():
    center = Center.get()
    center.name = "سنتر السرعة"
    center.currency = "ج.م"
    center.save()
    for index, label in enumerate(
        ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"]
    ):
        Reference.objects.get_or_create(
            kind=Reference.KIND_WEEKDAY,
            key=str(index),
            defaults={"label": label, "sort": index},
        )
    for index, label in enumerate(
        ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
         "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    ):
        Reference.objects.get_or_create(
            kind=Reference.KIND_MONTH,
            key=f"{index + 1:02d}",
            defaults={"label": label, "sort": index},
        )


def make_group(name, code, fee="400", per=8):
    return Group.objects.create(
        name=name,
        code=code,
        monthly_fee=Decimal(fee),
        sessions_per_month=per,
        school_stage="secondary",
        school_grade="1",
    )


def make_students(group, count, start=1):
    return [
        Student.objects.create(
            name=f"طالب {number:03d}",
            code=str(6000 + number),
            group=group,
        )
        for number in range(start, start + count)
    ]


class PagedListTests(TestCase):
    def setUp(self):
        make_center()
        self.group = make_group("رياضيات", "M1")
        self.students = make_students(self.group, 60)
        User.objects.create_user(
            username="manager", password="manager-pass", first_name="خالد", is_staff=True
        )
        self.client.login(username="manager", password="manager-pass")

    def page(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return response.context

    def test_the_list_shows_one_page_and_says_how_many_matched(self):
        context = self.page("/manage/students/")
        self.assertEqual(len(context["rows"]), 50)
        self.assertEqual(context["matched"], 60)
        self.assertEqual(context["pages"], 2)
        self.assertEqual(context["page"], 1)

    def test_the_second_page_holds_the_rest_and_no_one_twice(self):
        first = self.page("/manage/students/")["rows"]
        second = self.page("/manage/students/?page=2")["rows"]
        self.assertEqual(len(second), 10)
        seen = [row["student"].pk for row in first] + [row["student"].pk for row in second]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(set(seen), {student.pk for student in self.students})

    def test_a_page_past_the_end_lands_on_the_last_page(self):
        context = self.page("/manage/students/?page=99")
        self.assertEqual(context["page"], 2)
        self.assertEqual(len(context["rows"]), 10)

    def test_a_search_still_pages(self):
        context = self.page("/manage/students/?q=طالب 007")
        self.assertEqual(context["matched"], 1)
        self.assertEqual(context["rows"][0]["student"].code, "6007")

    def test_the_page_asks_the_same_questions_however_many_students_are_behind_it(self):
        with CaptureQueriesContext(connection) as small:
            self.client.get("/manage/students/")
        make_students(self.group, 40, start=100)
        with CaptureQueriesContext(connection) as large:
            self.client.get("/manage/students/")
        self.assertEqual(len(small.captured_queries), len(large.captured_queries))

    def test_a_row_shows_whether_each_subject_is_paid(self):
        english = make_group("إنجليزي", "E1", "350")
        student = self.students[0]
        Enrollment.objects.get_or_create(student=student, group=english)
        Subscription.objects.create(student=student, group=self.group, month=services.month_key())
        context = self.page("/manage/students/?q=طالب 001")
        row = context["rows"][0]
        self.assertEqual(row["paid_total"], 2)
        self.assertEqual(row["paid_count"], 1)
        self.assertFalse(row["paid"])


class DashboardNumbersTests(TransactionTestCase):
    def setUp(self):
        cache.forget()
        make_center()
        self.group = make_group("رياضيات", "M1")
        make_students(self.group, 3)

    def test_a_number_is_read_once_and_kept(self):
        first = services.dashboard_counts()
        with self.assertNumQueries(0):
            again = services.dashboard_counts()
        self.assertEqual(first, again)
        self.assertEqual(again["students"], 3)

    def test_a_write_drops_what_was_kept(self):
        services.dashboard_counts()
        make_students(self.group, 1, start=50)
        self.assertEqual(services.dashboard_counts()["students"], 4)

    def test_the_dashboard_page_does_not_count_the_center_on_every_render(self):
        User.objects.create_user(
            username="manager", password="manager-pass", first_name="خالد", is_staff=True
        )
        self.client.login(username="manager", password="manager-pass")
        self.client.get("/manage/")
        with CaptureQueriesContext(connection) as counted:
            self.client.get("/manage/")
        # the purge of old notices may count what it deletes; the four numbers
        # the dashboard shows must not be counted again
        counted_tables = ("student_student", "groupe_group", "attendance_attendance",
                          "student_enrollment")
        counting = [
            row["sql"]
            for row in counted.captured_queries
            if "COUNT(" in row["sql"].upper()
            and any(table in row["sql"] for table in counted_tables)
        ]
        self.assertEqual(counting, [])


class CalendarWordsTests(TransactionTestCase):
    def setUp(self):
        cache.forget()
        make_center()

    def test_the_words_of_one_kind_are_read_once(self):
        first = refs.labels(Reference.KIND_WEEKDAY)
        with self.assertNumQueries(0):
            again = refs.labels(Reference.KIND_WEEKDAY)
        self.assertEqual(first, again)
        self.assertEqual(again["0"], "الأحد")

    def test_a_renamed_day_shows_up_at_once(self):
        self.assertEqual(services.weekday_label(0), "الأحد")
        row = Reference.objects.get(kind=Reference.KIND_WEEKDAY, key="0")
        row.label = "الأحد الجديد"
        row.save()
        self.assertEqual(services.weekday_label(0), "الأحد الجديد")

    def test_a_month_name_is_not_a_query_per_row(self):
        key = services.month_key()
        services.month_label(key)
        with self.assertNumQueries(0):
            for _ in range(30):
                services.month_label(key)


class UnpaidNumberTests(TestCase):
    def setUp(self):
        make_center()
        self.maths = make_group("رياضيات", "M1")
        self.english = make_group("إنجليزي", "E1", "350")
        self.ali = Student.objects.create(name="علي", code="1001", group=self.maths)
        self.mona = Student.objects.create(name="منى", code="1002", group=self.maths)
        Enrollment.objects.get_or_create(student=self.mona, group=self.english)

    def test_the_number_is_the_length_of_the_list(self):
        key = services.month_key()
        self.assertEqual(services.unpaid_count(key), len(services.unpaid_rows(key)))
        self.assertEqual(services.unpaid_count(key), 3)

    def test_paying_one_subject_leaves_the_other_unpaid(self):
        key = services.month_key()
        Subscription.objects.create(student=self.mona, group=self.english, month=key)
        self.assertEqual(services.unpaid_count(key), 2)
        self.assertEqual(services.unpaid_count(key), len(services.unpaid_rows(key)))
