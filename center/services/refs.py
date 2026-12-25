"""The words of the calendar, read once and kept in process.

Weekdays and month names are rows the center can rename, so they stay in the
database. But a list of thirty rows asks for the same word thirty times, so the
words of one kind are read in one query and kept until someone edits them.
"""

from center.services.cache import remember


def _read(kind):
    from center.models.reference import Reference

    return {
        str(key): label
        for key, label in Reference.objects.filter(kind=kind).values_list("key", "label")
    }


def labels(kind):
    """{key: word} for one kind of reference row."""
    return remember(f"reference:{kind}", lambda: _read(kind))


def label(kind, key, default=""):
    """The word for one key, or ``default`` when the center has no such row."""
    return labels(kind).get(str(key), default)
