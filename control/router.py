"""The control tables live in the control file; everything else in a center's own file."""
from control import current

CONTROL_LABEL = "control"
CONTROL_ALIAS = "control"


class ControlRouter:
    """Routes by app label. The per-center alias is added later, on top of this."""

    def db_for_read(self, model, **hints):
        if model._meta.app_label == CONTROL_LABEL:
            return CONTROL_ALIAS
        return current.get_alias()

    def db_for_write(self, model, **hints):
        if model._meta.app_label == CONTROL_LABEL:
            return CONTROL_ALIAS
        return current.get_alias()

    def allow_relation(self, obj1, obj2, **hints):
        labels = {obj1._meta.app_label, obj2._meta.app_label}
        if CONTROL_LABEL in labels:
            return labels == {CONTROL_LABEL}
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label == CONTROL_LABEL:
            return db == CONTROL_ALIAS
        return db != CONTROL_ALIAS
