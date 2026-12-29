"""A loud word when the PDF is reordered by our own code instead of python-bidi.

The fallback is deliberate and prints the same, but a machine running it should
not be a silent difference: every manage.py run says which path is in use.
"""
from django.core.checks import Warning
from django.core.checks import register


@register()
def bidi_backend(app_configs, **kwargs):
    from printing import pdf

    if pdf.BIDI_BACKEND == "native":
        return []
    return [
        Warning(
            pdf.bidi_note(),
            hint="مش لازم تعمل حاجة: الـPDF بيطلع بنفس الترتيب. لو عايز المكتبة، شيل المنع "
                 "عن ملفات python-bidi على الجهاز.",
            id="printing.W001",
        )
    ]
