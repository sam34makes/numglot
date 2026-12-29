# numglot

**Can your LLM grader read `2,5` and `۴۲`?**

An evaluation is only as good as the code that marks the answers. Most of that code expects
English numbers. An Italian answer of `0,5 mg` can be marked **correct** when the right dose is
**5 mg**, and a perfect answer in Bengali digits can be marked wrong.

numglot tests your grader in 15 languages. It has no dependencies, calls no
model and needs no API key.

```console
$ pip install numglot
$ numglot demo
numglot: last-number

numbers                 right answers rejected  wrong answers accepted  depends on locale
Italian, latin digits   30/30                   25/75                   10/20
...
For example:
  Risposta: 0,5 mg  against 5: marked CORRECT, but it is wrong
  Réponse: 2,5 mg  against 2.5: marked WRONG, but it is right
```

## A perfect model can score 0 out of 250

MGSM is a well-known benchmark of school maths in many languages. I took its 250 real answers,
all whole numbers, and wrote each one correctly in the language's own number format. Then I
graded them with the published code of popular tools. A fair grader gives 250.

| Grader | Bengali digits | Thai digits | Japanese full-width | German `1.500` | French `1 500` |
|---|---|---|---|---|---|
| lm-eval 0.4.13, MGSM flexible-extract | **0** | **0** | **0** | 250 | 227 |
| OpenAI simple-evals, MGSM | **0** | **0** | **0** | 227 | 227 |
| HELM 0.5.16, `final_number_exact_match` | **0** | **0** | **0** | 227 | 227 |
| math-verify 0.9.0 | **0** | **0** | **0** | 227 | 227 |
| lighteval 0.13.0, multilingual extractive match | **0** | **0** | **0** | 227 | 227 |
| Inspect 0.3.298, `match(numeric=True)` | 250 | 250 | 250 | 227 | 227 |
| OpenCompass, MGSM | **0** | **0** | **0** | 227 | 227 |
| OpenCompass, GSM8K | 248 | 250 | 250 | 227 | 227 |

All of them give 250 when the same answers use English digits and commas.

**This is not a ranking, and it does not say that published scores are wrong.** Models often
answer in Latin digits, and prompts often ask for them. It shows what happens when they don't.
People do write this way: in the human translations of MGSM's questions, 96 of 821 Bengali numbers
use Bengali digits, and German uses a decimal comma 48 times where English uses a point 46 times.

**Not every row is what the tool runs on MGSM.** lm-eval, simple-evals, OpenCompass MGSM and Inspect
are: [Inspect's MGSM task](https://github.com/UKGovernmentBEIS/inspect_evals/blob/main/src/inspect_evals/mgsm/mgsm.py)
uses `match(numeric=True)`. The HELM and OpenCompass GSM8K rows are the graders those tools use for GSM8K.
math-verify and the lighteval metric are general maths graders, and lighteval's
[own MGSM tasks](https://github.com/huggingface/lighteval/blob/v0.13.0/src/lighteval/tasks/multilingual/tasks/mgsm.py)
use exact match, which is not tested here.

**Settings change results.** Each grader runs with the settings named in the table and its other
defaults. In Inspect, `numeric=True` is not the default. lm-eval reads German `1.500` only because its
MGSM settings ignore punctuation, which also makes `1.8` match `18`
([#4753](https://github.com/EleutherAI/lm-evaluation-harness/issues/4753)).

[All results](https://github.com/sam34makes/numglot/blob/main/results/RESULTS.md) cover ten graders from seven tools, plus the simple regex grader
many projects write, on 2,080 constructed cases in 15 languages.

## Paper

I used numglot in a small pilot study on dosing questions. Three language models answered 20
invented questions in English, Italian and Persian. All 167 answers were correct, but in Italian
six of the nine grader configurations accepted only 19 of 60, because the answers used a decimal
comma.

> Hashemi, A. (2026). *When the Grader Misreads the Dose: Decimal Commas and Persian Digits Change
> Automatic Scores for Language Models on Dosing Questions*. Zenodo.
> [doi.org/10.5281/zenodo.25617261](https://doi.org/10.5281/zenodo.25617261)

It is a preprint and has not been peer reviewed. The data and questions are on the same page.

## Test your own grader

A grader is any function that takes the model's output and the target:

```python
# mygrader.py
import re


def check(output, target):
    numbers = re.findall(r"-?\d+(?:\.\d+)?", output.replace(",", ""))
    return bool(numbers) and float(numbers[-1]) == float(target)
```

```console
$ numglot audit mygrader:check --locales it,fa
```

The exit code is 1 when a failure is found, so it works in CI. It is also 1 when the audit proves
nothing: the grader crashes, returns something other than true or false (`None`, a tuple, an
`async` result), or gives every answer the same mark. There is no timeout, so a grader that hangs
will hang the audit too. In pytest:

```python
from numglot import assert_reads
from mygrader import check


def test_reads_other_locales():
    assert_reads(check, ["it", "fa", "bn"])
```

If your grader also takes the locale, use `--with-locale` or `pass_locale=True`. To test an
installed tool, name it: `numglot audit inspect-match`. `numglot graders` lists them.

## Or use the grader that comes with it

```python
from numglot import grade

grade("La dose è 0,5 mg.", "5")  # Verdict.WRONG
grade("La dose è 0,5 mg.", "0.5")  # Verdict.CORRECT
grade("Sono 1.500.", "1500")  # Verdict.AMBIGUOUS: 1500 in Italian, 1.5 in English
grade("Sono 1.500.", "1500", "it")  # Verdict.CORRECT
```

It compares the last number in the text. When a number has two honest readings, it says so
instead of guessing.

## How a case works

Each case pairs an answer with its **English twin**: `Risposta: 2,5 mg` and `Risposta: 2.5 mg`.
A failure counts only when the grader gets the twin right. If it fails both, the problem isn't the
number format, and the case is left out.

- **Right answers** must be accepted.
- **Wrong answers** must be rejected. The wrong targets are the ones you reach by mishandling a
  separator: `2,5` read as 25, or as 2, or as 5.
- **Numbers that depend on the locale**, such as `12.500`, are counted apart. A grader that isn't
  told the locale cannot know, so they never count as failures.

Separators, digits, grouping and minus signs come from
[Unicode CLDR](https://cldr.unicode.org/), not from memory. The tests check them against
[Babel](https://babel.pocoo.org/), and check the number reader against examples written by hand.

## What it does not tell you

- **How often this happens.** The cases are constructed. The rates show which formats break a
  grader, not how often models write them.
- **That a tool is broken.** MGSM and GSM8K answers are whole numbers, so failing on `2,5` only
  matters if you reuse those graders for decimals. Most tools never promise to read other formats.
- **Anything about words, units, fractions or dates.** It tests plain numbers only.
- `numglot audit numglot` passes, but that proves little: the reader and the cases share an author.

The word for "answer" comes from OpenAI's simple-evals for 11 languages. In Persian, Arabic, Hindi,
Italian, Portuguese and Turkish it is mine and **still needs a native reviewer**. Corrections are
very welcome. See [CONTRIBUTING.md](https://github.com/sam34makes/numglot/blob/main/CONTRIBUTING.md).

## Related work

- [Mind the Gap... or Not?](https://arxiv.org/abs/2511.05162) (Peter et al., 2025) showed that
  answer extraction distorts MGSM scores, and released
  [MGSM-Rev2](https://github.com/google-research-datasets/MGSM-Rev2), used above.
- [inspect-scorer-audit](https://github.com/mrhimanshu/inspect-scorer-audit) audits Inspect and
  lm-eval graders on many answer formats, and reported the Arabic-Indic digit problem in `math()`.
- [evalmut](https://pypi.org/project/evalmut/) tests graders by mutating answers.
- Some of these problems are already reported upstream, for example
  [inspect_ai #6375](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6375) and
  [#6611](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6611), and
  [lm-eval #4350](https://github.com/EleutherAI/lm-evaluation-harness/issues/4350) and
  [#4753](https://github.com/EleutherAI/lm-evaluation-harness/issues/4753).

## Reproduce the results

```console
$ python scripts/reproduce.py
```

It installs each tool at a fixed version in its own environment and takes a few minutes. It needs
[uv](https://docs.astral.sh/uv/).

## About

Made by [Amir Hashemi](https://github.com/sam34makes), a medical student and former surgical
technologist, with AI coding tools. In a hospital a misplaced decimal separator is a tenfold dose
error, which is why this exists. numglot is a software testing tool and must not be used to check
real doses.

MIT licence. MGSM-Rev2 is CC BY-SA 4.0 and is not included here.
