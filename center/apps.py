from django.apps import AppConfig


class CenterConfig(AppConfig):
    name = "center"
    label = "center"
    verbose_name = "center"

    def ready(self):
        from center import db_guard
        from center import labels
        from django.core.checks import register

        db_guard.connect()
        register(db_guard.check_for_legacy_database)
        # A closed set with no word stops the app at startup instead of showing
        # a bare number on a screen later.
        labels.validate()
