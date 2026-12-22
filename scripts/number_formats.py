"""Count the number formats that human translators used in MGSM-Rev2.

git clone https://github.com/google-research-datasets/MGSM-Rev2
python scripts/number_formats.py MGSM-Rev2/MGSM-Rev2
"""

import re
import sys
from pathlib import Path

PATTERNS = {
    "decimal point": r"\d+\.\d{1,2}",
    "decimal comma": r"\d+,\d{1,2}",
    "grouped 1,000": r"\d{1,3}(,\d{3})+",
    "grouped 1.000": r"\d{1,3}(\.\d{3})+",
    "grouped 1 000": r"\d{1,3}([\u0020\u00a0\u2009\u202f]\d{3})+",
}
NUMBER = re.compile(r"\d+(?:[.,\u0020\u00a0\u2009\u202f](?=\d)\d+)*")

print("| Language | Numbers | Native digits | " + " | ".join(PATTERNS) + " |")
print("|---" * (len(PATTERNS) + 3) + "|")
for path in sorted(Path(sys.argv[1]).glob("mgsm_*.tsv")):
    questions = [line.split("\t")[0] for line in path.read_text("utf-8").splitlines()]
    numbers = [n for q in questions for n in NUMBER.findall(q)]
    native = sum(not n.isascii() and any(c.isdigit() and c > "9" for c in n) for n in numbers)
    counts = [sum(bool(re.fullmatch(p, n)) for n in numbers) for p in PATTERNS.values()]
    print(f"| {path.stem[5:]} | {len(numbers)} | {native} | " + " | ".join(map(str, counts)) + " |")
