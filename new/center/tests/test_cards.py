from django.contrib.auth import get_user_model
from django.test import TestCase

from center.models.center import Center
from student.models.enrollment import Enrollment
from groupe.models.group import Group
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher

User = get_user_model()


class CardPrintingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="m", password="Manager!2026", is_staff=True)
        self.client.force_login(self.user)
        stage = Stage.objects.create(name="ثالثة")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.maths = Group.objects.create(name="رياضيات أ", stage=stage, teacher=teacher)
        self.english = Group.objects.create(name="إنجليزي أ", stage=stage, teacher=teacher)
        self.student = Student.objects.create(code="1001", name="علي", group=self.maths)
        Enrollment.objects.get_or_create(student=self.student, group=self.maths)
        Enrollment.objects.get_or_create(student=self.student, group=self.english)

    def test_a_card_carries_one_barcode_per_subject(self):
        body = self.client.get("/manage/cards/?group=%s" % self.maths.pk).content.decode()
        self.assertIn("1001#%s" % self.maths.code, body)
        self.assertIn("1001#%s" % self.english.code, body)
        self.assertEqual(body.count("id-card"), 1)  # one card for the student, not two

    def test_a_student_with_no_enrollment_still_prints_his_plain_code(self):
        Enrollment.objects.all().delete()
        body = self.client.get("/manage/cards/?group=%s" % self.maths.pk).content.decode()
        self.assertIn(">1001<", body)
