"""The Windows launcher asks one question: is there a manager yet?"""
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from center.models.center import Center


class HasManagerTests(TestCase):
    def setUp(self):
        Center.get()

    def answer(self):
        try:
            call_command("has_manager", verbosity=0)
        except SystemExit as exit_code:
            return exit_code.code
        return 0

    def test_without_a_manager_the_setup_page_is_the_one_to_open(self):
        self.assertEqual(self.answer(), 1)

    def test_with_a_manager_the_app_opens_directly(self):
        manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        manager.is_staff = True
        manager.save()
        self.assertEqual(self.answer(), 0)

    def test_a_student_account_is_not_a_manager(self):
        from center.models.stage import Stage
        from groupe.models.group import Group
        from parent.tests.helpers import make_student

        group = Group.objects.create(name="مجموعة", code="G1", stage=Stage.objects.create(name="ثانوي"))
        student = make_student("علي", "1001", group)
        if student.user is not None:
            student.user.set_password("Student!2026")
            student.user.save()
        self.assertEqual(self.answer(), 1)
