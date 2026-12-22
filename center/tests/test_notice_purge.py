"""Notifications do not pile up: read ones go after a grace, old ones always."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from center.models.center import Center
from center.models.notice import Notice, NoticeRead
from comments.models import Comment
from comments.models import ROLE_PARENT
from center.models.stage import Stage
from groupe.models.group import Group
from parent.tests.helpers import make_student
from student.models.student import Student
from announcement.models import Announcement
from api.tokens import issue_token


class PurgeTests(TestCase):
    def setUp(self):
        Center.get()
        self.manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        self.manager.is_staff = True
        self.manager.save()
        self.group = Group.objects.create(name="مجموعة", code="G1", stage=Stage.objects.create(name="ثانوي"), monthly_fee=Decimal("500"))
        self.student = make_student("علي", "1001", self.group)

    def notice(self, title="رسالة", age_hours=0):
        row = Notice.objects.create(title=title, body="نص")
        if age_hours:
            Notice.objects.filter(pk=row.pk).update(created_at=timezone.now() - timedelta(hours=age_hours))
        return row

    def read_up_to(self, seq, hours_ago=30):
        row, _created = NoticeRead.objects.get_or_create(user=self.manager)
        row.up_to = seq
        row.save(update_fields=["up_to"])
        NoticeRead.objects.filter(pk=row.pk).update(updated_at=timezone.now() - timedelta(hours=hours_ago))

    def test_a_read_notice_goes_after_the_grace(self):
        row = self.notice()
        self.read_up_to(row.seq)
        call_command("purge_notices")
        self.assertFalse(Notice.objects.filter(pk=row.pk).exists())

    def test_a_read_notice_stays_during_the_grace(self):
        row = self.notice()
        self.read_up_to(row.seq, hours_ago=1)
        call_command("purge_notices")
        self.assertTrue(Notice.objects.filter(pk=row.pk).exists())

    def test_an_unread_notice_stays(self):
        first = self.notice("قديمة")
        second = self.notice("أحدث")
        self.read_up_to(first.seq)
        call_command("purge_notices")
        self.assertFalse(Notice.objects.filter(pk=first.pk).exists())
        self.assertTrue(Notice.objects.filter(pk=second.pk).exists())

    def test_anything_past_thirty_days_goes_even_unread(self):
        old = self.notice("قديمة أوي", age_hours=24 * 31)
        call_command("purge_notices")
        self.assertFalse(Notice.objects.filter(pk=old.pk).exists())

    def test_a_dry_run_deletes_nothing(self):
        row = self.notice()
        self.read_up_to(row.seq)
        call_command("purge_notices", "--dry-run")
        self.assertTrue(Notice.objects.filter(pk=row.pk).exists())

    def test_comments_on_a_notice_survive_its_deletion(self):
        row = self.notice()
        Comment.objects.create(
            entity="notice", entity_id=row.pk, student=self.student, author_role=ROLE_PARENT, body="سؤال"
        )
        self.read_up_to(row.seq)
        call_command("purge_notices")
        self.assertFalse(Notice.objects.filter(pk=row.pk).exists())
        self.assertEqual(Comment.objects.filter(entity="notice", entity_id=row.pk).count(), 1)

    def test_an_announcement_survives_its_notice(self):
        from announcement import services as announcement_services

        row = Announcement.objects.create(title="إعلان", audience="center")
        announcement_services.publish(row)
        notice_id = row.notice_id
        self.read_up_to(notice_id)
        call_command("purge_notices")
        row.refresh_from_db()
        self.assertIsNone(row.notice_id)
        self.assertTrue(Announcement.objects.filter(pk=row.pk).exists())

    def test_opening_the_dashboard_cleans_up_without_a_scheduler(self):
        row = self.notice()
        self.read_up_to(row.seq)
        self.client.force_login(self.manager)
        response = self.client.get("/manage/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notice.objects.filter(pk=row.pk).exists())

    def test_the_app_home_cleans_up_too(self):
        row = self.notice()
        self.read_up_to(row.seq)
        token = issue_token(self.manager)
        response = self.client.get("/api/manage/home/", HTTP_AUTHORIZATION="Token %s" % token)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notice.objects.filter(pk=row.pk).exists())
