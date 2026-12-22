"""Delete every business row: python manage.py wipe_data"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from attendance.models.attendance import Attendance
from center.models.center import Center
from exam.models.exam import Exam
from money.models.expense import Expense
from exam.models.grade import Grade
from groupe.models.group import Group
from payment.models.payment import Payment
from money.models.revenue import Revenue
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher


class Command(BaseCommand):
    help = "مسح كل البيانات التجريبية والحقيقية (بيانات السنتر نفسها تفضل)"

    def handle(self, *args, **options):
        with transaction.atomic():
            student_user_ids = list(Student.objects.exclude(user=None).values_list("user_id", flat=True))
            for model in (Grade, Exam, Payment, Attendance, Student, Group, Teacher, Expense, Revenue, Stage):
                model.objects.all().delete()
            if student_user_ids:
                get_user_model().objects.filter(pk__in=student_user_ids).delete()
            center = Center.get()
            center.demo_data = False
            center.save(update_fields=["demo_data"])
        self.stdout.write(self.style.SUCCESS("تم مسح كل البيانات"))
