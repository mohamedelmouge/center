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


LABELS = _load()

# The code each model uses today, next to the number it will be stored as.
NUMBERS = {}


def _build_numbers():
    from django.apps import apps as django_apps

    numbers = {}
    for model in django_apps.get_models():
        for field in model._meta.fields:
            choices = list(getattr(field, "choices", None) or [])
            if not choices:
                continue
            kind = f"{model._meta.app_label}.{model._meta.model_name}.{field.name}"
            numbers[kind] = {code: index + 1 for index, (code, _label) in enumerate(choices)}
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
