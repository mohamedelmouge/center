from datetime import date
import logging

from django.db import IntegrityError
from django.db import transaction

from attendance.models.attendance import Attendance
from attendance.models.syncmark import SyncMark
from groupe.models.group import Group
from payment.models.payment import Payment
from student.models.enrollment import Enrollment
from student.models.student import Student
from center.services.codes import split_card
from center.services.dates import now_time
from center.services.dates import today
from center.services.format import ZERO
from groupe.services import is_enrolled
from groupe.services import session_for

logger = logging.getLogger(__name__)

def record_attendance(student, group, day=None, slot=1, status=Attendance.STATUS_PRESENT):
    """One row per student per lesson. Returns ``(record, created)``.

    The uniqueness rule lives on the database (student + session), so two phones
    that both think they are first still produce a single row.
    """
    day = today() if day is None else day
    session = session_for(group, day, slot)
    record, created = Attendance.objects.get_or_create(
        student=student,
        session=session,
        defaults={
            "group": group,
            "date": day,
            "time": now_time(),
            "status": status,
        },
    )
    return record, created


def scan_student(raw_code, day=None, slot=1):
    """Record attendance for a scanned card.

    A card made for one subject is ``<student code>#<group code>`` and is marked
    against that group only. An older card with just the student code is still
    read, and marks his main group exactly as before.

    Returns a dict whose ``status`` is one of: ok, already, unknown, unknown_group,
    not_enrolled, no_group, empty, error.
    """
    day = today() if day is None else day
    student_code, group_code = split_card(raw_code)
    if not student_code:
        return {"status": "empty"}
    student = Student.objects.select_related("group").filter(code__iexact=student_code).first()
    if student is None:
        return {"status": "unknown", "code": student_code}

    if group_code:
        group = Group.objects.filter(code__iexact=group_code).first()
        if group is None:
            return {"status": "unknown_group", "code": group_code, "student": student}
        if not is_enrolled(student, group):
            return {
                "status": "not_enrolled",
                "student": student,
                "group": group,
                "enrolled": [
                    row.group
                    for row in Enrollment.objects.filter(student=student, active=True).select_related("group")
                ],
            }
    else:
        group = student.group
        if group is None:
            return {"status": "no_group", "student": student}

    session = session_for(group, day, slot)
    existing = Attendance.objects.filter(student=student, session=session).first()
    if existing:
        return {"status": "already", "student": student, "group": group, "record": existing}

    collected = ZERO
    try:
        with transaction.atomic():
            record, created = record_attendance(
                student, group, day=day, slot=slot, status=Attendance.STATUS_PRESENT
            )
            if not created:
                return {"status": "already", "student": student, "group": group, "record": record}
            if student.pay_type == Student.PAY_SESSION:
                collected = student.session_price or group.session_price or ZERO
                if collected:
                    record.collected = collected
                    record.save(update_fields=["collected"])
                    Payment.objects.create(
                        student=student,
                        date=day,
                        amount=collected,
                        kind=Payment.KIND_SESSION,
                        note=f"حصة {group.name}",
                    )
    except Exception:
        logger.exception("scan failed for code %s", raw_code)
        return {"status": "error"}
    return {
        "status": "ok",
        "student": student,
        "group": group,
        "record": record,
        "collected": collected,
    }


BULK_STATUS_LABELS = {
    "ok": "تم تسجيل الحضور",
    "already": "مسجل بالفعل",
    "unknown": "كود غير موجود",
    "unknown_group": "المادة غير موجودة",
    "not_enrolled": "مش متسجل في المادة",
    "no_group": "مش متسجل في أي مادة",
    "empty": "كود فاضي",
    "error": "حصلت مشكلة",
}


def scan_many(raw_codes, day=None, slot=1):
    """Record a whole queue of scanned cards in one pass.

    The manager scans the cards of a group one after the other; each code gets
    the same answer a single scan would get and the caller shows them as a
    list. A code repeated inside one pass is reported as ``already`` instead of
    being recorded twice, because the database row is the record.
    """
    day = today() if day is None else day
    results = []
    seen = set()
    for raw in raw_codes:
        code = str(raw or "").strip()
        if not code:
            continue
        key = code.upper()
        if key in seen:
            results.append({"code": code, "status": "already", "label": BULK_STATUS_LABELS["already"]})
            continue
        seen.add(key)
        answer = scan_student(code, day=day, slot=slot)
        row = {"code": code, "status": answer.get("status"), "label": BULK_STATUS_LABELS.get(answer.get("status"), "")}
        student = answer.get("student")
        if student is not None:
            row["student"] = student.name
            row["student_code"] = student.code
        group = answer.get("group")
        if group is not None:
            row["group"] = group.name
        if answer.get("collected"):
            row["collected"] = answer["collected"]
        results.append(row)
    ok = sum(1 for row in results if row["status"] == "ok")
    return {"results": results, "count": len(results), "ok": ok, "skipped": len(results) - ok}


def mark_present(student, group, day=None, status=Attendance.STATUS_PRESENT, slot=1):
    return record_attendance(student, group, day=day, slot=slot, status=status)


def mark_makeup(student, group, day=None, slot=1):
    return record_attendance(student, group, day=day, slot=slot, status=Attendance.STATUS_MAKEUP)


def _reject(client_id, reason, **extra):
    result = {"client_id": client_id, "outcome": SyncMark.OUTCOME_REJECTED, "reason": reason}
    result.update(extra)
    return result


def sync_marks(items, device=""):
    """Record attendance marks a phone made while it had no server.

    One result per item, always with an outcome of synced, duplicate or rejected.
    Two different phones scanning the same student in the same lesson produce
    different client ids, so the client id alone cannot stop a second row - the
    uniqueness rule on (student, session) does, and the loser is answered
    ``duplicate``.
    """
    results = []
    for item in items or []:
        if not isinstance(item, dict):
            results.append(_reject("", "bad_item"))
            continue
        results.append(_sync_one(item, device))
    return results


def _sync_one(item, device=""):
    client_id = str(item.get("client_id") or "").strip()[:64]
    if not client_id:
        return _reject("", "missing_client_id")

    previous = SyncMark.objects.filter(client_id=client_id).first()
    if previous is not None:
        # The same scan again: the phone never saw our first answer. Nothing new is
        # written, and the answer says so instead of claiming a fresh record.
        return {
            "client_id": client_id,
            "outcome": SyncMark.OUTCOME_DUPLICATE,
            "first_outcome": previous.outcome,
            "attendance_id": previous.attendance_id,
            "replayed": True,
        }

    student_code, group_code = split_card(item.get("card") or item.get("code") or "")
    if not student_code:
        return _reject(client_id, "empty")
    student = Student.objects.filter(code__iexact=student_code).first()
    if student is None:
        return _reject(client_id, "unknown_student", code=student_code)

    if group_code:
        group = Group.objects.filter(code__iexact=group_code).first()
        if group is None:
            return _reject(client_id, "unknown_group", code=group_code)
        if not is_enrolled(student, group):
            return _reject(client_id, "not_enrolled", student=student.name, group=group.name)
    else:
        group = student.group
        if group is None:
            return _reject(client_id, "no_group", student=student.name)

    try:
        day = date.fromisoformat(str(item.get("date") or "")[:10])
    except ValueError:
        return _reject(client_id, "bad_date")
    try:
        slot = int(item.get("slot") or 1)
    except (TypeError, ValueError):
        slot = 1
    if slot < 1 or slot > 9:
        slot = 1

    outcome = SyncMark.OUTCOME_SYNCED
    record = None
    try:
        with transaction.atomic():
            session = session_for(group, day, slot)
            record, created = Attendance.objects.get_or_create(
                student=student,
                session=session,
                defaults={
                    "group": group,
                    "date": day,
                    "time": now_time(),
                    "status": Attendance.STATUS_PRESENT,
                },
            )
            if not created:
                outcome = SyncMark.OUTCOME_DUPLICATE
            SyncMark.objects.create(
                client_id=client_id,
                device=device[:40],
                attendance=record,
                outcome=outcome,
            )
    except IntegrityError:
        # Two phones at once: the other one won the unique rule. Answer duplicate.
        session = session_for(group, day, slot)
        record = Attendance.objects.filter(student=student, session=session).first()
        outcome = SyncMark.OUTCOME_DUPLICATE
        SyncMark.objects.get_or_create(
            client_id=client_id,
            defaults={"device": device[:40], "attendance": record, "outcome": outcome},
        )

    return {
        "client_id": client_id,
        "outcome": outcome,
        "attendance_id": record.pk if record else None,
        "student": student.name,
        "group": group.name,
        "date": day.isoformat(),
        "slot": slot,
    }


def record_makeup(raw_code, day=None, slot=1):
    """Put a student into a lesson he is not enrolled in, as a makeup.

    Same card format as a normal scan; the enrollment check is the only thing
    skipped, and the row is marked as a makeup so reports can tell them apart.
    """
    day = today() if day is None else day
    student_code, group_code = split_card(raw_code)
    if not student_code:
        return {"status": "empty"}
    student = Student.objects.filter(code__iexact=student_code).first()
    if student is None:
        return {"status": "unknown", "code": student_code}
    if not group_code:
        return {"status": "unknown_group", "code": "", "student": student}
    group = Group.objects.filter(code__iexact=group_code).first()
    if group is None:
        return {"status": "unknown_group", "code": group_code, "student": student}
    record, created = record_attendance(
        student, group, day=day, slot=slot, status=Attendance.STATUS_MAKEUP
    )
    return {
        "status": "ok" if created else "already",
        "student": student,
        "group": group,
        "record": record,
    }
