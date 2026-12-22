"""The center's colours, in one place.

Every screen and both phone apps take their colours from here: a palette is a
small set of roles (primary, accent, surface, background) and the rest of the
colours are derived from them, so nothing else in the project may hard-code a
colour. A manager picks a ready-made palette or three custom colours; whichever
he picks has to pass a readability check, so he cannot make the app unreadable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


# A soft set: muted surfaces, one clear colour for actions, nothing saturated.
PALETTES = {
    "calm-blue": {"label": "أزرق هادي", "primary": "#3b5b8c", "accent": "#5b7fb9", "surface": "#ffffff", "background": "#f4f5f7"},
    "sage": {"label": "أخضر مريمي", "primary": "#3f6b57", "accent": "#5c8a71", "surface": "#fdfdfb", "background": "#f3f5f2"},
    "clay": {"label": "طيني", "primary": "#8a5a44", "accent": "#a4715a", "surface": "#fffdfb", "background": "#f6f2ee"},
    "plum": {"label": "برقوقي", "primary": "#5f4a6d", "accent": "#8d76a0", "surface": "#fdfcfe", "background": "#f5f2f7"},
    "slate": {"label": "رمادي هادي", "primary": "#44515c", "accent": "#6f8291", "surface": "#ffffff", "background": "#f4f6f7"},
}

DEFAULT_PALETTE = "calm-blue"

# Text colours are fixed: only the surfaces and the two brand colours move.
TEXT = "#1b2430"
MUTED = "#616c7a"
MIN_RATIO = 4.5          # WCAG AA for ordinary text
MIN_LARGE_RATIO = 3.0    # WCAG AA for large text and for the brand colour as a rule

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


@dataclass(frozen=True)
class Palette:
    name: str
    primary: str
    accent: str
    surface: str
    background: str

    @property
    def label(self):
        return PALETTES.get(self.name, {}).get("label", "مخصص")

    def as_dict(self):
        return {
            "name": self.name,
            "label": self.label,
            "primary": self.primary,
            "accent": self.accent,
            "surface": self.surface,
            "background": self.background,
        }


def _channels(colour):
    value = colour.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _luminance(colour):
    def channel(raw):
        part = raw / 255.0
        return part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4

    r, g, b = _channels(colour)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(first, second):
    """The WCAG contrast ratio between two colours, from 1 to 21."""
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def mix(colour, other, weight):
    """``weight`` parts of ``colour`` mixed with the rest of ``other``."""
    keep = max(0.0, min(1.0, weight))
    a, b = _channels(colour), _channels(other)
    return "#%02x%02x%02x" % tuple(
        round(a[i] * keep + b[i] * (1 - keep)) for i in range(3)
    )


def check(primary, accent, surface, background):
    """What is wrong with these colours, as a list of problems. Empty is good.

    The rules are the ones a person would notice: text on the page has to be
    readable, the main colour has to stand out from what it sits on, and the
    two brand colours must be distinguishable from each other.
    """
    problems = []
    for name, value in (("primary", primary), ("accent", accent), ("surface", surface), ("background", background)):
        if not value or not HEX.match(str(value)):
            problems.append({"field": name, "message": "اللون لازم يكون بصيغة #RRGGBB"})
    if problems:
        return problems
    if contrast(TEXT, surface) < MIN_RATIO:
        problems.append({"field": "surface", "message": "لون الخلفية فاتح أو غامق أوي: النص مش مقروء عليه"})
    if contrast(TEXT, background) < MIN_RATIO:
        problems.append({"field": "background", "message": "خلفية الصفحة مش مخليّة النص مقروء"})
    if contrast(primary, surface) < MIN_LARGE_RATIO:
        problems.append({"field": "primary", "message": "اللون الأساسي قريب أوي من خلفية الكروت"})
    if contrast(primary, background) < MIN_LARGE_RATIO:
        problems.append({"field": "primary", "message": "اللون الأساسي قريب أوي من خلفية الصفحة"})
    if contrast(accent, surface) < MIN_LARGE_RATIO:
        problems.append({"field": "accent", "message": "اللون التاني قريب أوي من خلفية الكروت"})
    if contrast(primary, accent) < 1.35:
        problems.append({"field": "accent", "message": "اللونين قريبين من بعض أوي: مش هيبانوا كلمتين مختلفتين"})
    return problems


def for_center(center):
    """The palette saved on the tenant, falling back to the default one."""
    name = getattr(center, "palette", "") or DEFAULT_PALETTE
    preset = PALETTES.get(name)
    if preset:
        return Palette(name, preset["primary"], preset["accent"], preset["surface"], preset["background"])
    return Palette(
        "custom",
        getattr(center, "color_primary", "") or PALETTES[DEFAULT_PALETTE]["primary"],
        getattr(center, "color_accent", "") or PALETTES[DEFAULT_PALETTE]["accent"],
        getattr(center, "color_surface", "") or PALETTES[DEFAULT_PALETTE]["surface"],
        getattr(center, "color_background", "") or PALETTES[DEFAULT_PALETTE]["background"],
    )


def css_variables(palette):
    """Every colour the stylesheets use, as CSS custom properties."""
    soft = mix(palette.surface, palette.background, 0.45)
    return {
        "--bg": palette.background,
        "--surface": palette.surface,
        "--surface-2": soft,
        "--border": mix(palette.background, TEXT, 0.86),
        "--border-strong": mix(palette.background, TEXT, 0.74),
        "--text": TEXT,
        "--muted": MUTED,
        "--accent": palette.primary,
        "--accent-weak": mix(palette.primary, palette.surface, 0.10),
        "--accent-2": palette.accent,
        "--on-accent": "#ffffff",
        "--on-accent-soft": mix("#ffffff", palette.primary, 0.82),
        "--accent-2-weak": mix(palette.accent, palette.surface, 0.12),
        "--radius": "14px",
        "--radius-sm": "10px",
        "--shadow": "0 1px 2px rgba(27, 36, 48, .04), 0 6px 18px rgba(27, 36, 48, .05)",
        "--shadow-soft": "0 1px 1px rgba(27, 36, 48, .03), 0 10px 28px rgba(27, 36, 48, .06)",
    }


def css_text(palette):
    """The variables as one CSS block, for the page head and the apps."""
    body = "".join("%s:%s;" % (key, value) for key, value in css_variables(palette).items())
    return ":root{%s}" % body
