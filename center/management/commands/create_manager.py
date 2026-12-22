"""Create a management account from the command line.

    python manage.py create_manager --username admin

The password is asked for, never typed into the shell history. The first run of
the web app can create the first manager from /setup/ instead; this command is
for a second manager, or for a machine where the setup page was already closed.
"""
import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "إنشاء حساب إدارة (is_staff) للدخول على نسخة الإدارة"

    def add_arguments(self, parser):
        parser.add_argument("--username", help="اسم المستخدم")
        parser.add_argument("--name", default="", help="اسم المدير (اختياري)")
        parser.add_argument(
            "--password",
            help="كلمة المرور (لو مش موجودة، البرنامج هيطلبها من غير ما تظهر على الشاشة)",
        )

    def handle(self, *args, **options):
        username = (options["username"] or "").strip() or input("اسم المستخدم: ").strip()
        if not username:
            raise CommandError("اسم المستخدم مطلوب")
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise CommandError(f"اسم المستخدم {username} مستخدم بالفعل")

        password = options["password"]
        if not password:
            password = getpass.getpass("كلمة المرور: ")
            again = getpass.getpass("تأكيد كلمة المرور: ")
            if password != again:
                raise CommandError("كلمتا المرور مش متطابقتين")

        try:
            validate_password(password, get_user_model()(username=username))
        except ValidationError as error:
            raise CommandError(" ".join(error.messages))

        user = get_user_model().objects.create_user(
            username=username, password=password, first_name=options["name"]
        )
        user.is_staff = True
        user.is_superuser = True
        user.save(update_fields=["is_staff", "is_superuser"])
        self.stdout.write(self.style.SUCCESS(f"تم إنشاء حساب الإدارة {username}"))
