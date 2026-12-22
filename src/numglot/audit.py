"""Run a grader over the cases and separate locale bugs from general ones."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from .cases import Case, build_cases

Grader = Callable[..., bool]
"""``grader(output, target)`` returns True for a correct mark.

With ``pass_locale=True`` it is called as ``grader(output, target, locale)``.
"""


@dataclass(frozen=True)
class Result:
    case: Case
    passed: bool
    twin_ok: bool
    """Whether the grader got the English twin right."""
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.passed == self.case.expected

    @property
    def locale_failure(self) -> bool:
        """Wrong here, right on the English twin: the number format is to blame."""
        return self.twin_ok and not self.ok


@dataclass
class Count:
    failed: int = 0
    total: int = 0

    def add(self, failed: bool) -> None:
        self.failed += failed
        self.total += 1

    def __str__(self) -> str:
        return f"{self.failed}/{self.total}" if self.total else "–"


@dataclass
class Row:
    """Counts for one locale and style. Only cases whose twin passed are here."""

    false_fails: Count = field(default_factory=Count)
    false_passes: Count = field(default_factory=Count)
    ambiguous: Count = field(default_factory=Count)
    not_comparable: int = 0
    """Cases the grader also gets wrong in English, so they say nothing here."""


@dataclass
class Report:
    grader: str
    results: list[Result]

    @property
    def failures(self) -> list[Result]:
        """Locale failures on numbers that have only one possible reading."""
        return [r for r in self.results if r.locale_failure and not r.case.ambiguous]

    @property
    def false_passes(self) -> list[Result]:
        return [r for r in self.failures if not r.case.expected]

    @property
    def false_fails(self) -> list[Result]:
        return [r for r in self.failures if r.case.expected]

    @property
    def errors(self) -> Counter[str]:
        return Counter(r.error for r in self.results if r.error)

    def by_locale(self) -> dict[str, Row]:
        return self._rows(lambda case: f"{case.locale} {case.style}")

    def by_feature(self) -> dict[str, Row]:
        return self._rows(lambda case: case.feature)

    def _rows(self, key: Callable[[Case], str]) -> dict[str, Row]:
        rows: dict[str, Row] = {}
        for r in self.results:
            _count(rows.setdefault(key(r.case), Row()), r)
        return rows

    def total(self) -> Row:
        row = Row()
        for r in self.results:
            _count(row, r)
        return row


def _count(row: Row, r: Result) -> None:
    if not r.twin_ok:
        row.not_comparable += 1
    elif r.case.ambiguous:
        row.ambiguous.add(not r.ok)
    elif r.case.expected:
        row.false_fails.add(not r.ok)
    else:
        row.false_passes.add(not r.ok)


def audit(
    grader: Grader,
    locales: Sequence[str] | None = None,
    *,
    name: str = "",
    cases: Iterable[Case] | None = None,
    pass_locale: bool = False,
) -> Report:
    """Run the grader on every case and on its English twin."""
    twins: dict[tuple[str, ...], bool | None] = {}
    results = []
    for case in build_cases(locales) if cases is None else cases:
        extra = (case.locale,) if pass_locale else ()
        key = (case.twin, case.target, *extra)
        if key not in twins:
            twins[key] = _run(grader, *key)[0]
        passed, error = _run(grader, case.text, case.target, *extra)
        results.append(Result(case, bool(passed), twins[key] == case.expected, error))
    return Report(name or getattr(grader, "__name__", "grader"), results)


def _run(grader: Grader, *args: str) -> tuple[bool | None, str]:
    """A crash gives no credit, and never counts as a correct English twin."""
    try:
        return bool(grader(*args)), ""
    except Exception as exc:  # a grader may raise anything
        return None, f"{type(exc).__name__}: {str(exc)[:80]}"


def assert_reads(
    grader: Grader, locales: Sequence[str] | None = None, *, pass_locale: bool = False
) -> None:
    """Fail a test when the grader misreads any locale. For use in pytest."""
    failures = audit(grader, locales, pass_locale=pass_locale).failures
    if failures:
        shown = "\n".join(
            f"  {r.case.text!r} against {r.case.target!r}: "
            f"marked {'correct' if r.passed else 'wrong'} [{r.case.locale}]"
            for r in failures[:10]
        )
        more = f"\n  and {len(failures) - 10} more" if len(failures) > 10 else ""
        raise AssertionError(f"{len(failures)} locale failures:\n{shown}{more}")
