"""Announcements: audience, schedule, read state, and the old notice stream."""
import json
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from announcement import services as announcement_services
from announcement.models import Announcement
from center.models.center import Center
from center.models.notice import Notice
from center.models.stage import Stage
from center.tests.helpers import make_manager, make_student_account
from groupe.models.group import Group
from parent.models import ParentLink, ParentProfile
from parent.tests.helpers import make_parent, make_student
from student.models.enrollment import Enrollment
from student.models.student import Student


class AnnouncementBase(TestCase):
    def setUp(self):
        Center.get()
        stage = Stage.objects.create(name="ثانوي")
        self.group_a = Group.objects.create(name="مجموعة أ", code="GA", stage=stage)
        self.group_b = Group.objects.create(name="مجموعة ب", code="GB", stage=stage)
        self.ali = make_student("علي", "1001", self.group_a)
        self.sara = make_student("سارة", "1002", self.group_b)
        Enrollment.objects.get_or_create(student=self.ali, group=self.group_a)
        Enrollment.objects.get_or_create(student=self.sara, group=self.group_b)
        self.manager = make_manager()
        self.ali_account = make_student_account(self.ali)
        self.sara_account = make_student_account(self.sara)
        self.parent = make_parent("أبو علي", "01000000001", "Parent!2026")
        ParentLink.objects.create(parent=self.parent, student=self.ali)


class AudienceTests(AnnouncementBase):
    def make(self, **kwargs):
        row = Announcement.objects.create(title="إعلان", **kwargs)
        return announcement_services.publish(row)

    def test_center_wide_reaches_every_student(self):
        row = self.make(audience="center")
        self.assertIn(row, announcement_services.live_for_student(self.ali))
        self.assertIn(row, announcement_services.live_for_student(self.sara))

    def test_a_group_announcement_reaches_only_that_group(self):
        row = self.make(audience="group", group=self.group_a)
        self.assertIn(row, announcement_services.live_for_student(self.ali))
        self.assertNotIn(row, announcement_services.live_for_student(self.sara))

    def test_one_student_announcement_reaches_only_him(self):
        row = self.make(audience="student", student=self.ali)
        self.assertIn(row, announcement_services.live_for_student(self.ali))
        self.assertNotIn(row, announcement_services.live_for_student(self.sara))

    def test_parents_only_reaches_the_parent_not_the_student(self):
        row = self.make(audience="parents")
        self.assertIn(row, announcement_services.live_for_parent(self.parent.user))
        self.assertNotIn(row, announcement_services.live_for_student(self.ali))

    def test_a_stopped_announcement_disappears(self):
        row = self.make(audience="center")
        announcement_services.stop(row)
        self.assertNotIn(row, announcement_services.live_for_student(self.ali))

    def test_a_scheduled_announcement_is_not_live_yet(self):
        row = Announcement.objects.create(title="بكرة", audience="center")
        announcement_services.publish(row, when=timezone.now() + timedelta(days=1))
        self.assertNotIn(row, announcement_services.live_for_student(self.ali))

    def test_publishing_writes_the_old_notice_too(self):
        row = self.make(audience="center")
        self.assertIsNotNone(row.notice_id)
        self.assertTrue(Notice.objects.filter(kind="announcement").exists())


class ManagerScreenTests(AnnouncementBase):
    def test_the_manager_publishes_and_sees_who_read_it(self):
        client = Client()
        client.force_login(self.manager)
        response = client.post(
            reverse("announcement_save"),
            {"title": "امتحان السبت", "body": "الامتحان الساعة 5", "audience": "center", "publish": "1"},
        )
        self.assertEqual(response.status_code, 302)
        row = Announcement.objects.get(title="امتحان السبت")
        self.assertEqual(row.status, "published")
        announcement_services.mark_read(row, self.ali_account)
        response = client.get(reverse("announcement_readers", args=[row.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(announcement_services.reader_count(row), 1)

    def test_a_student_cannot_open_the_manager_screen(self):
        client = Client()
        client.force_login(self.ali_account)
        self.assertEqual(client.get(reverse("announcements")).status_code, 403)


class ApiTests(AnnouncementBase):
    def token(self, account):
        from api.tokens import issue_token

        return issue_token(account)

    def test_the_student_api_lists_live_announcements(self):
        row = Announcement.objects.create(title="إعلان", audience="center")
        announcement_services.publish(row)
        token = self.token(self.ali_account)
        response = self.client.get("/api/announcements/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["rows"]), 1)

    def test_marking_read_is_per_user(self):
        row = Announcement.objects.create(title="إعلان", audience="center")
        announcement_services.publish(row)
        token = self.token(self.ali_account)
        self.client.post("/api/announcements/read/", data=json.dumps({"id": row.pk}),
                         content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(announcement_services.reader_count(row), 1)
        other = self.token(self.sara_account)
        response = self.client.get("/api/announcements/", HTTP_AUTHORIZATION=f"Bearer {other}")
        self.assertFalse(response.json()["rows"][0]["read"])

    def test_the_parent_api_sees_parents_announcements(self):
        row = Announcement.objects.create(title="لأولياء الأمور", audience="parents")
        announcement_services.publish(row)
        response = self.client.post(
            "/api/parent/login/", data=json.dumps({"phone": "01000000001", "password": "Parent!2026"}),
            content_type="application/json",
        )
        token = response.json()["token"]
        listing = self.client.get("/api/parent/announcements/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.json()["rows"]), 1)
