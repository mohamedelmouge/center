"""A category is a row the center owns, and the classes screen reads in one pass.

The rules this file protects:

* he adds a category from the money screen and renames it there, and every
  expense that used it shows the new word at once;
* the same name on the other side of the ledger is a different category, so an
  expense category never shows up in the revenue list;
* an expense or revenue that arrives with a word instead of a row still lands
  (a client built before the table existed);
* a category he deletes takes nothing with it: the money stays, the label goes;
* the classes screen asks the same small number of questions however many
  classes there are.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from center import services
from center.models.center import Center
from center.models.reference import Reference
from groupe.models.group import Group
from money.models.category import Category
from money.models.expense import Expense
from money.models.revenue import Revenue
from student.models.enrollment import Enrollment
from student.models.student import Student

User = get_user_model()


def make_center():
    center = Center.get()
    center.name = "سنتر التصنيفات"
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


class MoneyBase(TestCase):
    def setUp(self):
        make_center()
        User.objects.create_user(
            username="manager", password="manager-pass", first_name="خالد", is_staff=True
        )
        self.client.login(username="manager", password="manager-pass")

    def add_category(self, name, kind="expense"):
        return self.client.post(
            reverse("category_save"), {"name": name, "kind": kind}, follow=True
        )


class CategoryScreenTests(MoneyBase):
    def test_he_adds_a_category_from_the_screen(self):
        self.add_category("إيجار")
        row = Category.objects.get(name="إيجار")
        self.assertEqual(row.kind, Category.KIND_EXPENSE)
        self.assertEqual(row.kind_label, "مصروف")

    def test_a_revenue_category_is_its_own_row(self):
        self.add_category("مذكرات", kind="revenue")
        self.assertTrue(
            Category.objects.filter(name="مذكرات", kind=Category.KIND_REVENUE).exists()
        )
        self.assertFalse(
            Category.objects.filter(name="مذكرات", kind=Category.KIND_EXPENSE).exists()
        )

    def test_the_same_name_twice_is_not_a_second_row(self):
        self.add_category("إيجار")
        self.add_category("إيجار")
        self.assertEqual(Category.objects.filter(name="إيجار").count(), 1)

    def test_he_renames_it_and_the_expense_shows_the_new_word(self):
        self.add_category("إيجار")
        rent = Category.objects.get(name="إيجار")
        expense = Expense.objects.create(
            date=services.today(), title="إيجار القاعة", amount=Decimal("1200"), category=rent
        )
        self.client.post(
            reverse("category_save"),
            {"name": "إيجار المكان", "kind": "expense", "category_id": rent.pk},
            follow=True,
        )
        expense.refresh_from_db()
        self.assertEqual(expense.category.name, "إيجار المكان")
        response = self.client.get(reverse("money"))
        self.assertContains(response, "إيجار المكان")

    def test_a_rename_onto_a_name_he_already_has_is_refused(self):
        self.add_category("إيجار")
        self.add_category("فواتير")
        bills = Category.objects.get(name="فواتير")
        self.client.post(
            reverse("category_save"),
            {"name": "إيجار", "kind": "expense", "category_id": bills.pk},
            follow=True,
        )
        bills.refresh_from_db()
        self.assertEqual(bills.name, "فواتير")

    def test_deleting_a_category_keeps_the_money(self):
        self.add_category("إيجار")
        rent = Category.objects.get(name="إيجار")
        Expense.objects.create(
            date=services.today(), title="إيجار القاعة", amount=Decimal("1200"), category=rent
        )
        self.client.post(reverse("category_delete", args=[rent.pk]), follow=True)
        self.assertEqual(Expense.objects.count(), 1)
        self.assertIsNone(Expense.objects.first().category_id)

    def test_the_money_screen_lists_both_sides(self):
        self.add_category("إيجار")
        self.add_category("مذكرات", kind="revenue")
        response = self.client.get(reverse("money"))
        self.assertContains(response, "إيجار")
        self.assertContains(response, "مذكرات")


class CategoryWordTests(MoneyBase):
    def test_an_expense_that_names_its_category_still_lands(self):
        self.client.post(
            reverse("expense_add"),
            {"date": services.today().isoformat(), "title": "إيجار", "amount": "1200",
             "category": "إيجار"},
            follow=True,
        )
        expense = Expense.objects.get()
        self.assertEqual(expense.category.name, "إيجار")
        self.assertEqual(expense.category.kind, Category.KIND_EXPENSE)

    def test_the_export_hands_out_the_word_not_the_row(self):
        self.add_category("إيجار")
        Expense.objects.create(
            date=services.today(), title="إيجار القاعة", amount=Decimal("1200"),
            category=Category.objects.get(name="إيجار"),
        )
        payload = self.client.get(reverse("backup"))
        self.assertEqual(payload.status_code, 200)
        self.assertIn("إيجار", payload.content.decode("utf-8"))


class ClassesScreenTests(TestCase):
    def setUp(self):
        make_center()
        User.objects.create_user(
            username="manager", password="manager-pass", first_name="خالد", is_staff=True
        )
        self.client.login(username="manager", password="manager-pass")
        for number in range(12):
            group = Group.objects.create(
                name="رياضيات", code=f"G{number}", sessions_per_month=8,
                monthly_fee=Decimal("400"), school_stage="secondary", school_grade="1",
            )
            student = Student.objects.create(
                name=f"طالب {number:02d}", code=str(7000 + number), group=group
            )
            Enrollment.objects.get_or_create(student=student, group=group)

    def test_the_screen_shows_every_class(self):
        response = self.client.get(reverse("groups"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["rows"]), 12)
        self.assertEqual(response.context["rows"][0]["students"], 1)

    def test_the_questions_do_not_grow_with_the_classes(self):
        with CaptureQueriesContext(connection) as small:
            self.client.get(reverse("groups"))
        for number in range(12, 24):
            Group.objects.create(
                name="فيزياء", code=f"P{number}", sessions_per_month=8,
                monthly_fee=Decimal("500"), school_stage="secondary", school_grade="1",
            )
        with CaptureQueriesContext(connection) as large:
            self.client.get(reverse("groups"))
        self.assertEqual(len(small.captured_queries), len(large.captured_queries))
