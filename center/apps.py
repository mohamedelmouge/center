from django.apps import AppConfig


class CenterConfig(AppConfig):
    name = "center"
    label = "center"
    verbose_name = "center"

    def ready(self):
        from center import db_guard
        from center import security
        from center import labels
        from center.services import cache
        from django.apps import apps
        from django.core.checks import register
        from django.db.models.signals import post_delete
        from django.db.models.signals import post_save

        def watch(model):
            # A write to a table a screen counts from makes the kept numbers stale.
            for signal, tag in ((post_save, "save"), (post_delete, "delete")):
                signal.connect(
                    cache.bump,
                    sender=model,
                    dispatch_uid=f"center-cache-{tag}-{model._meta.label_lower}",
                )

        # Every table a screen counts from: a write to one of them drops the
        # numbers that were kept.
        apps.lazy_model_operation(
            lambda *models: [watch(model) for model in models],
            ("student", "student"),
            ("student", "enrollment"),
            ("groupe", "group"),
            ("attendance", "attendance"),
            ("payment", "payment"),
            ("payment", "subscription"),
            ("exam", "exam"),
            ("exam", "grade"),
            ("teacher", "teacher"),
            ("money", "expense"),
            ("money", "revenue"),
            ("center", "reference"),
        )

        db_guard.connect()
        register(db_guard.check_for_legacy_database)
        register(security.check_network_with_public_key)
        # A closed set with no word stops the app at startup instead of showing
        # a bare number on a screen later.
        labels.validate()
