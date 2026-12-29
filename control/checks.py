"""A loud word when the search runs without its optional helper.

The fallback is deliberate and the app works without it, but it must never be a
silent difference: every manage.py run says which path the search is on.
"""
from django.core.checks import Warning
from django.core.checks import register


@register()
def search_backend(app_configs, **kwargs):
    from control import search

    if search.H3_AVAILABLE:
        return []
    return [
        Warning(
            search.backend_note(),
            hint="مش لازم تعمل حاجة: البحث شغال بالحساب العادي. لو عايز h3، شيل المنع "
                 "عن ملفاتها أو نزّلها تاني على جهاز تسمح بيه.",
            id="control.W001",
        )
    ]
