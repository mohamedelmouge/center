"""The student's side of an online exam: the list, the sitting, and the hand-in.

Every answer here is checked against the attempt's own deadline on the server,
so the phone's clock never decides anything. The answer key is not in any of
these payloads.
"""
import json

from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from exam.models.attempt import Attempt
from exam.models.exam import Exam
from exam.models.exam import ONLINE
from exam.models.question import Question
from exam.services.sitting import SittingError
from exam.services.sitting import resume_state
from exam.services.sitting import save_answer
from exam.services.sitting import start_attempt
from exam.services.sitting import submit_attempt
from student.app.auth import api_student


def _body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _group_ids_of(student):
    """Every class this student sits in: his main one plus his enrollments."""
    from student.models.enrollment import Enrollment

    ids = set(Enrollment.objects.filter(student=student, active=True).values_list("group_id", flat=True))
    if student.group_id:
        ids.add(student.group_id)
    return ids


def _exams_for(student):
    """The online exams this student may sit: his class, open or not yet closed."""
    from django.utils import timezone

    now = timezone.now()
    rows = Exam.objects.filter(mode=ONLINE, paper__isnull=False).distinct()
    # every subject he sits in, not only his main one
    group_ids = set(_group_ids_of(student))
    rows = rows.filter(group_id__in=group_ids) if group_ids else rows.filter(pk__in=[])
    attempts = {row.exam_id: row for row in Attempt.objects.filter(student=student)}
    out = []
    for exam in rows.order_by("opens_at", "date", "id"):
        attempt = attempts.get(exam.pk)
        out.append({
            "id": exam.pk,
            "title": exam.title,
            "duration_minutes": exam.duration_minutes,
            "opens_at": exam.opens_at.isoformat() if exam.opens_at else "",
            "closes_at": exam.closes_at.isoformat() if exam.closes_at else "",
            "questions": exam.paper.count(),
            "total": str(exam.paper_total()),
            "open": exam.open_now(now),
            "state": attempt.status_code if attempt else "new",
            "score": None if not attempt or attempt.score is None else str(attempt.score),
        })
    return out


@require_safe
@api_student
def exams(request):
    student = request.api_student
    return _json({"center": _center_payload(), "rows": _exams_for(student)})


@csrf_exempt
@require_http_methods(["POST"])
@api_student
def exam_start(request, pk):
    student = request.api_student
    exam = get_object_or_404(Exam, pk=pk)
    if exam.group_id and exam.group_id not in _group_ids_of(student):
        return _error("الامتحان ده مش لمجموعتك.", 403, "not_your_group")
    try:
        attempt = start_attempt(exam, student)
    except SittingError as refused:
        return _error(refused.message, 400, refused.code)
    return _json(resume_state(attempt))


@require_safe
@api_student
def exam_state(request, pk):
    student = request.api_student
    attempt = Attempt.objects.filter(exam_id=pk, student=student).first()
    if attempt is None:
        return _error("مفيش محاولة مفتوحة للامتحان ده.", 404, "no_attempt")
    return _json(resume_state(attempt))


@csrf_exempt
@require_http_methods(["POST"])
@api_student
def exam_answer(request, pk):
    student = request.api_student
    body = _body(request) or {}
    attempt = Attempt.objects.filter(exam_id=pk, student=student).first()
    if attempt is None:
        return _error("مفيش محاولة مفتوحة للامتحان ده.", 404, "no_attempt")
    question = Question.objects.filter(pk=body.get("question")).first()
    if question is None:
        return _error("السؤال مش موجود.", 404, "no_question")
    if "given" not in body:
        # An empty answer is a real thing the phone may save; a body with no
        # answer at all is a client mistake, and saying "saved" would lose marks.
        return _error("الطلب مش فيه إجابة.", 400, "missing_answer")
    try:
        answer = save_answer(attempt, question, body.get("given"))
    except SittingError as refused:
        return _error(refused.message, 400, refused.code)
    return _json({"saved": True, "question": question.pk, "seconds_left": attempt.seconds_left(),
                  "saved_at": answer.saved_at.isoformat()})


@csrf_exempt
@require_http_methods(["POST"])
@api_student
def exam_submit(request, pk):
    student = request.api_student
    attempt = Attempt.objects.filter(exam_id=pk, student=student).first()
    if attempt is None:
        return _error("مفيش محاولة مفتوحة للامتحان ده.", 404, "no_attempt")
    result = submit_attempt(attempt)
    attempt.refresh_from_db()
    return _json({
        "submitted": True,
        "status": attempt.status_code,
        "score": None if attempt.score is None else str(attempt.score),
        "total": None if attempt.total is None else str(attempt.total),
        "waiting": result.get("waiting", 0),
        "late": attempt.late,
    })
