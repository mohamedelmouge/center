from django.db import models


class Stage(models.Model):
    name = models.CharField("المرحلة", max_length=80)
    sort = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ("sort", "id")
        verbose_name = "مرحلة"
        verbose_name_plural = "المراحل"

    def __str__(self):
        return self.name
