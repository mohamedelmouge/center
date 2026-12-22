"""The QR card, the day's revenue, and the dates nobody types.

What this file protects:

* a card carries a QR that holds exactly the text the old barcode held, so the
  scanner reads the same code it always did;
* every money row is dated by the server's today, because the date boxes are
  gone from the forms;
* one day's revenue has its own date and its own totals, and the payment screen
  can tell what a scanned card still owes.
"""
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from barcode import qr
from center import services
from center.models.center import Center
from money.models.expense import Expense
from groupe.models.group import Group
from payment.models.payment import Payment
from money.models.revenue import Revenue
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher
from center.tests.helpers import MANAGER_PASSWORD, make_manager
from center.tests.test_manager_api import ManagerApiBase


class QrTests(TestCase):
    def test_a_short_code_makes_the_smallest_symbol(self):
        matrix = qr.qr_matrix("1001")
        self.assertEqual(len(matrix), 21)          # version 1
        self.assertTrue(all(len(row) == 21 for row in matrix))

    def test_the_three_finders_are_where_a_scanner_looks_for_them(self):
        matrix = qr.qr_matrix("1001#G3")
        size = len(matrix)
        for top, left in ((0, 0), (0, size - 7), (size - 7, 0)):
            self.assertTrue(matrix[top][left])
            self.assertTrue(matrix[top + 6][left + 6])
            self.assertFalse(matrix[top + 1][left + 1])

    def test_a_longer_code_grows_the_symbol(self):
        self.assertEqual(len(qr.qr_matrix("x" * 20)), 25)     # version 2
        self.assertEqual(len(qr.qr_matrix("x" * 100)), 41)    # version 6

    def test_the_same_text_always_makes_the_same_symbol(self):
        self.assertEqual(qr.qr_matrix("1001#G3"), qr.qr_matrix("1001#G3"))

    def test_two_codes_are_not_the_same_symbol(self):
        self.assertNotEqual(qr.qr_matrix("1001"), qr.qr_matrix("1002"))

    def test_empty_text_is_refused(self):
        with self.assertRaises(ValueError):
            qr.qr_matrix("")

    def test_too_much_text_is_refused(self):
        with self.assertRaises(ValueError):
            qr.qr_matrix("x" * 200)

    def test_the_svg_is_a_qr_with_a_quiet_zone(self):
        svg = qr.qr_svg("1001")
        self.assertIn('class="qr"', svg)
        self.assertIn("<rect", svg)
        self.assertIn("#ffffff", svg)


class CardAndPortalQrTests(TestCase):
    def setUp(self):
        self.manager = make_manager()
        self.client.force_login(self.manager)
        stage = Stage.objects.create(name="ثالثة")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(name="رياضيات أ", stage=stage, teacher=teacher)
        self.student = Student.objects.create(code="1001", name="علي", group=self.group)

    def test_the_printed_card_carries_a_qr(self):
        body = self.client.get("/manage/cards/?group=%s" % self.group.pk).content.decode()
        self.assertIn('class="qr"', body)
        self.assertIn("1001#%s" % self.group.code, body)

    def test_the_student_card_page_carries_a_qr(self):
        from center.tests.helpers import make_student_account

        make_student_account(self.student)
        client = self.client_class()
        self.assertTrue(client.login(username=self.student.code, password="Student!2026"))
        body = client.get("/student/card/").content.decode()
        self.assertIn('class="qr"', body)


class NoTypedDatesTests(TestCase):
    def setUp(self):
        self.center = Center.get()
        self.center.currency = "ج.م"
        self.center.save()
        self.manager = make_manager()
        self.client.force_login(self.manager)
        self.stage = Stage.objects.create(name="ثانوي")
        self.teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(name="مجموعة أ", stage=self.stage, teacher=self.teacher)
        self.student = Student.objects.create(code="1001", name="علي", group=self.group)
        self.today = services.today()

    def test_the_payment_form_has_no_date_box(self):
        body = self.client.get(reverse("payments")).content.decode()
        self.assertNotIn('type="date"', body)

    def test_the_money_page_has_no_date_box(self):
        body = self.client.get(reverse("money")).content.decode()
        self.assertNotIn('type="date"', body)

    def test_a_payment_is_dated_today_without_being_told(self):
        response = self.client.post(
            reverse("payment_add"),
            {"student": self.student.pk, "kind": Payment.KIND_OTHER, "amount": "150", "note": ""},
        )
        self.assertEqual(response.status_code, 302)
        payment = Payment.objects.get(student=self.student)
        self.assertEqual(payment.date, self.today)
        self.assertEqual(payment.amount, Decimal("150"))

    def test_an_expense_is_dated_today_without_being_told(self):
        self.client.post(reverse("expense_add"), {"title": "كهرباء", "amount": "90", "category": ""})
        self.assertEqual(Expense.objects.get().date, self.today)

    def test_an_extra_revenue_is_dated_today_without_being_told(self):
        self.client.post(reverse("revenue_add"), {"title": "كتب", "amount": "70", "category": ""})
        self.assertEqual(Revenue.objects.get().date, self.today)

    def test_the_group_sheet_has_no_date_box_and_still_moves_between_days(self):
        body = self.client.get(reverse("group_sheet", args=[self.group.pk])).content.decode()
        self.assertNotIn('type="date"', body)
        self.assertIn("?date=", body)                     # the arrows still carry a day
        self.assertIn(services.date_label(self.today), body)


class DayRevenueTests(TestCase):
    def setUp(self):
        self.center = Center.get()
        self.center.currency = "ج.م"
        self.center.save()
        self.manager = make_manager()
        self.client.force_login(self.manager)
        stage = Stage.objects.create(name="ثانوي")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.group = Group.objects.create(name="مجموعة أ", stage=stage, teacher=teacher, monthly_fee=480)
        self.student = Student.objects.create(code="1001", name="علي", group=self.group)
        self.today = services.today()

    def test_one_day_adds_up_with_its_own_date(self):
        Payment.objects.create(student=self.student, date=self.today, amount=480, kind=Payment.KIND_MONTH)
        Payment.objects.create(student=self.student, date=self.today, amount=60, kind=Payment.KIND_SESSION)
        Revenue.objects.create(date=self.today, title="كتب", amount=100)
        Expense.objects.create(date=self.today, title="كهرباء", amount=200)

        day = services.day_revenue(self.today)
        self.assertEqual(day["label"], services.date_label(self.today))
        self.assertEqual(day["payments_total"], Decimal("540"))
        self.assertEqual(day["extra_total"], Decimal("100"))
        self.assertEqual(day["total"], Decimal("640"))
        self.assertEqual(day["expenses_total"], Decimal("200"))
        self.assertEqual(day["net"], Decimal("440"))
        self.assertEqual(day["count"], 2)

    def test_another_days_money_stays_out(self):
        yesterday = self.today - __import__("datetime").timedelta(days=1)
        Payment.objects.create(student=self.student, date=yesterday, amount=480, kind=Payment.KIND_MONTH)
        self.assertEqual(services.day_revenue(self.today)["total"], Decimal("0"))

    def test_the_money_page_shows_todays_revenue_with_its_date(self):
        Payment.objects.create(student=self.student, date=self.today, amount=480, kind=Payment.KIND_MONTH)
        body = self.client.get(reverse("money")).content.decode()
        self.assertIn("إيرادات النهاردة", body)
        self.assertIn(services.date_label(self.today), body)


class PaymentScanApiTests(ManagerApiBase):
    """Scanning a card to collect a subscription, through the phone's own API."""

    def scan(self, code):
        return self.post("/api/manage/payments/scan/", {"code": code}, token=self.token())

    def test_an_unknown_card_is_refused(self):
        response = self.scan("9999")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["status"], "unknown")

    def test_a_known_card_answers_who_he_is_and_what_he_owes(self):
        self.student_month.paid_through = services.month_key()   # paid up to this month
        self.student_month.save(update_fields=["paid_through"])
        response = self.scan("1001")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["student"]["code"], "1001")
        self.assertEqual(data["group_id"], self.group.pk)
        self.assertIn("today", data)                       # the day the money lands in
        self.assertEqual(data["today"]["date"]["label"], services.date_label(services.today()))
        self.assertTrue(data["months"])

    def test_the_card_names_the_subject(self):
        response = self.scan("1001#%s" % self.group.code)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["group_id"], self.group.pk)

    def test_a_card_for_a_subject_he_is_not_in_is_refused(self):
        response = self.scan("1001#%s" % self.other_group.code)
        self.assertEqual(response.status_code, 409)

    def test_scanning_writes_nothing(self):
        before = Payment.objects.count()
        self.scan("1001")
        self.assertEqual(Payment.objects.count(), before)

    def test_collecting_after_a_scan_dates_the_payment_today(self):
        token = self.token()
        data = self.scan("1001").json()
        response = self.post(
            "/api/manage/payments/collect/",
            {
                "student_id": data["student"]["id"],
                "group_id": data["group_id"],
                "month": data["month"]["key"],
                "amount": data["fee"]["value"],
            },
            token=token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        payment = Payment.objects.filter(student=self.student_month).order_by("-id").first()
        self.assertEqual(payment.date, services.today())
        todays_total = sum(
            row.amount for row in Payment.objects.filter(date=services.today())
        )
        self.assertEqual(Decimal(response.json()["today"]["collected"]["value"]), todays_total)
