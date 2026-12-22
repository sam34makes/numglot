from decimal import Decimal as D

import pytest

from numglot import Verdict, find_numerals, grade, readings

# Written by hand, not produced by numglot's own number writer.
ONE_READING = [
    ("42", "42"), ("2.5", "2.5"), ("2,5", "2.5"), ("0,5", "0.5"), ("0,500", "0.5"),
    ("12.345,6", "12345.6"), ("12,345.6", "12345.6"), ("1.250.000", "1250000"),
    ("1,250,000", "1250000"), ("12,50,000", "1250000"), ("1 250 000", "1250000"),
    ("12\u202f345,6", "12345.6"), ("12\u00a0500", "12500"), ("12'345.6", "12345.6"),
    ("12’345,6", "12345.6"), ("۴۲", "42"), ("۲٫۵", "2.5"), ("٢٫٥", "2.5"),
    ("۱۲٬۵۰۰", "12500"), ("২.৫", "2.5"), ("১২,৫০,০০০", "1250000"), ("๔๒", "42"),
    ("౪౨", "42"), ("４２", "42"), ("１２．５", "12.5"), ("−7", "-7"), ("-7", "-7"),
    ("\u200e−۷", "-7"), ("\u061c-٧", "-7"), ("1234567.89", "1234567.89"), ("2.50", "2.50"),
    ("3,14159", "3.14159"),
]  # fmt: skip


@pytest.mark.parametrize("text,value", ONE_READING)
def test_one_reading(text, value):
    assert readings(text) == {D(value)}


@pytest.mark.parametrize(
    "text,values",
    [("1.500", ("1500", "1.5")), ("12,500", ("12500", "12.5")), ("-1,500", ("-1500", "-1.5"))],
)
def test_two_readings(text, values):
    assert readings(text) == set(map(D, values))


@pytest.mark.parametrize(
    "text",
    ["1.2.3", "12.34,5", "1٫234.5", "1,2,3", "12,34.5.6", "1.250,000,5", "0.500.000", "", "-", "."],
)
def test_no_reading(text):
    assert readings(text) == frozenset()


@pytest.mark.parametrize(
    "text,locale,value",
    [
        ("1.500", "it", "1500"), ("1.500", "en", "1.5"), ("1,500", "it", "1.5"),
        ("1,500", "en", "1500"), ("1,500", "fa", "1500"), ("2.5", "it", "2.5"),
        ("2,5", "en", "2.5"), ("1 500", "fr", "1500"), ("1.500", "pt", "1500"),
    ],
)  # fmt: skip
def test_locale_decides(text, locale, value):
    assert readings(text, locale) == {D(value)}


@pytest.mark.parametrize(
    "text,found",
    [
        ("La dose è 0,5 mg.", ["0,5"]),
        ("From 3 to 5.", ["3", "5"]),
        ("8-10", ["8", "10"]),
        ("COVID-19", ["19"]),
        ("(-3)", ["-3"]),
        ("x = -3", ["-3"]),
        ("In 2024 500 people", ["2024", "500"]),
        ("about 12 500 people", ["12 500"]),
        ("پاسخ ۱۲ است.", ["۱۲"]),
        ("答えは４２。", ["４２"]),
        ("a, b", []),
        ("10, 20", ["10", "20"]),
        ("v1.2.3", ["1.2.3"]),
    ],
)
def test_find_numerals(text, found):
    assert find_numerals(text) == found


def test_grade():
    assert grade("La dose è 0,5 mg.", "0.5") is Verdict.CORRECT
    assert grade("La dose è 0,5 mg.", 5) is Verdict.WRONG
    assert grade("Sono 1.500.", 1500) is Verdict.AMBIGUOUS
    assert grade("Sono 1.500.", 1500, "it") is Verdict.CORRECT
    assert grade("Sono 1.500.", "1.5", "it") is Verdict.WRONG
    assert grade("Sono 1.500.", 7) is Verdict.WRONG
    assert grade("Non lo so.", 7) is Verdict.MISSING
    assert grade("2,50", "2.5") is Verdict.CORRECT


def test_grade_rejects_a_target_it_would_have_to_guess():
    with pytest.raises(ValueError, match="plain number"):
        grade("2,5", "2,5")


def test_unknown_locale():
    with pytest.raises(ValueError, match="unknown locale"):
        readings("2,5", "xx")
