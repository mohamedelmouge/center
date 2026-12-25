from django.contrib.auth import get_user_model

ROLE_MANAGER = "manager"


ROLE_ASSISTANT = "assistant"


ROLE_STUDENT = "student"


ROLE_PARENT = "parent"


ROLE_TEACHER = "teacher"


NO_ROLE_MESSAGE = "الحساب ده مش مربوط بإدارة ولا بطالب. كلّم إدارة السنتر."


def student_profile(user):
    """The Student row behind this account, or None."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.student_profile
    except Exception:  # no linked row (RelatedObjectDoesNotExist)
        return None


def assistant_profile(user):
    """The Assistant row behind this account, or None."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.assistant_profile
    except Exception:  # no linked row (RelatedObjectDoesNotExist)
        return None


def teacher_profile(user):
    """The Teacher row behind this account, or None."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.teacher_profile
    except Exception:  # no linked row (RelatedObjectDoesNotExist)
        return None


def parent_profile(user):
    """The ParentProfile row behind this account, or None."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.parent_profile
    except Exception:
        return None


def role_of(user):
    if not user or not user.is_authenticated:
        return None
    if user.is_staff:
        return ROLE_MANAGER
    if assistant_profile(user) is not None:
        return ROLE_ASSISTANT
    if teacher_profile(user) is not None:
        return ROLE_TEACHER
    if parent_profile(user) is not None:
        return ROLE_PARENT
    if student_profile(user) is not None:
        return ROLE_STUDENT
    return None


def manager_count():
    """How many management accounts exist, so a fresh install can be bootstrapped."""
    return get_user_model().objects.filter(is_staff=True, is_active=True).count()
