"""Small helpers shared by the tests: a manager account and a student account."""
from django.contrib.auth import get_user_model
from django.test import Client

MANAGER_PASSWORD = "Manager!2026"
STUDENT_PASSWORD = "Student!2026"


def make_manager(username="manager", password=MANAGER_PASSWORD, name="مدير السنتر"):
    user = get_user_model().objects.create_user(username=username, password=password, first_name=name)
    user.is_staff = True
    user.save(update_fields=["is_staff", "first_name"])
    return user


def make_student_account(student, username=None, password=STUDENT_PASSWORD, active=True):
    """Create the login a student uses, linked to their Student row."""
    user = get_user_model().objects.create_user(
        username=username or student.code, password=password, first_name=student.name[:150]
    )
    if not active:
        user.is_active = False
        user.save(update_fields=["is_active"])
    student.user = user
    student.save(update_fields=["user"])
    return user


def signed_in(user, password=None):
    """A client already signed in through the real login view."""
    client = Client()
    ok = client.login(username=user.username, password=password or MANAGER_PASSWORD)
    assert ok, f"could not sign in as {user.username}"
    return client
