from django.apps import AppConfig


class VideoConfig(AppConfig):
    name = "video"
    label = "video"
    verbose_name = "video"

    def ready(self):
        from . import signals  # noqa: F401  (registers the signal handlers)
