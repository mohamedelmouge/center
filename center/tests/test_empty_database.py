"""A brand-new install has an empty database: every page must still work."""
from django.test import TestCase
from django.urls import reverse

from attendance.models.attendance import Attendance
from groupe.models.group import Group
from payment.models.payment import Payment
from student.models.student import Student
from center.tests.helpers import MANAGER_PASSWORD, make_manager


class EmptyDatabaseTests(TestCase):
    def setUp(self):
        # A brand-new install has no accounts either; the manager is the only
        # row the tests add, so the pages are still checked against an empty center.
        self.manager = make_manager()
        self.assertTrue(self.client.login(username=self.manager.username, password=MANAGER_PASSWORD))

    def test_no_business_rows_exist_before_anything_is_entered(self):
        # Nothing is seeded by the migrations: only the calendar reference rows exist.
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Group.objects.count(), 0)
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_every_page_renders_with_no_data(self):
        urls = [
            reverse("dashboard"),
            reverse("attendance"),
            reverse("students"),
            reverse("student_new"),
            reverse("groups"),
            reverse("group_new"),
            reverse("exams"),
            reverse("exam_new"),
            reverse("payments"),
            reverse("money"),
            reverse("teachers"),
            reverse("teacher_new"),
            reverse("reports"),
            reverse("cards"),
            reverse("settings"),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    def test_dashboard_shows_zero_counts_and_no_crash(self):
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "عدد الطلاب")
        self.assertContains(response, "مفيش مجموعات مجدولة النهاردة")

    def test_scan_on_empty_database_reports_unknown_code(self):
        response = self.client.post(reverse("attendance_scan"), {"code": "1001"}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertContains(response, "كود غير موجود")

    def test_unknown_page_is_404_not_500(self):
        response = self.client.get(reverse("group_sheet", args=[9999]))
        self.assertEqual(response.status_code, 404)
