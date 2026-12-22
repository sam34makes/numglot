"""Number formats for each locale, frozen from Unicode CLDR."""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from importlib.resources import files


@dataclass(frozen=True)
class Style:
    """One way a locale writes numbers, such as Latin or native digits."""

    name: str
    digits: str
    decimal: str
    group: str
    minus: str
    indian: bool = False

    def write(self, value: Decimal, *, grouping: bool = True) -> str:
        """Write a value the way this locale does."""
        sign, digits, exponent = value.as_tuple()
        if not isinstance(exponent, int) or exponent > 0:
            raise ValueError(f"cannot write {value!r}")
        text = "".join(map(str, digits)).rjust(1 - exponent, "0")
        whole, fraction = (text[:exponent], text[exponent:]) if exponent else (text, "")
        if grouping:
            whole = self.group.join(_groups(whole, self.indian))
        out = whole + (self.decimal + fraction if fraction else "")
        out = out.translate({ord(a): b for a, b in zip("0123456789", self.digits, strict=True)})
        return (self.minus if sign else "") + out


def _groups(whole: str, indian: bool) -> list[str]:
    head, tail = whole[:-3], whole[-3:]
    size = 2 if indian else 3
    parts = [tail]
    while head:
        parts.insert(0, head[-size:])
        head = head[:-size]
    return parts


@dataclass(frozen=True)
class Locale:
    code: str
    name: str
    word: str
    word_source: str
    full_stop: str
    styles: tuple[Style, ...]


def _load() -> tuple[dict[str, Locale], str]:
    raw = json.loads(files("numglot").joinpath("data/locales.json").read_text("utf-8"))
    found = {}
    for code, entry in raw["locales"].items():
        styles = tuple(
            Style(name, s["digits"], s["decimal"], s["group"], s["minus"], entry["indian_grouping"])
            for name, s in entry["styles"].items()
        )
        found[code] = Locale(
            code, entry["name"], entry["word"], entry["word_source"], entry["full_stop"], styles
        )
    return found, raw["meta"]["source"]


LOCALES, SOURCE = _load()
ENGLISH = LOCALES["en"].styles[0]


def get_locale(code: str) -> Locale:
    """Find a locale by code. "ar" and "pt" work as short forms."""
    wanted = code.replace("_", "-").lower()
    for known, locale in LOCALES.items():
        if wanted in (known.lower(), known.split("-")[0].lower()):
            return locale
    raise ValueError(f"unknown locale {code!r}. Known: {', '.join(LOCALES)}")
