from django import forms

from printing.models.printer import DOCUMENT_NUMBERS
from printing.models.printer import PROTOCOL_NUMBERS
from printing.models.printer import Printer


class PrinterForm(forms.ModelForm):
    # The page posts the word ("raw", "card"); the row stores the number.
    protocol = forms.TypedChoiceField(
        label="النوع", choices=[], coerce=lambda value: PROTOCOL_NUMBERS.get(str(value), value)
    )
    document_type = forms.TypedChoiceField(
        label="نوع المستند", choices=[], required=False,
        coerce=lambda value: DOCUMENT_NUMBERS.get(str(value)) if value not in ("", None) else Printer.ANY,
        empty_value=Printer.ANY,
    )

    class Meta:
        model = Printer
        fields = ["name", "host", "port", "protocol", "path", "is_default", "document_type", "active"]
        widgets = {
            "host": forms.TextInput(attrs={"dir": "ltr", "placeholder": "192.168.1.50"}),
            "port": forms.NumberInput(attrs={"min": 1, "max": 65535, "dir": "ltr"}),
            "path": forms.TextInput(attrs={"dir": "ltr", "placeholder": "/ipp/print"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["protocol"].choices = [
            (Printer.PROTOCOL_CODES[number], label) for number, label in Printer.PROTOCOLS
        ]
        self.fields["document_type"].choices = [("", "أي مستند")] + [
            (Printer.DOCUMENT_CODES[number], label)
            for number, label in Printer.DOCUMENTS
            if number != Printer.ANY
        ]

    def clean(self):
        data = super().clean()
        protocol = data.get("protocol")
        port = data.get("port")
        if protocol == Printer.PROTOCOL_RAW and port in (None, 631):
            data["port"] = 9100
        if not data.get("port"):
            data["port"] = 631 if protocol != Printer.PROTOCOL_RAW else 9100
        return data
