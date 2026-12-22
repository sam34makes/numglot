"""Build test cases: the same answer, written the way each locale writes it."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from decimal import Decimal

from .locales import ENGLISH, LOCALES, Locale, Style, get_locale
from .reading import plain, readings

VALUES = ("7", "42", "-7", "0.5", "2.5", "12.5", "0.75", "12500", "1250000", "12345.6")

# {n} is the number, {word} the locale's word for "answer", {stop} its full stop.
TEMPLATES = {
    "bare": "{n}",
    "word": "{word}: {n}",
    "stop": "{word}: {n}{stop}",
    "unit": "{word}: {n} mg",
    "boxed": "\\boxed{{{n}}}",
}


@dataclass(frozen=True)
class Case:
    """One answer to grade, with an English twin that acts as a control."""

    id: str
    locale: str
    style: str
    template: str
    value: str
    text: str
    twin: str
    """The same text with the number written in English."""
    target: str
    expected: bool
    """True when a careful human would mark ``text`` correct for ``target``."""
    trap: str
    """For wrong targets, the misreading being tested. Empty for right ones."""
    ambiguous: bool
    """True when the number also has a different reading in another locale."""

    @property
    def feature(self) -> str:
        """What the grader has to understand to get this case right."""
        if self.style != "latin":
            return "other digits"
        if "." in self.value:
            return "decimal comma"
        return "minus sign" if self.value.startswith("-") else "grouping"

    def as_dict(self) -> dict[str, object]:
        return {**asdict(self), "feature": self.feature}


def build_cases(locales: Sequence[str] | None = None) -> list[Case]:
    """Return all cases for the locales, in a stable order."""
    chosen = [get_locale(c) for c in locales] if locales else list(LOCALES.values())
    cases: dict[tuple[str, str, str], Case] = {}
    for locale in chosen:
        for style in locale.styles:
            for value in VALUES:
                for case in _for_value(locale, style, Decimal(value)):
                    cases.setdefault((case.locale, case.text, case.target), case)
    return list(cases.values())


def _for_value(locale: Locale, style: Style, value: Decimal) -> Iterator[Case]:
    written, english = style.write(value), ENGLISH.write(value)
    if written == english:
        return  # Nothing here is specific to the locale.
    possible = readings(written)
    targets = [(str(value), True, "")]
    targets += [(t, False, trap) for t, trap in _traps(style, value)]
    targets += [(plain(v), False, "other_locale") for v in sorted(possible - {value})]
    seen = set()
    for target, expected, trap in targets:
        if target in seen:
            continue
        seen.add(target)
        for name, template in TEMPLATES.items():
            words = {"word": locale.word, "stop": locale.full_stop}
            yield Case(
                id=f"{locale.code}/{style.name}/{name}/{value}/{trap or 'right'}",
                locale=locale.code,
                style=style.name,
                template=name,
                value=str(value),
                text=template.format(n=written, **words),
                twin=template.format(n=english, **words),
                target=target,
                expected=expected,
                trap=trap,
                ambiguous=len(possible) > 1,
            )


def _traps(style: Style, value: Decimal) -> Iterator[tuple[str, str]]:
    """Wrong answers that a grader reaches by mishandling a separator."""
    whole, _, fraction = str(abs(value)).partition(".")
    if fraction:
        yield str(int(whole + fraction)), "separator_dropped"
    pieces = style.write(abs(value)).translate({ord(d): str(i) for i, d in enumerate(style.digits)})
    for mark in (style.decimal, style.group):
        pieces = pieces.replace(mark, " ")
    parts = [str(int(p)) for p in pieces.split()]
    if len(parts) > 1:
        yield parts[0], "first_piece"
        yield parts[-1], "last_piece"
    if value < 0:
        yield str(abs(value)), "sign_dropped"
