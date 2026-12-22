from decimal import Decimal as D

import pytest

from numglot.locales import LOCALES
from numglot.reading import readings

VALUES = ["0", "7", "42", "999", "1000", "12500", "1250000", "0.5", "2.5", "12345.6"]


@pytest.mark.parametrize("code", LOCALES)
def test_matches_babel(code):
    """Babel is an independent writer of the same Unicode CLDR formats."""
    babel_numbers = pytest.importorskip("babel.numbers")
    latin = LOCALES[code].styles[0]
    for value in VALUES:
        expected = babel_numbers.format_decimal(
            D(value), locale=code.replace("-", "_"), numbering_system="latn"
        )
        assert latin.write(D(value)) == expected


@pytest.mark.parametrize("code", ["fa", "ar-EG"])
def test_native_digits_match_babel(code):
    babel_numbers = pytest.importorskip("babel.numbers")
    system = {"fa": "arabext", "ar-EG": "arab"}[code]
    digits = LOCALES[code].styles[1].digits
    for value in VALUES:
        written = babel_numbers.format_decimal(
            D(value), locale=code.replace("-", "_"), numbering_system=system
        )
        native = written.translate(str.maketrans("0123456789", digits))
        assert LOCALES[code].styles[1].write(D(value)) == native


@pytest.mark.parametrize("code", LOCALES)
def test_written_numbers_read_back(code):
    for style in LOCALES[code].styles:
        for value in [*VALUES, "-7"]:
            assert readings(style.write(D(value)), code) == {D(value)}


@pytest.mark.parametrize("code", LOCALES)
def test_minus_sign_matches_cldr(code):
    # Babel's formatter always writes "-", so compare with its CLDR symbol table.
    babel = pytest.importorskip("babel")
    symbols = babel.Locale.parse(code, sep="-").number_symbols["latn"]
    assert LOCALES[code].styles[0].write(D("-7")) == symbols["minusSign"] + "7"


def test_digits_are_ten_and_in_order():
    for locale in LOCALES.values():
        for style in locale.styles:
            assert [int(d) for d in style.digits] == list(range(10))
