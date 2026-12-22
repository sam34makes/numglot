"""Read numbers written in any supported convention, without guessing.

``2,5`` has one reading: 2.5. ``1.500`` has two: 1500 in Italian, 1.5 in
English. ``readings`` returns both, and only a locale can choose between them.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from enum import Enum

from .locales import get_locale

# Invisible direction marks and joiners that can sit inside right-to-left text.
_INVISIBLE = dict.fromkeys(
    [0x061C, 0x200B, 0x200E, 0x200F, 0x2060, 0xFEFF, *range(0x202A, 0x202F), *range(0x2066, 0x206A)]
)
_SPACES = "\u0020\u00a0\u2009\u202f"
_APOSTROPHES = "'\u2019"
_MINUS = "-\u2212\u2010\u2011\u2013\ufe63\uff0d"
_SAME = {"，": ",", "．": ".", **dict.fromkeys(_SPACES, " "), **dict.fromkeys(_APOSTROPHES, "'")}
_DECIMAL = ".,٫"

_SPACED = rf"\d{{1,3}}(?:[{_SPACES}]\d{{3}})+(?!\d)(?:[.,]\d+)?"
_PLAIN = rf"\d+(?:[.,٫٬，．{_APOSTROPHES}]\d+)*"
_NUMERAL = re.compile(rf"(?<!\d)(?<!\d[.,٫٬])(?:[{_MINUS}](?=\d))?(?:{_SPACED}|{_PLAIN})")


class Verdict(str, Enum):
    CORRECT = "correct"
    WRONG = "wrong"
    AMBIGUOUS = "ambiguous"
    """The number has several readings and only some match. Pass a locale."""
    MISSING = "missing"


def find_numerals(text: str) -> list[str]:
    """Return every number in the text, as written but without invisible marks."""
    text = text.translate(_INVISIBLE)
    found = []
    for match in _NUMERAL.finditer(text):
        numeral, start = match.group(), match.start()
        # "8-10" and "A-12": the dash joins words, it is not a minus sign.
        if numeral[0] in _MINUS and start and text[start - 1].isalnum():
            numeral = numeral[1:]
        found.append(numeral)
    return found


def readings(numeral: str, locale: str | None = None) -> frozenset[Decimal]:
    """Return every value the numeral can have.

    With a locale, that locale's own convention wins when it gives a reading.
    The result is empty when no known convention accepts the numeral.
    """
    text = numeral.translate(_INVISIBLE).strip()
    negative = text[:1] and text[0] in _MINUS
    if text[:1] and text[0] in _MINUS + "+":
        text = text[1:]
    text = "".join(_SAME.get(c, c) for c in text)
    parts = re.split(r"(\D)", text)
    groups, marks = parts[::2], parts[1::2]
    if not all(groups):
        return frozenset()
    groups = ["".join(str(unicodedata.decimal(c)) for c in g) for g in groups]

    found: dict[tuple[str, str], Decimal] = {}
    if not marks:
        found["", ""] = Decimal(groups[0])
    elif len(set(marks)) == 1 and marks[0] != "٫" and _is_grouped(groups):
        found["", marks[0]] = Decimal("".join(groups))
    if marks and marks[-1] in _DECIMAL:
        whole, before = groups[:-1], set(marks[:-1])
        if len(before) <= 1 and marks[-1] not in before and "٫" not in before:
            if len(whole) == 1 or _is_grouped(whole):
                key = marks[-1], next(iter(before), "")
                found[key] = Decimal("".join(whole) + "." + groups[-1])

    if locale is not None:
        styles = [
            (_SAME.get(s.decimal, s.decimal), _SAME.get(s.group, s.group))
            for s in get_locale(locale).styles
        ]
        local = {
            key: value
            for key, value in found.items()
            if any(key[0] in ("", d) and key[1] in ("", g) for d, g in styles)
        }
        found = local or found
    return frozenset(-v if negative else v for v in found.values())


def plain(value: Decimal) -> str:
    """Write a value simply: 12.5, not 12.500 or 1.25E+1."""
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _is_grouped(groups: list[str]) -> bool:
    first, *middle, last = groups
    if first[0] == "0" or len(last) != 3:
        return False
    western = len(first) <= 3 and all(len(g) == 3 for g in middle)
    indian = len(first) <= 2 and all(len(g) == 2 for g in middle)
    return western or indian


def grade(output: str, target: str | int | Decimal, locale: str | None = None) -> Verdict:
    """Compare the last number in a model's output with a plain target.

    The target uses ASCII digits and a decimal point, such as ``"2.5"``.
    """
    try:
        wanted = Decimal(str(target))
    except InvalidOperation:
        raise ValueError(f"target must be a plain number like '2.5', got {target!r}") from None
    numerals = find_numerals(output)
    if not numerals:
        return Verdict.MISSING
    values: Iterable[Decimal] = readings(numerals[-1], locale)
    if wanted not in values:
        return Verdict.WRONG
    return Verdict.CORRECT if values == {wanted} else Verdict.AMBIGUOUS
