"""Turn an audit into text, Markdown or JSON."""

from __future__ import annotations

import json
import unicodedata
from typing import Any

from .audit import Report, Result, Row
from .locales import LOCALES, SOURCE

HEADER = ("numbers", "right answers rejected", "wrong answers accepted", "depends on locale")


def as_dict(report: Report) -> dict[str, Any]:
    def row(r: Row) -> dict[str, Any]:
        return {
            "right_rejected": [r.false_fails.failed, r.false_fails.total],
            "wrong_accepted": [r.false_passes.failed, r.false_passes.total],
            "ambiguous_misread": [r.ambiguous.failed, r.ambiguous.total],
            "not_comparable": r.not_comparable,
        }

    return {
        "grader": report.grader,
        "locale_data": SOURCE,
        "total": row(report.total()),
        "by_feature": {k: row(v) for k, v in report.by_feature().items()},
        "by_locale": {k: row(v) for k, v in report.by_locale().items()},
        "errors": dict(report.errors),
        "failures": [
            {**r.case.as_dict(), "marked": "correct" if r.passed else "wrong"}
            for r in report.failures
        ],
    }


def as_json(report: Report) -> str:
    return json.dumps(as_dict(report), ensure_ascii=False, indent=1)


def _cells(name: str, row: Row) -> tuple[str, ...]:
    return name, str(row.false_fails), str(row.false_passes), str(row.ambiguous)


def _table(report: Report) -> list[tuple[str, ...]]:
    rows = []
    for key, row in report.by_locale().items():
        code, style = key.split()
        rows.append(_cells(f"{LOCALES[code].name}, {style} digits", row))
    return [*rows, _cells("Total", report.total())]


def _examples(report: Report, count: int) -> list[Result]:
    """Pick varied failures, half of them wrong answers that were accepted."""

    def pick(results: list[Result], most: int) -> list[Result]:
        # The unit form shows best what a misread number means.
        results = [r for r in results if r.case.template == "unit"] or results
        chosen: list[Result] = []
        for r in results:
            if all(r.case.locale != c.case.locale and r.case.value != c.case.value for c in chosen):
                chosen.append(r)
        return chosen[:most]

    accepted = pick(report.false_passes, count // 2)
    return accepted + pick(report.false_fails, count - len(accepted))


def _show(text: str) -> str:
    """Make invisible and look-alike characters visible."""
    special = (c for c in set(text) if unicodedata.category(c) in ("Cf", "Zs") and c != " ")
    for c in special:
        text = text.replace(c, f"<U+{ord(c):04X}>")
    return text


def as_text(report: Report, examples: int = 6) -> str:
    rows = [HEADER, *_table(report)]
    widths = [max(len(r[i]) for r in rows) for i in range(len(HEADER))]
    lines = [f"numglot: {report.grader}", ""]
    for r in rows:
        lines.append("  ".join(c.ljust(w) for c, w in zip(r, widths, strict=True)).rstrip())
    shown = _examples(report, examples)
    if shown:
        lines += ["", "For example:"]
        lines += [
            f"  {_show(r.case.text)}  against {r.case.target}: "
            f"marked {'CORRECT, but it is wrong' if r.passed else 'WRONG, but it is right'}"
            for r in shown
        ]
    skipped = report.total().not_comparable
    if skipped:
        lines += ["", f"{skipped} cases left out: the grader also fails their English version."]
    for error, count in report.errors.most_common(3):
        lines.append(f"{count} answers crashed the grader: {error}")
    return "\n".join(lines)


def as_markdown(report: Report, examples: int = 6) -> str:
    rows = [HEADER, tuple("---" for _ in HEADER), *_table(report)]
    lines = [f"## {report.grader}", "", *("| " + " | ".join(r) + " |" for r in rows)]
    shown = _examples(report, examples)
    if shown:
        lines += ["", "| Model wrote | Target | Marked | Should be |", "|---|---|---|---|"]
        for r in shown:
            marked, right = ("correct", "wrong") if r.passed else ("wrong", "correct")
            lines.append(f"| `{_show(r.case.text)}` | `{r.case.target}` | {marked} | {right} |")
    return "\n".join(lines) + "\n"
