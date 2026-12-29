"""Right-to-left reordering in plain Python, with no compiled extension.

A PDF draws glyphs one after another, left to right. Arabic letters are shaped
into their joined forms by arabic-reshaper, but their *order* still has to be
turned around, and the Latin words and numbers inside an Arabic line have to
keep their own order while they travel with it. That is what this module does.

It is not the full Unicode Bidirectional Algorithm. It covers what a receipt, a
card and a report actually contain: Arabic (and Hebrew) runs, Latin words,
numbers, spaces, punctuation and brackets, in a line whose base direction is
decided by the first strong character. It is used when the ``python-bidi``
package cannot load - on a Windows machine whose Application Control policy
blocks its compiled module, for example - so the app still prints correctly.
"""
from __future__ import annotations

# Arabic, Arabic Supplement/Extended, presentation forms, and Hebrew.
RTL_RANGES = (
    (0x0590, 0x05FF),
    (0x0600, 0x06FF),
    (0x0700, 0x074F),
    (0x0750, 0x077F),
    (0x0780, 0x07BF),
    (0x08A0, 0x08FF),
    (0xFB1D, 0xFB4F),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)

MIRRORED = {
    "(": ")", ")": "(",
    "[": "]", "]": "[",
    "{": "}", "}": "{",
    "<": ">", ">": "<",
    "«": "»", "»": "«",
}

# A number is a run of digits with the separators that sit *inside* it, so
# "1.5" and "1,500" stay one piece and are never turned around.
NUMBER_SEPARATORS = ".,:/٫٬-"

RTL = "r"
LTR = "l"
NUMBER = "d"
NEUTRAL = "n"


def _is_rtl(char):
    point = ord(char)
    return any(start <= point <= end for start, end in RTL_RANGES)


def _is_digit(char):
    return char.isdigit()


def _kind(char):
    if _is_rtl(char):
        return RTL
    if _is_digit(char):
        return NUMBER
    if char.isalpha() or char.isascii() and char.isalnum():
        return LTR
    return NEUTRAL


def _tokens(text):
    """Split into tokens: rtl runs, latin runs, numbers, and single neutrals."""
    tokens = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        kind = _kind(char)
        if kind == NUMBER:
            end = index + 1
            while end < length:
                nxt = text[end]
                if _is_digit(nxt):
                    end += 1
                elif nxt in NUMBER_SEPARATORS and end + 1 < length and _is_digit(text[end + 1]):
                    end += 2
                else:
                    break
            tokens.append([NUMBER, text[index:end]])
            index = end
            continue
        if kind in (RTL, LTR):
            end = index + 1
            while end < length and _kind(text[end]) == kind:
                end += 1
            tokens.append([kind, text[index:end]])
            index = end
            continue
        tokens.append([NEUTRAL, char])
        index += 1
    return tokens


def base_direction(text):
    """'r' when the line is Arabic (or Hebrew), 'l' otherwise."""
    for char in text:
        kind = _kind(char)
        if kind == RTL:
            return RTL
        if kind == LTR:
            return LTR
    return LTR


def _resolve_neutrals(tokens, base):
    """A neutral takes the direction of the text around it, or the line's own.

    Numbers count as right-to-left here: that is what keeps the space between
    "400" and "جنيه" on the Arabic side of the line.
    """
    resolved = []
    index = 0
    while index < len(tokens):
        kind, text = tokens[index]
        if kind != NEUTRAL:
            resolved.append([kind, text])
            index += 1
            continue
        end = index
        while end < len(tokens) and tokens[end][0] == NEUTRAL:
            end += 1
        before = _kind_before(resolved)
        after = _kind_after(tokens[end:])
        direction = _between(before, after, base)
        resolved.append([direction, "".join(token[1] for token in tokens[index:end])])
        index = end
    return resolved


def _kind_before(tokens):
    """The kind of the nearest token to the left of a neutral run."""
    for kind, _text in reversed(tokens):
        if kind in (RTL, LTR, NUMBER):
            return kind
    return ""


def _kind_after(tokens):
    """The kind of the nearest token to the right of a neutral run."""
    for kind, _text in tokens:
        if kind in (RTL, LTR, NUMBER):
            return kind
    return ""


def _between(before, after, base):
    """Which way a neutral run between these two goes.

    A number is not a direction of its own: the space in "400 جنيه" belongs to
    the Arabic side, and the "#" in the code "1001#G1" belongs to the Latin
    side, so a number takes the direction of whatever it sits next to.
    """
    if not before and not after:
        return base
    if not before:
        return RTL if after == RTL else LTR
    if not after:
        return RTL if before == RTL else LTR
    if before == after:
        return RTL if before == RTL else LTR
    if base == LTR and before == NUMBER:
        # A Latin line keeps its own punctuation where it is: "Math 101 - رياضيات"
        # must not have its dash pulled into the Arabic piece.
        return LTR
    if before == NUMBER:
        return RTL if after == RTL else LTR
    if after == NUMBER:
        return RTL if before == RTL else LTR
    return base


def _merge(tokens):
    """Join neighbours that travel together: a number next to Latin is one unit.

    "A1" and "1001#G1" must reach the page in the order they were typed, so a
    number beside Latin text becomes part of that Latin run instead of a piece
    that could be turned around on its own.
    """
    merged = []
    for kind, text in tokens:
        if kind == NUMBER:
            kind = LTR if merged and merged[-1][0] == LTR else NUMBER
        if merged and merged[-1][0] == kind:
            merged[-1][1] += text
            continue
        if kind == NUMBER and merged and merged[-1][0] == LTR:
            merged[-1][1] += text
            continue
        merged.append([kind, text])
    # a number that ended up in front of Latin text joins it too
    out = []
    for kind, text in merged:
        if out and kind == LTR and out[-1][0] == NUMBER:
            out[-1] = [LTR, out[-1][1] + text]
            continue
        out.append([kind, text])
    return out


def _mirror(text):
    return "".join(MIRRORED.get(char, char) for char in text)


def get_display(text):
    """The same text, in the order a left-to-right drawer has to paint it."""
    text = str(text or "")
    if not text:
        return ""
    base = base_direction(text)
    tokens = _merge(_resolve_neutrals(_tokens(text), base))
    if base == RTL:
        tokens = list(reversed(tokens))
    pieces = []
    index = 0
    while index < len(tokens):
        kind, value = tokens[index]
        # In a Latin line, digits written straight after Arabic ("ج3") belong to
        # that Arabic piece: the digits keep their order and the Arabic turns
        # around behind them.
        if base == LTR and kind == RTL and index + 1 < len(tokens) and tokens[index + 1][0] == NUMBER:
            pieces.append(tokens[index + 1][1])
            pieces.append(_mirror(value)[::-1])
            index += 2
            continue
        if kind == RTL:
            pieces.append(_mirror(value)[::-1])
        else:
            pieces.append(value)
        index += 1
    return "".join(pieces)
