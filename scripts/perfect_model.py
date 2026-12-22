"""What score does a perfect model get if it writes numbers its own way?

Takes the 250 real answers of MGSM-Rev2, writes each one correctly in the
language's own number format, and grades it. A fair grader gives 250/250.

    git clone https://github.com/google-research-datasets/MGSM-Rev2
    python scripts/perfect_model.py MGSM-Rev2/MGSM-Rev2 GRADER [GRADER ...]

MGSM-Rev2 is CC BY-SA 4.0 and is not included in this repository.
"""

import json
import sys
from decimal import Decimal
from pathlib import Path

from numglot.graders import TOOLS, quiet
from numglot.locales import ENGLISH, LOCALES

# CLDR: Spanish starts grouping at five digits (1500, but 12.500).
FIRST_GROUPED = {"es": 10_000}
LANGUAGES = ["bn", "te", "th", "ja", "zh", "de", "es", "fr", "ru"]


def write(locale, style, answer):
    value = Decimal(answer.replace(",", "")).normalize()
    value = value.quantize(1) if value == value.to_integral() else value
    grouped = abs(value) >= FIRST_GROUPED.get(locale.code, 1000)
    return f"{locale.word}: {style.write(value, grouping=grouped)}", str(value)


def main(folder, graders):
    out = {}
    for name in graders:
        tool = TOOLS[name]
        grader = tool.load()
        for code in LANGUAGES:
            locale = LOCALES[code]
            lines = (Path(folder) / f"mgsm_{code}.tsv").read_text("utf-8").splitlines()
            answers = [line.split("\t")[1] for line in lines]
            for style in (ENGLISH, *locale.styles):
                label = "english" if style is ENGLISH else style.name
                right = 0
                for answer in answers:
                    text, target = write(locale, style, answer)
                    args = (text, target, code) if tool.pass_locale else (text, target)
                    with quiet():
                        right += bool(grader(*args))
                out.setdefault(name, {}).setdefault(code, {})[label] = [right, len(answers)]
    print("\n" + json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
