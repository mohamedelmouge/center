"""A small kept-in-memory store for numbers that change rarely.

A screen that shows thirty rows should not ask the database the same question
thirty times, and the dashboard should not count the whole center on every
render. Values are kept under a generation number: any write to a table a
screen reads bumps the generation, so the next read rebuilds instead of showing
a number that is already out of date.

Nothing here decides what a number means - it only remembers what a builder
returned until something changes.
"""

from django.core.cache import cache
from django.db import connection

GENERATION_KEY = "center:generation"
# Old generations are dropped on their own after this long, so the store does
# not grow with every write.
KEEP_SECONDS = 3600


def generation():
    """The number every kept value is filed under."""
    return cache.get(GENERATION_KEY) or 0


def bump(sender=None, **kwargs):
    """A write makes every kept value stale; the next read rebuilds it."""
    try:
        cache.incr(GENERATION_KEY)
    except ValueError:
        cache.set(GENERATION_KEY, 1, None)


def remember(key, builder):
    """``builder()``, kept until the next write to the tables it reads.

    Inside a transaction the value is not kept: a write that gets rolled back
    must not leave a number behind that the database no longer agrees with.
    """
    if connection.in_atomic_block:
        return builder()
    full = f"center:{generation()}:{key}"
    value = cache.get(full)
    if value is None:
        value = builder()
        cache.set(full, value, KEEP_SECONDS)
    return value


def forget():
    """Drop everything kept, for a test that wants a clean start."""
    cache.clear()
