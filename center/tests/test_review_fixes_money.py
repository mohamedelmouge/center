"""The money findings from the outside review, each with the case it named.

1. Two counters collecting the same month at the same instant could both write
   a payment; only the database can decide that race.
2. A student with no subject could collect the same month twice as two rows,
   because a unique constraint over a nullable column does not stop repeats.
3. A figure below the subject's price still marked the month paid, with no
   part-paid state and no balance to chase.
4. The web forms never checked the figure on the server; a posted -10 was saved.
5. A two-subject student's lessons in one subject were taken off the other
   subject's allowance.
6. His own screen said «مدفوع» as soon as any one subject was paid.
7. The manual payment form could record a monthly subscription and leave no
   subscription behind it, so the student stayed on the unpaid list.
"""
import json
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase

from center import services
from center.tests.test_manager_api import ManagerApiBase
from groupe.models.group import Group
from money.forms import ExpenseForm, RevenueForm
from payment import services as payment_services
from payment.forms import PaymentForm
from payment.models.payment import Payment
from payment.models.subscription import Subscription
from student.models.enrollment import Enrollment
from student.models.student import Student

User = get_user_model()


class OnePaymentUnderARaceTests(ManagerApiBase):
    """1 and 2. The database, not the read before it, decides who writes."""

    def setUp(self):
        super().setUp()
        self.key = services.month_key()

    def test_the_database_refuses_a_second_payment_for_one_month(self):
        subscription, payment = services.collect_month(self.student_month, key=self.key)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Payment.objects.create(
                    student=self.student_month,
                    date=services.today(),
                    amount=Decimal("480"),
                    kind=Payment.KIND_MONTH,
                    subscription=subscription,
                )
        self.assertEqual(Payment.objects.filter(subscription=subscription).count(), 1)

    def test_the_database_refuses_a_second_month_with_no_subject(self):
        student = Student.objects.create(code="1900", name="من غير فصل", group=None)
        first, _payment = services.collect_month(student, key=self.key)
        self.assertIsNone(first.group_id)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Subscription.objects.create(
                    student=student, group=None, month=services.month_key(self.key), amount=Decimal("0")
                )
        self.assertEqual(Subscription.objects.filter(student=student).count(), 1)

    def test_a_payment_written_by_the_other_counter_is_corrected_not_doubled(self):
        # the other counter won the race between our read and our write: the
        # read comes back empty, the insert is refused, and the row that was
        # already there is the row we then correct
        student = self.student_session
        subscription, _winner = services.collect_month(student, key=self.key)
        real_filter = Payment.objects.filter
        calls = {"n": 0}

        def filter_without_the_winners_row(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                return real_filter(pk__in=[])
            return real_filter(*args, **kwargs)

        with mock.patch.object(Payment.objects, "filter", side_effect=filter_without_the_winners_row):
            again, payment = services.collect_month(student, key=self.key, amount=Decimal("500"))
        self.assertEqual(again.pk, subscription.pk)
        self.assertEqual(Payment.objects.filter(student=student).count(), 1)
        self.assertEqual(payment.amount, Decimal("500.00"))

    def test_a_subscription_written_by_the_other_counter_is_used(self):
        student = self.student_session
        Subscription.objects.create(
            student=student, group=student.group, month=services.month_key(self.key), amount=Decimal("480")
        )
        with mock.patch(
            "payment.services.Subscription.objects.get_or_create",
            side_effect=IntegrityError("written by the other counter"),
        ):
            subscription, payment = services.collect_month(student, key=self.key)
        self.assertEqual(Subscription.objects.filter(student=student).count(), 1)
        self.assertEqual(Payment.objects.filter(subscription=subscription).count(), 1)


class PriceFloorTests(ManagerApiBase):
    """3. A month marked paid carries the subject's price."""

    def test_a_smaller_figure_is_refused_and_writes_nothing(self):
        with self.assertRaises(ValueError) as caught:
            services.collect_month(self.student_session, amount=Decimal("100"))
        self.assertIn("أقل من الاشتراك", str(caught.exception))
        self.assertFalse(Payment.objects.filter(student=self.student_session).exists())
        self.assertFalse(Subscription.objects.filter(student=self.student_session).exists())

    def test_the_price_itself_is_accepted(self):
        subscription, payment = services.collect_month(self.student_session)
        self.assertEqual(payment.amount, Decimal("480.00"))
        self.assertEqual(subscription.amount, Decimal("480.00"))

    def test_more_than_the_price_is_accepted_and_recorded_as_taken(self):
        _subscription, payment = services.collect_month(self.student_session, amount=Decimal("500"))
        self.assertEqual(payment.amount, Decimal("500.00"))

    def test_the_screen_that_records_money_already_taken_may_take_less(self):
        # the manual payment screen records what is in the drawer, so it is not
        # claiming the price; the month is still settled, at what was taken
        _subscription, payment = services.collect_month(
            self.student_session, amount=Decimal("300"), allow_less=True
        )
        self.assertEqual(payment.amount, Decimal("300.00"))

    def test_the_web_collect_screen_refuses_a_smaller_figure(self):
        client = Client()
        client.force_login(self.manager)
        response = client.post(
            "/manage/payments/collect/",
            {"student_id": self.student_session.pk, "amount": "-10", "month": services.month_key()},
            follow=True,
        )
        self.assertContains(response, "مينفعش يكون أقل من صفر")
        self.assertFalse(Payment.objects.filter(student=self.student_session).exists())

    def test_the_web_collect_screen_refuses_a_figure_below_the_price(self):
        client = Client()
        client.force_login(self.manager)
        response = client.post(
            "/manage/payments/collect/",
            {"student_id": self.student_session.pk, "amount": "100", "month": services.month_key()},
            follow=True,
        )
        self.assertContains(response, "أقل من الاشتراك")
        self.assertFalse(Payment.objects.filter(student=self.student_session).exists())


class FormAmountTests(ManagerApiBase):
    """4. The server checks the figure; min=0 in the browser is only a hint."""

    def test_a_negative_payment_is_refused(self):
        form = PaymentForm(data={"student": self.student_month.pk, "kind": 1, "amount": "-10"})
        self.assertFalse(form.is_valid())
        self.assertIn("amount", form.errors)

    def test_a_zero_payment_is_refused(self):
        form = PaymentForm(data={"student": self.student_month.pk, "kind": 1, "amount": "0"})
        self.assertFalse(form.is_valid())
        self.assertIn("amount", form.errors)

    def test_a_negative_expense_is_refused(self):
        form = ExpenseForm(data={"title": "كهرباء", "amount": "-10"})
        self.assertFalse(form.is_valid())
        self.assertIn("amount", form.errors)

    def test_a_negative_revenue_is_refused(self):
        form = RevenueForm(data={"title": "تبرع", "amount": "-10"})
        self.assertFalse(form.is_valid())
        self.assertIn("amount", form.errors)

    def test_a_negative_payment_through_the_web_writes_nothing(self):
        client = Client()
        client.force_login(self.manager)
        before = Payment.objects.count()
        client.post(
            "/manage/payments/add/",
            {"student": self.student_month.pk, "kind": 2, "amount": "-10", "note": ""},
        )
        self.assertEqual(Payment.objects.count(), before)

    def test_a_negative_expense_through_the_web_writes_nothing(self):
        from money.models.expense import Expense

        client = Client()
        client.force_login(self.manager)
        before = Expense.objects.count()
        client.post("/manage/money/expense/add/", {"title": "كهرباء", "amount": "-10"})
        self.assertEqual(Expense.objects.count(), before)


class AttendancePerSubjectTests(ManagerApiBase):
    """5. A subject's allowance is spent by that subject's lessons only."""

    def setUp(self):
        super().setUp()
        self.two = Student.objects.create(code="1910", name="طالب مادتين", group=self.group)
        Enrollment.objects.get_or_create(student=self.two, group=self.other_group, defaults={"active": True})
        from attendance.models.attendance import Attendance

        day = services.today()
        for _ in range(2):
            Attendance.objects.create(student=self.two, group=self.group, date=day)
        for _ in range(3):
            Attendance.objects.create(student=self.two, group=self.other_group, date=day)

    def test_the_app_shows_the_main_subjects_own_remaining(self):
        body = self.get("/api/manage/students/", token=self.token()).json()
        row = next(row for row in body["rows"] if row["id"] == self.two.pk)
        # eight lessons in his main subject, two of them attended - the three in
        # the other subject are not this subject's month
        self.assertEqual(row["per"], 8)
        self.assertEqual(row["attended"], 2)
        self.assertEqual(row["remaining"], 6)

    def test_the_students_page_shows_the_same_number(self):
        client = Client()
        client.force_login(self.manager)
        response = client.get("/manage/students/")
        row = next(row for row in response.context["rows"] if row["student"].pk == self.two.pk)
        self.assertEqual(row["remaining"], 6)

    def test_the_unpaid_row_carries_its_own_subjects_count(self):
        body = self.get("/api/manage/payments/", token=self.token()).json()
        row = next(
            row for row in body["unpaid"] if row["id"] == self.two.pk and row["group_id"] == self.group.pk
        )
        self.assertEqual(row["attended"], 2)
        self.assertEqual(row["remaining"], 6)


class OverallPaidTests(ManagerApiBase):
    """6. «مدفوع» on the student's own screen means every subject is paid."""

    def setUp(self):
        super().setUp()
        self.two = Student.objects.create(code="1920", name="طالب مادتين", group=self.group)
        Enrollment.objects.get_or_create(student=self.two, group=self.other_group, defaults={"active": True})
        self.user = User.objects.create_user(username="two-1920", password="student-pass")
        self.two.user = self.user
        self.two.save(update_fields=["user"])

    def test_one_subject_paid_is_not_the_month_paid(self):
        services.collect_month(self.two, group=self.group)
        summary = services.paid_summary(self.two)
        self.assertFalse(summary["paid"])
        self.assertEqual(summary["paid_count"], 1)
        self.assertEqual(summary["total"], 2)

    def test_the_page_says_unpaid_while_a_subject_is_owed(self):
        services.collect_month(self.two, group=self.group)
        client = Client()
        client.force_login(self.user)
        response = client.get("/student/")
        self.assertContains(response, "غير مدفوع")

    def test_the_page_says_paid_when_every_subject_is_paid(self):
        services.collect_month(self.two, group=self.group)
        services.collect_month(self.two, group=self.other_group)
        client = Client()
        client.force_login(self.user)
        response = client.get("/student/")
        self.assertContains(response, "مدفوع")
        self.assertNotContains(response, "غير مدفوع")

    def test_the_phone_payload_answers_the_same_way(self):
        from api.models import ApiToken

        services.collect_month(self.two, group=self.group)
        row = ApiToken.objects.create(key="two-token", user=self.user)
        response = self.client.get("/api/home/", HTTP_AUTHORIZATION="Bearer %s" % row.key)
        body = response.json()
        self.assertFalse(body["month"]["paid"])
        self.assertEqual(body["month"]["paid_subjects"], 1)
        self.assertEqual(body["month"]["subjects_total"], 2)


class ManualMonthlyPaymentTests(ManagerApiBase):
    """7. A monthly payment leaves the subscription behind it."""

    def test_the_web_form_records_the_month_as_paid(self):
        client = Client()
        client.force_login(self.manager)
        student = self.student_session
        client.post(
            "/manage/payments/add/",
            {"student": student.pk, "kind": Payment.KIND_MONTH, "amount": "480", "note": ""},
        )
        subscription = Subscription.objects.get(student=student)
        self.assertEqual(subscription.group_id, student.group_id)
        self.assertEqual(subscription.month, services.month_key())
        self.assertTrue(services.month_paid(student, group=student.group))
        unpaid = [row["student"].pk for row in services.unpaid_rows()]
        self.assertNotIn(student.pk, unpaid)

    def test_the_phone_form_records_the_month_as_paid(self):
        student = self.student_session
        response = self.post(
            "/api/manage/payments/add/",
            {"student_id": student.pk, "kind": "month", "amount": "480"},
            token=self.token(),
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(Subscription.objects.filter(student=student).exists())
        self.assertTrue(services.month_paid(student, group=student.group))

    def test_an_other_payment_still_leaves_the_month_owed(self):
        client = Client()
        client.force_login(self.manager)
        student = self.student_session
        client.post(
            "/manage/payments/add/",
            {"student": student.pk, "kind": Payment.KIND_OTHER, "amount": "120", "note": "كتاب"},
        )
        self.assertFalse(Subscription.objects.filter(student=student).exists())
        self.assertFalse(services.month_paid(student, group=student.group))
