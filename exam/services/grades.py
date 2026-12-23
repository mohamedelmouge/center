from decimal import Decimal

from exam.models.grade import Grade

# Imported from its own module, not from center.services: the center's package
# re-exports these functions, and going through it would be a circular import.
ZERO = Decimal("0")

def student_grade_rows(student):
    rows = []
    for grade in Grade.objects.filter(student=student).select_related("exam", "exam__group").order_by(
        "-exam__date", "-id"
    ):
        top = grade.exam.max_score or ZERO
        percent = round(float(grade.score) / float(top) * 100) if top else 0
        rows.append({"grade": grade, "exam": grade.exam, "percent": percent})
    return rows


def student_average(student):
    rows = Grade.objects.filter(student=student).select_related("exam")
    total = ZERO
    top = ZERO
    for grade in rows:
        total += grade.score or ZERO
        top += grade.exam.max_score or ZERO
    if not top:
        return None
    return round(float(total) / float(top) * 100)
