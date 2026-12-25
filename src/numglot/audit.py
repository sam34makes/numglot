"""Run a grader over the cases and separate locale bugs from general ones."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from .cases import Case, build_cases

Grader = Callable[..., bool]
"""``grader(output, target)`` returns True for a correct mark and False for a wrong one.

1 and 0 also work. Anything else, such as None or a tuple, counts as a crash.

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

    @property
    def problem(self) -> str:
        """Why a report without failures is still not a pass. Empty when it is one."""
        total = self.total()
        if self.errors:
            return f"{sum(self.errors.values())} answers got no usable mark from the grader"
        if self.results and not total.false_fails.total:
            return "the grader accepts no right answer, not even in English"
        if self.results and not total.false_passes.total:
            return "the grader rejects no wrong answer, not even in English"
        return ""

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
        mark = grader(*args)
        if mark not in (True, False):  # bool() would turn (False, "why") into a pass
            raise TypeError(f"the grader returned {type(mark).__name__}, not True or False")
        return bool(mark), ""
    except (Exception, SystemExit) as exc:  # a grader may raise anything
        return None, f"{type(exc).__name__}: {str(exc)[:80]}"


def assert_reads(
    grader: Grader, locales: Sequence[str] | None = None, *, pass_locale: bool = False
) -> None:
    """Fail a test when the grader misreads any locale. For use in pytest.

    It also fails when the grader crashes, or gives every answer the same mark.
    """
    report = audit(grader, locales, pass_locale=pass_locale)
    failures = report.failures
    if failures:
        shown = "\n".join(
            f"  {r.case.text!r} against {r.case.target!r}: "
            f"marked {'correct' if r.passed else 'wrong'} [{r.case.locale}]"
            for r in failures[:10]
        )
        more = f"\n  and {len(failures) - 10} more" if len(failures) > 10 else ""
        raise AssertionError(f"{len(failures)} locale failures:\n{shown}{more}")
    if report.problem:
        errors = "".join(f"\n  {count} x {e}" for e, count in report.errors.most_common(3))
        raise AssertionError(f"This audit proves nothing: {report.problem}{errors}")
