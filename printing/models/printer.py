from django.db import models


class Printer(models.Model):
    """A printer on the center's own network.

    Printing goes straight from the server to the printer, so the center needs
    no print dialog and no computer in the middle. IPP is what modern network
    printers speak; the raw port is the older JetDirect style that cheap
    network printers still use.
    """

    PROTOCOL_IPP = "ipp"
    PROTOCOL_RAW = "raw"
    PROTOCOLS = [
        (PROTOCOL_IPP, "IPP (طابعة شبكة حديثة)"),
        (PROTOCOL_RAW, "RAW 9100 (طابعة شبكة قديمة)"),
    ]

    ANY = ""
    DOCUMENTS = [
        (ANY, "أي مستند"),
        ("receipt", "إيصال"),
        ("invoice", "فاتورة"),
        ("report", "تقرير"),
        ("card", "كارت طالب"),
    ]

    name = models.CharField("اسم الطابعة", max_length=80)
    host = models.CharField("العنوان", max_length=120, help_text="IP أو اسم الجهاز على الشبكة")
    port = models.PositiveIntegerField("البورت", default=631)
    protocol = models.CharField("النوع", max_length=10, choices=PROTOCOLS, default=PROTOCOL_IPP)
    path = models.CharField("مسار IPP", max_length=120, default="/ipp/print", blank=True)
    is_default = models.BooleanField("الافتراضية", default=False)
    document_type = models.CharField(
        "نوع المستند", max_length=20, choices=DOCUMENTS, default=ANY, blank=True,
        help_text="اتركه فاضي لو الطابعة لأي مستند. تحدد بعدين: الإيصالات على الصغيرة والفواتير على A4.",
    )
    active = models.BooleanField("مفعّلة", default=True)
    last_ok_at = models.DateTimeField("آخر طباعة ناجحة", null=True, blank=True)
    last_error = models.TextField("آخر خطأ", blank=True)

    class Meta:
        verbose_name = "طابعة"
        verbose_name_plural = "الطابعات"
        ordering = ["-is_default", "name"]

    def __str__(self):
        return self.name or self.host

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            Printer.objects.exclude(pk=self.pk).update(is_default=False)

    @property
    def uri(self):
        return "ipp://%s:%d%s" % (self.host, self.port, self.path or "/ipp/print")

    @classmethod
    def for_document(cls, document_type=""):
        """The printer to use for this kind of document."""
        if document_type:
            chosen = cls.objects.filter(active=True, document_type=document_type).first()
            if chosen is not None:
                return chosen
        chosen = cls.objects.filter(active=True, is_default=True).first()
        if chosen is not None:
            return chosen
        return cls.objects.filter(active=True).first()
