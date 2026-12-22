from django import forms

from center.models.center import Center
from center.models.stage import Stage
from center.theme import logo as theme_logo
from center.theme import palette as theme_palette

class CenterForm(forms.ModelForm):
    class Meta:
        model = Center
        fields = ["name", "owner", "currency", "phone_code", "code_start", "api_base"]
        widgets = {"code_start": forms.NumberInput(attrs={"min": 1})}


class StageForm(forms.ModelForm):
    class Meta:
        model = Stage
        fields = ["name", "sort"]


class AppearanceForm(forms.ModelForm):
    """The center's own look: palette, the two brand colours, and the logo."""

    palette = forms.ChoiceField(label="لوحة الألوان", required=False)
    color_primary = forms.CharField(label="اللون الأساسي", required=False, max_length=7)
    color_accent = forms.CharField(label="اللون التاني", required=False, max_length=7)
    color_surface = forms.CharField(label="لون الكروت", required=False, max_length=7)
    color_background = forms.CharField(label="لون خلفية الصفحة", required=False, max_length=7)
    logo = forms.FileField(label="لوجو السنتر", required=False)
    remove_logo = forms.BooleanField(label="امسح اللوجو", required=False)

    class Meta:
        model = Center
        fields = ["palette", "color_primary", "color_accent", "color_surface", "color_background"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["palette"].choices = [("", "لوحة جاهزة")] + [
            (key, value["label"]) for key, value in theme_palette.PALETTES.items()
        ] + [("custom", "ألواني أنا")]
        self.fields["palette"].initial = self.instance.palette or theme_palette.DEFAULT_PALETTE

    def clean(self):
        data = super().clean()
        palette_name = (data.get("palette") or "").strip()
        if palette_name and palette_name != "custom":
            preset = theme_palette.PALETTES.get(palette_name)
            if preset is None:
                raise forms.ValidationError("لوحة الألوان دي مش موجودة.")
            data["color_primary"] = preset["primary"]
            data["color_accent"] = preset["accent"]
            data["color_surface"] = preset["surface"]
            data["color_background"] = preset["background"]
        else:
            palette_name = "custom"
            current = theme_palette.for_center(self.instance)
            data["color_primary"] = (data.get("color_primary") or current.primary).strip()
            data["color_accent"] = (data.get("color_accent") or current.accent).strip()
            data["color_surface"] = (data.get("color_surface") or current.surface).strip()
            data["color_background"] = (data.get("color_background") or current.background).strip()
        problems = theme_palette.check(
            data["color_primary"], data["color_accent"], data["color_surface"], data["color_background"]
        )
        for problem in problems:
            self.add_error(None, problem["message"])
        data["palette"] = palette_name
        upload = data.get("logo")
        if upload is not None:
            for message in theme_logo.problems(upload):
                self.add_error("logo", message)
        return data
