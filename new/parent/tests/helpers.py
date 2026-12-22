"""Helpers for the parent tests: a parent account and a student row."""
from decimal import Decimal

from django.contrib.auth import get_user_model

from parent.models import ParentProfile
from student.models.student import Student


def make_parent(name, phone, password):
    user = get_user_model().objects.create_user(username=phone, password=password, first_name=name)
    profile = ParentProfile.objects.create(user=user, phone=phone)
    return profile


def make_student(name, code, group=None, fee=Decimal("500")):
    return Student.objects.create(name=name, code=code, group=group, monthly_fee=fee)
