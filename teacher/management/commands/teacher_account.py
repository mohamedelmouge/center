"""A login for a teacher: he then sees his classes and his money, nothing else."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts import services as account_services
from teacher.models import Teacher


class Command(BaseCommand):
    help = "يعمل حساب دخول لمدرس (أو يجدّد كلمة سره) ويطبع كلمة سر مؤقتة."

    def add_arguments(self, parser):
        parser.add_argument("teacher", help="رقم المدرس أو اسمه")
        parser.add_argument("--username", default="", help="اسم الدخول، افتراضيًا t<رقم المدرس>")

    def handle(self, *args, **options):
        teacher = self.find(options["teacher"])
        username = options["username"] or f"t{teacher.pk}"
        with transaction.atomic():
            user = teacher.user
            if user is None:
                if get_user_model().objects.filter(username__iexact=username).exists():
                    raise CommandError(f"فيه حساب بالاسم ده بالفعل: {username}")
                raw = account_services.temporary_password()
                user = get_user_model().objects.create_user(
                    username=username, password=raw, first_name=teacher.name[:150]
                )
                account_services.set_password(user, raw, must_change=True)
                teacher.user = user
                teacher.save(update_fields=["user"])
            else:
                raw = account_services.reset_password(user)
        self.stdout.write(f"المدرس: {teacher.name}")
        self.stdout.write(f"اسم الدخول: {user.username}")
        self.stdout.write(f"كلمة السر المؤقتة: {raw}")
        self.stdout.write("هيتطلب تغييرها أول ما يدخل.")

    def find(self, value):
        rows = Teacher.objects.filter(pk=value) if value.isdigit() else Teacher.objects.filter(name=value)
        teacher = rows.first()
        if teacher is None:
            raise CommandError("مفيش مدرس بالرقم أو الاسم ده.")
        return teacher
