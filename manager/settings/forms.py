from django import forms

from center.models.center import Center
from center.models.center import Stage

class CenterForm(forms.ModelForm):
    class Meta:
        model = Center
        fields = ["name", "owner", "currency", "phone_code", "code_start", "api_base"]
        widgets = {"code_start": forms.NumberInput(attrs={"min": 1})}


class StageForm(forms.ModelForm):
    class Meta:
        model = Stage
        fields = ["name", "sort"]
