"""Which center's file this request is working on.

The path names the center (`/c/<slug>/...`), the middleware puts its alias here,
and the router sends every non-control query to that alias. A thread-local keeps
two requests from different centers out of each other's way.
"""
import threading

_state = threading.local()


def set_alias(alias):
    _state.alias = alias


def get_alias():
    return getattr(_state, "alias", None)


def clear():
    _state.alias = None
