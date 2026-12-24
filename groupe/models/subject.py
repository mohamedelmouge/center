from django.db import models
from django.db import IntegrityError


class Subject(models.Model):
    """The name of a subject, kept once.

    A center teaches رياضيات to three stages; the word is one row here and every
    class points at it by number, so the name is never written into a class row.
    """

    name = models.CharField("اسم المادة", max_length=120, unique=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "مادة"
        verbose_name_plural = "المواد"

    def __str__(self):
        return self.name

    @classmethod
    def for_name(cls, name):
        """The subject with this name, created once and reused after that."""
        text = " ".join(str(name or "").split())
        if not text:
            raise ValueError("اكتب اسم المادة")
        row = cls.objects.filter(name__iexact=text).first()
        if row is not None:
            return row
        try:
            return cls.objects.create(name=text)
        except IntegrityError:
            # two requests added the same name at once: the other one won
            return cls.objects.get(name__iexact=text)
