"""Answers one question for the Windows launcher: is there a manager yet?

    python manage.py has_manager

Exit code 0 means a manager account exists, 1 means the first-run setup page
is what the browser should open. It says nothing on success, so the launcher's
own output stays clean.
"""
import sys

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from center.access.roles import ROLE_MANAGER
from center.access.roles import role_of


class Command(BaseCommand):
    help = "هل فيه حساب إدارة؟ (0 = فيه، 1 = لسه محتاج صفحة أول تشغيل)"

    def handle(self, *args, **options):
        for user in get_user_model().objects.filter(is_active=True):
            if role_of(user) == ROLE_MANAGER:
                sys.exit(0)
        sys.exit(1)
