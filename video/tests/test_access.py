"""Lesson videos: only the enrolled student (and his parent) ever gets a way in."""
import json
from decimal import Decimal

from django.test import Client, TestCase

from api.tokens import issue_token
from center.models.center import Center
from center.models.stage import Stage
from center.tests.helpers import make_manager, make_student_account
from groupe.models.group import Group
from parent.models import ParentLink
from parent.tests.helpers import make_parent, make_student
from student.models.enrollment import Enrollment
from video import grants
from video import services as video_services
from video.models import SOURCE_YOUTUBE, Video


class VideoAccessBase(TestCase):
    def setUp(self):
        Center.get()
        stage = Stage.objects.create(name="ثانوي")
        self.algebra = Group.objects.create(name="جبر", code="GA", stage=stage, monthly_fee=Decimal("300"))
        self.geometry = Group.objects.create(name="هندسة", code="GB", stage=stage, monthly_fee=Decimal("300"))
        self.ali = make_student("علي", "1001", self.algebra)
        self.sara = make_student("سارة", "1002", self.geometry)
        Enrollment.objects.get_or_create(student=self.ali, group=self.algebra)
        Enrollment.objects.get_or_create(student=self.sara, group=self.geometry)
        self.ali_account = make_student_account(self.ali)
        self.sara_account = make_student_account(self.sara)
        self.parent = make_parent("أبو علي", "01000000001", "Parent!2026")
        ParentLink.objects.create(parent=self.parent, student=self.ali)
        self.video = Video.objects.create(
            title="مراجعة الجبر", group=self.algebra, source=SOURCE_YOUTUBE, youtube_id="abc123XYZ_"
        )

    def token(self, account):
        return issue_token(account)


class ListAccessTests(VideoAccessBase):
    def test_an_enrolled_student_gets_the_video(self):
        token = self.token(self.ali_account)
        body = self.client.get("/api/videos/", HTTP_AUTHORIZATION=f"Bearer {token}").json()
        self.assertEqual(body["count"], 1)
        self.assertIn("/play/", body["videos"][0]["play"])

    def test_a_student_from_another_subject_gets_nothing(self):
        token = self.token(self.sara_account)
        body = self.client.get("/api/videos/", HTTP_AUTHORIZATION=f"Bearer {token}").json()
        self.assertEqual(body["count"], 0)

    def test_the_raw_address_is_never_in_the_payload(self):
        token = self.token(self.ali_account)
        body = self.client.get("/api/videos/", HTTP_AUTHORIZATION=f"Bearer {token}").json()
        blob = json.dumps(body)
        self.assertNotIn("youtube.com/watch", blob)
        self.assertNotIn("youtu.be", blob)

    def test_a_center_wide_video_reaches_everyone(self):
        Video.objects.create(title="إعلان عام", group=None, source=SOURCE_YOUTUBE, youtube_id="general123")
        token = self.token(self.sara_account)
        body = self.client.get("/api/videos/", HTTP_AUTHORIZATION=f"Bearer {token}").json()
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["videos"][0]["title"], "إعلان عام")


class GrantTests(VideoAccessBase):
    def test_the_grant_opens_the_playback_page_for_its_owner(self):
        client = Client()
        client.force_login(self.ali_account)
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        response = client.get(f"/play/{self.video.pk}/{token}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "youtube-nocookie.com/embed/abc123XYZ_")
        self.assertContains(response, "rel=0")

    def test_another_student_cannot_use_the_grant(self):
        client = Client()
        client.force_login(self.sara_account)
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertEqual(client.get(f"/play/{self.video.pk}/{token}/").status_code, 404)

    def test_an_anonymous_visitor_cannot_use_the_grant(self):
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertEqual(Client().get(f"/play/{self.video.pk}/{token}/").status_code, 404)

    def test_a_grant_for_another_video_does_not_work(self):
        other = Video.objects.create(title="تاني", group=self.algebra, youtube_id="other123")
        client = Client()
        client.force_login(self.ali_account)
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertEqual(client.get(f"/play/{other.pk}/{token}/").status_code, 404)

    def test_an_expired_grant_is_refused(self):
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertIsNone(grants.read_grant(token, max_age=-1))

    def test_a_tampered_grant_is_refused(self):
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertIsNone(grants.read_grant(token[:-3] + "abc"))


class ParentTests(VideoAccessBase):
    def test_the_parent_sees_the_videos_of_his_children_subjects(self):
        client = Client()
        client.force_login(self.parent.user)
        response = client.get("/parent/videos/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "مراجعة الجبر")

    def test_the_parent_api_returns_a_play_link_and_no_address(self):
        response = self.client.post(
            "/api/parent/login/", data=json.dumps({"phone": "01000000001", "password": "Parent!2026"}),
            content_type="application/json",
        )
        token = response.json()["token"]
        body = self.client.get("/api/parent/videos/", HTTP_AUTHORIZATION=f"Bearer {token}").json()
        self.assertEqual(len(body["rows"]), 1)
        self.assertIn("/play/", body["rows"][0]["play"])
        self.assertNotIn("watch", json.dumps(body))
        self.assertNotIn("abc123XYZ_", json.dumps(body))


class ManagerTests(VideoAccessBase):
    def test_pasting_an_unlisted_link_stores_the_id(self):
        manager = make_manager()
        client = Client()
        client.force_login(manager)
        response = client.post(
            "/manage/videos/add/",
            {"title": "درس جديد", "url": "https://youtu.be/newvideo123", "group": self.geometry.pk},
        )
        self.assertEqual(response.status_code, 302)
        row = Video.objects.get(title="درس جديد")
        self.assertEqual(row.youtube_id, "newvideo123")
        self.assertEqual(row.group_id, self.geometry.pk)

    def test_a_broken_link_is_refused(self):
        manager = make_manager()
        client = Client()
        client.force_login(manager)
        client.post("/manage/videos/add/", {"title": "غلط", "url": "not-a-link"})
        self.assertFalse(Video.objects.filter(title="غلط").exists())


class GrantSurvivesTests(VideoAccessBase):
    """What a student already had stays his, whatever happens afterwards."""

    def test_leaving_the_subject_keeps_the_old_video(self):
        from video.models import VideoGrant

        self.assertTrue(VideoGrant.objects.filter(student=self.ali, video=self.video).exists())
        Enrollment.objects.filter(student=self.ali, group=self.algebra).delete()
        self.ali.group = None
        self.ali.save(update_fields=["group"])
        token = self.token(self.ali_account)
        body = self.client.get("/api/videos/", HTTP_AUTHORIZATION=f"Bearer {token}").json()
        self.assertEqual(body["count"], 1)
        self.assertTrue(body["videos"][0]["archived"])

    def test_a_video_published_after_he_leaves_is_not_granted(self):
        Enrollment.objects.filter(student=self.ali, group=self.algebra).delete()
        self.ali.group = None
        self.ali.save(update_fields=["group"])
        new_video = Video.objects.create(title="درس جديد", group=self.algebra, youtube_id="new123")
        from video.models import VideoGrant

        self.assertFalse(VideoGrant.objects.filter(student=self.ali, video=new_video).exists())
        token = self.token(self.ali_account)
        body = self.client.get("/api/videos/", HTTP_AUTHORIZATION=f"Bearer {token}").json()
        titles = [row["title"] for row in body["videos"]]
        self.assertIn("مراجعة الجبر", titles)
        self.assertNotIn("درس جديد", titles)

    def test_an_old_video_still_plays_after_the_subscription_lapses(self):
        from payment.models.subscription import Subscription

        Enrollment.objects.filter(student=self.ali, group=self.algebra).delete()
        self.ali.group = None
        self.ali.save(update_fields=["group"])
        Subscription.objects.create(student=self.ali, group=self.algebra, month="2026-01")
        client = Client()
        client.force_login(self.ali_account)
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertEqual(client.get(f"/play/{self.video.pk}/{token}/").status_code, 200)

    def test_a_deactivated_video_still_plays_for_the_granted_student(self):
        self.video.active = False
        self.video.save(update_fields=["active"])
        client = Client()
        client.force_login(self.ali_account)
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertEqual(client.get(f"/play/{self.video.pk}/{token}/").status_code, 200)

    def test_a_stranger_still_cannot_use_a_granted_video(self):
        client = Client()
        client.force_login(self.sara_account)
        token = grants.make_grant(self.video.pk, self.ali_account.pk)
        self.assertEqual(client.get(f"/play/{self.video.pk}/{token}/").status_code, 404)

    def test_nothing_deletes_a_grant(self):
        from video.models import VideoGrant

        self.video.active = False
        self.video.save(update_fields=["active"])
        Enrollment.objects.filter(student=self.ali).delete()
        self.assertEqual(VideoGrant.objects.filter(student=self.ali).count(), 1)
        with self.assertRaises(Exception):
            self.video.delete()  # PROTECT: the row and its grants stay

    def test_the_parent_keeps_his_childs_old_videos(self):
        Enrollment.objects.filter(student=self.ali, group=self.algebra).delete()
        self.ali.group = None
        self.ali.save(update_fields=["group"])
        client = Client()
        client.force_login(self.parent.user)
        response = client.get("/parent/videos/")
        self.assertContains(response, "مراجعة الجبر")
