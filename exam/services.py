from center.models.exams import Grade
from center.services.format import ZERO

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
