"""One dictionary for the closed sets: numbers in the database, words on screen.

A status, a kind, a stage - anything whose values never change from inside the
app - lives in ``center/labels.json`` as number -> word. The database stores the
number, and every screen, report, export and app reads the word from here.

The file is checked at startup: a code that has no number, or a number with no
word, stops the app instead of showing a bare number to anyone.
"""
import json
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

PATH = Path(__file__).with_name("labels.json")


def _load():
    try:
        raw = PATH.read_text(encoding="utf-8")
    except FileNotFoundError:  # pragma: no cover - the file ships with the app
        raise ImproperlyConfigured("center/labels.json مش موجود")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ImproperlyConfigured(f"center/labels.json مش JSON صحيح: {exc}")
    if not isinstance(data, dict) or not data:
        raise ImproperlyConfigured("center/labels.json فاضي")
    for kind, values in data.items():
        if not isinstance(values, dict) or not values:
            raise ImproperlyConfigured(f"center/labels.json: {kind} مفيهوش قيم")
        seen = set()
        for number, word in values.items():
            if not str(number).isdigit():
                raise ImproperlyConfigured(f"center/labels.json: {kind} فيه مفتاح مش رقم: {number}")
            if int(number) in seen:
                raise ImproperlyConfigured(f"center/labels.json: {kind} فيه رقم مكرر: {number}")
            seen.add(int(number))
            if not str(word or "").strip():
                raise ImproperlyConfigured(f"center/labels.json: {kind} فيه رقم من غير كلام: {number}")
    return data


# Every model field that offers a closed set, and the set it reads its words
# from. The set's name is the concept, not the model path, because apps and
# models move and a stored number must keep its meaning.
FIELD_KINDS = {
    "api.device.status": "device_status",
    "attendance.attendance.status": "attendance_status",
    "payment.payment.kind": "payment_kind",
    "exam.exam.mode": "exam_mode",
    "exam.question.kind": "question_kind",
    "exam.attempt.status": "attempt_status",
    "printing.printjob.status": "print_job_status",
    "printing.printer.protocol": "printer_protocol",
    "printing.printer.document_type": "printer_document",
    "video.video.source": "video_source",
    "comments.comment.entity": "comment_entity",
    "comments.comment.author_role": "comment_author_role",
    "announcement.announcement.audience": "announcement_audience",
    "accounts.accountrequest.role": "account_request_role",
    "accounts.accountrequest.status": "account_request_status",
    "announcement.announcement.status": "announcement_status",
    "accounts.loginevent.role": "login_role",
    "control.centerrequest.state": "request_state",
    "control.enrollmentrequest.state": "request_state",
    "accounts.loginevent.result": "login_result",
    "money.category.kind": "money_kind",
    "center.notice.kind": "notice_kind",
    "attendance.syncmark.outcome": "sync_outcome",
    "groupe.group.school_stage": "school_stage",
    "student.student.school_stage": "school_stage",
}

LABELS = _load()

# The code each model uses today, next to the number it will be stored as.
NUMBERS = {}


def check_shape(data):
    """The file's shape, checked on its own so a test can feed it anything.

    One object per set, number -> word, numbers 1..n with no gaps, no word used
    twice inside one set, and the sets themselves in alphabetical order.
    """
    if not isinstance(data, dict) or not data:
        raise ImproperlyConfigured("center/labels.json لازم يكون كائن فيه مجموعات")
    kinds = list(data)
    if kinds != sorted(kinds):
        raise ImproperlyConfigured("center/labels.json: المجموعات لازم تكون مرتّبة أبجدياً")
    for kind, values in data.items():
        if not isinstance(values, dict) or not values:
            raise ImproperlyConfigured(f"center/labels.json: {kind} لازم يكون رقم -> كلام")
        numbers = []
        for number, word in values.items():
            if not str(number).isdigit():
                raise ImproperlyConfigured(f"center/labels.json: {kind} فيه مفتاح مش رقم: {number}")
            numbers.append(int(number))
            if not str(word or "").strip():
                raise ImproperlyConfigured(f"center/labels.json: {kind} فيه رقم من غير كلام: {number}")
        if numbers != list(range(1, len(numbers) + 1)):
            raise ImproperlyConfigured(f"center/labels.json: {kind} أرقامه مش 1..{len(numbers)} بالترتيب")
        words = [str(word).strip() for word in values.values()]
        if len(set(words)) != len(words):
            raise ImproperlyConfigured(f"center/labels.json: {kind} فيه كلمتين متكررين")
    return True


def _build_numbers():
    from django.apps import apps as django_apps

    numbers = {}
    seen = set()
    for model in django_apps.get_models():
        for field in model._meta.fields:
            choices = list(getattr(field, "choices", None) or [])
            if not choices:
                continue
            path = f"{model._meta.app_label}.{model._meta.model_name}.{field.name}"
            kind = FIELD_KINDS.get(path)
            if kind is None:
                raise ImproperlyConfigured(f"center/labels.py: مفيش مجموعة للقيم {path}")
            seen.add(path)
            numbers[kind] = {code: index + 1 for index, (code, _label) in enumerate(choices)}
    for path in FIELD_KINDS:
        if path not in seen:
            raise ImproperlyConfigured(f"center/labels.py: {path} مش موجود في الموديلات")
    NUMBERS.update(numbers)


def _kind_of(value):
    return str(value).strip()


def number(kind, code):
    """The number a closed-set code is stored as."""
    try:
        return NUMBERS[kind][code]
    except KeyError:
        raise ImproperlyConfigured(f"مفيش رقم للقيمة {code} في {kind}")


def label(kind, value):
    """The word for a stored number (or for a code the app still passes)."""
    values = LABELS.get(_kind_of(kind))
    if values is None:
        raise ImproperlyConfigured(f"center/labels.json: مفيش مجموعة اسمها {kind}")
    key = str(value).strip()
    if key in values:
        return values[key]
    codes = NUMBERS.get(kind) or {}
    if key in codes:
        return values[str(codes[key])]
    raise ImproperlyConfigured(f"center/labels.json: مفيش معنى للقيمة {value} في {kind}")


def choices(kind):
    """The (number, word) pairs a model field offers, read from the dictionary."""
    values = LABELS.get(kind)
    if not values:
        raise ImproperlyConfigured(f"center/labels.json: مفيش مجموعة اسمها {kind}")
    return [(int(number), word) for number, word in sorted(values.items(), key=lambda row: int(row[0]))]


def validate():
    """Every closed set a model offers has a number and a word."""
    check_shape(LABELS)
    _build_numbers()
    missing = []
    for kind, codes in NUMBERS.items():
        values = LABELS.get(kind)
        if not values:
            missing.append(kind)
            continue
        for code, number_value in codes.items():
            if str(number_value) not in values:
                missing.append(f"{kind}:{code}")
    if missing:
        raise ImproperlyConfigured(
            "center/labels.json ناقص: " + ", ".join(missing[:10])
        )
    return True
