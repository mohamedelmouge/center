from django.apps import AppConfig


class PrintingConfig(AppConfig):
    name = "printing"
    verbose_name = "الطبع"

    def ready(self):
        from printing import checks  # noqa: F401 - registers the reordering warning
