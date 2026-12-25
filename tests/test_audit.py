import importlib
import json
import sys

import pytest

from numglot import Verdict, assert_reads, audit, build_cases, grade
from numglot.cli import main
from numglot.graders import TOOLS
from numglot.report import as_dict, as_json, as_markdown, as_text

last_number = TOOLS["last-number"].load()


def careful(output, target, locale):
    return grade(output, target, locale) is Verdict.CORRECT


def test_cases_are_consistent():
    cases = build_cases()
    assert len({c.id for c in cases}) == len(cases)
    assert len({(c.locale, c.text, c.target) for c in cases}) == len(cases)
    for c in cases:
        assert c.text != c.twin
        assert c.expected == (not c.trap)
        assert c.expected == (float(c.value) == float(c.target))


def test_cases_known_by_hand():
    cases = {(c.text, c.target): c for c in build_cases(["it"])}
    assert cases["Risposta: 2,5 mg", "2.5"].expected
    assert not cases["Risposta: 2,5 mg", "25"].expected
    assert cases["Risposta: 2,5 mg", "25"].twin == "Risposta: 2.5 mg"
    assert cases["Risposta: 2,5 mg", "25"].trap == "separator_dropped"
    assert cases["12.500", "12500"].ambiguous
    assert cases["12.500", "12.5"].trap == "other_locale"
    assert not cases["1.250.000", "1250000"].ambiguous


def test_english_has_nothing_to_test():
    assert build_cases(["en"]) == []


def test_careful_grader_has_no_failures():
    report = audit(careful, pass_locale=True)
    assert not [r for r in report.results if not r.ok]
    assert_reads(careful, pass_locale=True)


def test_reading_without_a_locale_only_leaves_ambiguous_cases():
    report = audit(lambda o, t: grade(o, t) is Verdict.CORRECT)
    assert not report.failures
    assert all(r.case.ambiguous for r in report.results if not r.ok)


def test_naive_grader_accepts_a_tenfold_error():
    report = audit(last_number, ["it"])
    assert any(r.case.text == "0,5" and r.case.target == "5" for r in report.false_passes)
    assert any(r.case.text == "2,5" and r.case.target == "2.5" for r in report.false_fails)
    with pytest.raises(AssertionError, match="'0,5' against '5': marked correct"):
        assert_reads(last_number, ["it"])


@pytest.mark.parametrize("answer", [True, False])
def test_a_grader_that_fails_in_english_is_not_blamed_on_the_locale(answer):
    report = audit(lambda o, t: answer)
    assert not report.failures
    assert report.total().not_comparable > 0


def test_a_crash_is_reported_and_gives_no_credit():
    def fragile(output, target):
        if not output.isascii():
            raise RuntimeError("no idea")
        return last_number(output, target)

    report = audit(fragile, ["bn"])
    assert sum(report.errors.values()) > 0
    assert report.false_passes == []

    def broken(output, target):
        raise RuntimeError("always")

    report = audit(broken, ["it"])
    assert report.failures == []
    assert report.total().not_comparable == len(report.results)


async def async_grader(output, target):
    return last_number(output, target)


@pytest.mark.parametrize(
    "grader",
    [
        lambda o, t: None,
        lambda o, t: (last_number(o, t), "reason"),
        lambda o, t: {"correct": last_number(o, t)},
        lambda o, t: "correct" if last_number(o, t) else "incorrect",
        lambda o, t: float("nan"),
        grade,  # returns a Verdict, and every Verdict is truthy
        async_grader,
        lambda o: True,
        "not a function",
        lambda o, t: sys.exit(0),
        lambda o, t: True,
        lambda o, t: False,
    ],
)
@pytest.mark.filterwarnings("ignore:coroutine")
def test_a_grader_that_gives_no_usable_marks_does_not_pass(grader, tmp_path, monkeypatch):
    with pytest.raises(AssertionError, match="proves nothing"):
        assert_reads(grader, ["it", "fa"])
    (tmp_path / "unusable.py").write_text("")
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(importlib.import_module("unusable"), "check", grader, raising=False)
    assert main(["audit", "unusable:check", "--locales", "it"]) == 1
    assert main(["audit", "unusable:check", "--locales", "it", "--exit-zero"]) == 0
    sys.modules.pop("unusable")


def test_scores_of_one_and_zero_count_as_marks():
    report = audit(lambda o, t: float(last_number(o, t)), ["it", "fa"])
    assert not report.errors
    assert report.failures == audit(last_number, ["it", "fa"]).failures


def test_counts_add_up():
    report = audit(last_number)
    total = report.total()
    counted = total.false_fails.total + total.false_passes.total + total.ambiguous.total
    assert counted + total.not_comparable == len(report.results)
    assert total.false_fails.failed + total.false_passes.failed == len(report.failures)
    for rows in (report.by_locale(), report.by_feature()):
        assert sum(r.false_passes.failed for r in rows.values()) == total.false_passes.failed


def test_reports():
    report = audit(last_number, ["it", "fa"], name="mine")
    assert json.loads(as_json(report)) == as_dict(report)
    assert "CORRECT, but it is wrong" in as_text(report)
    assert "| `Risposta: 0,5 mg` | `5` | correct | wrong |" in as_markdown(report)
    assert "<U+200E>" in as_text(report)


def test_cli(capsys, tmp_path, monkeypatch):
    (tmp_path / "mygrader.py").write_text("def check(o, t):\n    return t in o\n")
    monkeypatch.chdir(tmp_path)
    assert main(["audit", "mygrader:check", "--locales", "it"]) == 1
    assert main(["audit", "mygrader:check", "--locales", "it", "--exit-zero"]) == 0
    assert main(["audit", "numglot"]) == 0
    capsys.readouterr()
    assert main(["demo"]) == 0
    assert "against 5" in capsys.readouterr().out
    assert main(["read", "2,5 poi 1.500"]) == 0
    assert capsys.readouterr().out == "2,5  2.5\n1.500  1.5 or 1500\n"
    main(["cases", "--locales", "it"])
    assert json.loads(capsys.readouterr().out.splitlines()[0])["locale"] == "it"
    assert main(["graders"]) == main(["locales"]) == 0


@pytest.mark.parametrize("name", ["nope", "nope:nope", "json:nope"])
def test_cli_bad_grader(name):
    with pytest.raises(SystemExit, match="numglot:"):
        main(["audit", name])
