from django.apps import AppConfig


class ControlConfig(AppConfig):
    name = "control"
    label = "control"
    verbose_name = "إدارة السناتر"

    def ready(self):
        from control import checks  # noqa: F401 - registers the search warning
