from center.choices import SCHOOL_GRADES
from center.choices import SCHOOL_STAGE_CODES
from center.choices import SCHOOL_STAGE_NUMBERS


def stage_number(value):
    """The stage's number from a number or from the word the app sends."""
    if value in (None, ""):
        return None
    if isinstance(value, int):
        return value if value in SCHOOL_GRADES else None
    text = str(value).strip()
    if text.isdigit():
        return int(text) if int(text) in SCHOOL_GRADES else None
    return SCHOOL_STAGE_NUMBERS.get(text)


def grade_number(stage, value):
    """The year's number, only when the stage has that year."""
    if value in (None, "") or stage is None:
        return None
    text = str(value).strip()
    if not text.isdigit():
        return None
    number = int(text)
    allowed = [grade for grade, _label in SCHOOL_GRADES.get(stage, [])]
    return number if number in allowed else None


def school_grade_options(stage):
    """The grades inside a stage: 1-6 for primary, 1-3 for prep and secondary."""
    return list(SCHOOL_GRADES.get(stage_number(stage), []))


def clean_school(stage, grade):
    """Keep a grade only when it belongs to the stage; never refuse a save.

    The year is optional everywhere (the students already in the center have
    none), so a grade that does not fit its stage is dropped instead of raising:
    the row keeps its stage and the year goes back to empty.
    """
    number = stage_number(stage)
    if number is None:
        return None, None
    return number, grade_number(number, grade)


class SchoolMismatch(Exception):
    """The student's stage/year is not the class's, so he cannot join it."""

    def __init__(self, message, detail=""):
        super().__init__(message)
        self.message = message
        self.detail = detail


def school_match(student, group):
    """Does this student belong in this class, by stage and year?

    Returns (ok, message). ok=False means a real difference and the message
    names it. An empty side is not a difference: the students and classes that
    existed before these two fields were added keep working, and the message
    says which side still needs its stage and year filled in.
    """
    s_stage, s_grade = clean_school(getattr(student, "school_stage", None), getattr(student, "school_grade", None))
    g_stage, g_grade = clean_school(getattr(group, "school_stage", None), getattr(group, "school_grade", None))
    if not s_stage or not s_grade:
        missing = "المرحلة الدراسية والسنة" if not s_stage else "السنة الدراسية"
        return True, f"{student.name}: {missing} مش متسجلة، فاتضم من غير مطابقة — كمّل بيانات الطالب."
    if not g_stage or not g_grade:
        missing = "المرحلة الدراسية والسنة" if not g_stage else "السنة الدراسية"
        return False, (
            f"مجموعة {group.name}: {missing} مش متسجلة، فمفيش تطابق يتأكد — "
            "عدّل بيانات المجموعة الأول."
        )
    if s_stage != g_stage:
        return False, (
            f"{student.name} في {student.get_school_stage_display()} "
            f"ومجموعة {group.name} في {group.get_school_stage_display()} — "
            "مينفعش يضم إلا لو المرحلة والسنة زي بعض."
        )
    if s_grade != g_grade:
        return False, (
            f"المرحلة واحدة ({student.get_school_stage_display()}) بس السنة مختلفة: "
            f"{student.name} في {student.school_label()} "
            f"ومجموعة {group.name} في {group.school_label()} — "
            "مينفعش يضم إلا لو المرحلة والسنة زي بعض."
        )
    return True, ""


def stage_code(value):
    """The word the app uses for a stored stage number."""
    return SCHOOL_STAGE_CODES.get(stage_number(value), "")
