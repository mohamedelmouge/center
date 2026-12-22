from django import forms

from printing.models.printer import Printer


class PrinterForm(forms.ModelForm):
    class Meta:
        model = Printer
        fields = ["name", "host", "port", "protocol", "path", "is_default", "document_type", "active"]
        widgets = {
            "host": forms.TextInput(attrs={"dir": "ltr", "placeholder": "192.168.1.50"}),
            "port": forms.NumberInput(attrs={"min": 1, "max": 65535, "dir": "ltr"}),
            "path": forms.TextInput(attrs={"dir": "ltr", "placeholder": "/ipp/print"}),
        }

    def clean(self):
        data = super().clean()
        protocol = data.get("protocol")
        port = data.get("port")
        if protocol == Printer.PROTOCOL_RAW and port in (None, 631):
            data["port"] = 9100
        if not data.get("port"):
            data["port"] = 631 if protocol != Printer.PROTOCOL_RAW else 9100
        return data
