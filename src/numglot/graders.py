"""Adapters that call the real grading code of popular evaluation tools.

Each loader imports the tool and returns a grader, so nothing here is a copy of
the tool's logic. A tool that is not installed raises ImportError.
"""

from __future__ import annotations

import ast
import os
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .audit import Grader
from .locales import LOCALES, get_locale
from .reading import Verdict, grade


@dataclass(frozen=True)
class Tool:
    name: str
    package: str
    what: str
    load: Callable[[], Grader]
    pass_locale: bool = False


def _last_number() -> Grader:
    """The grader most people write first: drop commas, take the last number."""

    def last_number(output: str, target: str) -> bool:
        numbers = re.findall(r"-?\d+(?:\.\d+)?", output.replace(",", ""))
        return bool(numbers) and float(numbers[-1]) == float(target)

    return last_number


def _numglot() -> Grader:
    def numglot(output: str, target: str, locale: str) -> bool:
        return grade(output, target, locale) is Verdict.CORRECT

    return numglot


def _inspect(which: str) -> Callable[[], Grader]:
    def load() -> Grader:
        import asyncio

        from inspect_ai.model import ModelName, ModelOutput
        from inspect_ai.scorer import Target, match, math
        from inspect_ai.solver import TaskState

        scorer: Any = match(numeric=True) if which == "match" else math()

        def inspect_ai(output: str, target: str) -> bool:
            state = TaskState(
                model=ModelName("mockllm/model"),
                sample_id=1,
                epoch=1,
                input="",
                messages=[],
                output=ModelOutput.from_content("mockllm/model", output),
            )
            score = asyncio.run(scorer(state, Target(target)))
            return bool(score is not None and score.value == "C")

        return inspect_ai

    return load


def _math_verify() -> Grader:
    from math_verify import parse, verify

    def math_verify(output: str, target: str) -> bool:
        return bool(verify(parse(target), parse(output)))

    return math_verify


def _lm_eval(config_path: str) -> Callable[[], Grader]:
    def load() -> Grader:
        import lm_eval
        import yaml
        from lm_eval.api.metrics import exact_match_hf_evaluate
        from lm_eval.filters.extraction import RegexFilter

        class Loader(yaml.SafeLoader):  # type: ignore[misc]
            pass

        Loader.add_multi_constructor("!", lambda *_: None)
        base = Path(lm_eval.__path__[0]) / "tasks" / config_path
        config = yaml.load(base.read_text("utf-8"), Loader)
        if "include" in config:
            parent = yaml.load((base.parent / config["include"]).read_text("utf-8"), Loader)
            config = {**parent, **config}
        steps = next(f for f in config["filter_list"] if f["name"] == "flexible-extract")["filter"]
        regex = {k: v for k, v in steps[0].items() if k != "function"}
        extract = RegexFilter(**regex)
        metric = config["metric_list"][0]
        options = {
            k: metric[k]
            for k in ("ignore_case", "ignore_punctuation", "regexes_to_ignore")
            if k in metric
        }

        def lm_eval_flexible(output: str, target: str) -> bool:
            answer = next(iter(extract.apply([[output]], [{}])))[0]
            return bool(exact_match_hf_evaluate([answer], [target], **options)["exact_match"])

        return lm_eval_flexible

    return load


def _helm() -> Grader:
    from helm.benchmark.metrics.evaluate_reference_metrics import final_number_exact_match

    def helm(output: str, target: str) -> bool:
        return bool(final_number_exact_match(target, output))

    return helm


_LIGHTEVAL_NAMES = {"bn": "BENGALI", "ar-EG": "ARABIC", "pt-BR": "PORTUGUESE"}


def _lighteval() -> Grader:
    from lighteval.metrics.dynamic_metrics import MultilingualExtractiveMatchMetric
    from lighteval.metrics.utils.extractive_match_utils import ExprExtractionConfig
    from lighteval.models.model_output import ModelResponse
    from lighteval.tasks.requests import Doc
    from lighteval.utils.language import Language

    metrics: dict[str, Any] = {}

    def lighteval(output: str, target: str, locale: str) -> bool:
        if locale not in metrics:
            language = Language[_LIGHTEVAL_NAMES.get(locale) or get_locale(locale).name.upper()]
            metrics[locale] = MultilingualExtractiveMatchMetric(
                language=language,
                gold_extraction_target=(ExprExtractionConfig(),),
                pred_extraction_target=(ExprExtractionConfig(),),
            )
        doc = Doc(query="", choices=[target], gold_index=0)
        return bool(metrics[locale].compute(doc, ModelResponse(text=[output])))

    return lighteval


def _functions(variable: str, *names: str) -> dict[str, Any]:
    """Load named functions from a source file that is not on PyPI.

    Only those definitions run, so the file's own imports are not needed.
    """
    path = os.environ.get(variable)
    if not path:
        raise ImportError(f"set {variable} to the path of the source file")
    tree = ast.parse(Path(path).read_text("utf-8"))
    tree.body = [n for n in tree.body if getattr(n, "name", "") in names]
    if len(tree.body) != len(names):
        raise ImportError(f"{path} does not define {names}")
    for node in tree.body:
        node.decorator_list = []  # type: ignore[attr-defined]  # registry hooks
    scope: dict[str, Any] = {"re": re, "BaseEvaluator": object}
    exec(compile(tree, path, "exec"), scope)
    return scope


def _simple_evals() -> Grader:
    code = _functions("NUMGLOT_SIMPLE_EVALS_MGSM", "parse_answer", "score_mgsm")

    def simple_evals(output: str, target: str, locale: str) -> bool:
        # The tool splits on the language's answer word, so give it that word.
        word = get_locale(locale).word
        text = output if word in output else f"{word}: {output}"
        return bool(code["score_mgsm"](target, code["parse_answer"](text, word)))

    return simple_evals


def _opencompass() -> Grader:
    code = _functions("NUMGLOT_OPENCOMPASS_GSM8K", "gsm8k_postprocess", "Gsm8kEvaluator")
    evaluator = code["Gsm8kEvaluator"]()

    def opencompass(output: str, target: str) -> bool:
        return bool(evaluator.is_equal(code["gsm8k_postprocess"](output), target))

    return opencompass


def _opencompass_mgsm() -> Grader:
    names = ("mgsm_postprocess", "_normalize_answer", "MGSM_Evaluator")
    code = _functions("NUMGLOT_OPENCOMPASS_MGSM", *names)
    # The tool looks up the language's answer word here, so give it numglot's.
    code["LANG_TO_ANSWER_PREFIX"] = {c: locale.word for c, locale in LOCALES.items()}
    evaluator = code["MGSM_Evaluator"]()

    def opencompass_mgsm(output: str, target: str, locale: str) -> bool:
        word = get_locale(locale).word
        text = output if word in output else f"{word}: {output}"
        answer = code["mgsm_postprocess"](text, locale)
        return bool(evaluator.score([answer], [target])["accuracy"] == 100)

    return opencompass_mgsm


_MGSM = "mgsm/native_cot/mgsm_native_cot_de.yaml"
TOOLS = {
    t.name: t
    for t in (
        Tool("last-number", "numglot", "The simple regex grader many projects write", _last_number),
        Tool("inspect-match", "inspect-ai", "match(numeric=True)", _inspect("match")),
        Tool("inspect-math", "inspect-ai", "math()", _inspect("math")),
        Tool("math-verify", "math-verify", "verify(parse(target), parse(output))", _math_verify),
        Tool("lm-eval-mgsm", "lm-eval", "MGSM, flexible-extract", _lm_eval(_MGSM)),
        Tool("lm-eval-gsm8k", "lm-eval", "GSM8K, flexible-extract", _lm_eval("gsm8k/gsm8k.yaml")),
        Tool("helm", "crfm-helm", "final_number_exact_match", _helm),
        Tool("lighteval", "lighteval", "Multilingual extractive match", _lighteval, True),
        Tool("simple-evals", "openai/simple-evals", "MGSM parse and score", _simple_evals, True),
        Tool("opencompass", "open-compass/opencompass", "GSM8K parse and score", _opencompass),
        Tool(
            "opencompass-mgsm",
            "open-compass/opencompass",
            "MGSM parse and score",
            _opencompass_mgsm,
            True,
        ),
        Tool("numglot", "numglot", "grade() with the locale given", _numglot, True),
    )
}


@contextmanager
def quiet() -> Iterator[None]:
    """Silence the warnings that tools log for every unreadable answer."""
    import logging

    before = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(before)
