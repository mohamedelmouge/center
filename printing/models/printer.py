from django.db import models

from center import labels

# Numbers in the database; the words come from center/labels.json.
PROTOCOL_IPP = 1
PROTOCOL_RAW = 2
PROTOCOLS = labels.choices("printer_protocol")
PROTOCOL_CODES = {PROTOCOL_IPP: "ipp", PROTOCOL_RAW: "raw"}
PROTOCOL_NUMBERS = {code: number for number, code in PROTOCOL_CODES.items()}

ANY = 1
DOCUMENTS = labels.choices("printer_document")
DOCUMENT_CODES = dict(zip([1, 2, 3, 4, 5], ["any", "receipt", "invoice", "report", "card"]))
DOCUMENT_NUMBERS = {code: number for number, code in DOCUMENT_CODES.items()}


class Printer(models.Model):
    """A printer on the center's own network.

    Printing goes straight from the server to the printer, so the center needs
    no print dialog and no computer in the middle. IPP is what modern network
    printers speak; the raw port is the older JetDirect style that cheap
    network printers still use.
    """

    PROTOCOL_IPP = PROTOCOL_IPP
    PROTOCOL_RAW = PROTOCOL_RAW
    PROTOCOLS = PROTOCOLS
    PROTOCOL_CODES = PROTOCOL_CODES
    PROTOCOL_NUMBERS = PROTOCOL_NUMBERS
    ANY = ANY
    DOCUMENTS = DOCUMENTS
    DOCUMENT_CODES = DOCUMENT_CODES
    DOCUMENT_NUMBERS = DOCUMENT_NUMBERS

    name = models.CharField("اسم الطابعة", max_length=80)
    host = models.CharField("العنوان", max_length=120, help_text="IP أو اسم الجهاز على الشبكة")
    port = models.PositiveIntegerField("البورت", default=631)
    protocol = models.PositiveSmallIntegerField("النوع", choices=PROTOCOLS, default=PROTOCOL_IPP)
    path = models.CharField("مسار IPP", max_length=120, default="/ipp/print", blank=True)
    is_default = models.BooleanField("الافتراضية", default=False)
    document_type = models.PositiveSmallIntegerField(
        "نوع المستند", choices=DOCUMENTS, default=ANY, blank=True,
        help_text="اتركه فاضي لو الطابعة لأي مستند. تحدد بعدين: الإيصالات على الصغيرة والفواتير على A4.",
    )
    active = models.BooleanField("مفعّلة", default=True)
    last_ok_at = models.DateTimeField("آخر طباعة ناجحة", null=True, blank=True)
    last_error = models.TextField("آخر خطأ", blank=True)

    class Meta:
        verbose_name = "طابعة"
        verbose_name_plural = "الطابعات"
        ordering = ["-is_default", "name"]

    def __init__(self, *args, **kwargs):
        for field, numbers in (("protocol", PROTOCOL_NUMBERS), ("document_type", DOCUMENT_NUMBERS)):
            value = kwargs.get(field)
            if isinstance(value, str):
                kwargs[field] = numbers.get(value.strip(), kwargs.get(field))
        super().__init__(*args, **kwargs)

    @property
    def protocol_code(self):
        return PROTOCOL_CODES.get(self.protocol, "")

    @property
    def document_code(self):
        return DOCUMENT_CODES.get(self.document_type, "")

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
        wanted = DOCUMENT_NUMBERS.get(str(document_type).strip(), document_type)
        if wanted:
            chosen = cls.objects.filter(active=True, document_type=wanted).first()
            if chosen is not None:
                return chosen
        chosen = cls.objects.filter(active=True, is_default=True).first()
        if chosen is not None:
            return chosen
        return cls.objects.filter(active=True).first()
