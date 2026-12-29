"""Regenerate src/numglot/data/locales.json from Unicode CLDR (through Babel).

    pip install babel
    python scripts/build_locales.py

Separators, grouping, digits and minus signs come from CLDR. The answer words
come from the sources named in WORDS and are the only hand-entered text.
"""

import json
from pathlib import Path

import babel
from babel import Locale
from babel.core import get_cldr_version

# "simple-evals" = LANG_TO_ANSWER_PREFIX in openai/simple-evals (MIT).
SE = "openai/simple-evals"
DRAFT = "numglot, awaiting native review"
WORDS = {
    "en": ("Answer", SE), "bn": ("উত্তর", SE), "de": ("Antwort", SE),
    "es": ("Respuesta", SE), "fr": ("Réponse", SE), "ja": ("答え", SE),
    "ru": ("Ответ", SE), "sw": ("Jibu", SE), "te": ("సమాధానం", SE),
    "th": ("คำตอบ", SE), "zh": ("答案", SE), "it": ("Risposta", DRAFT),
    "fa": ("پاسخ", DRAFT), "ar_EG": ("الإجابة", DRAFT), "hi": ("उत्तर", DRAFT),
    "pt_BR": ("Resposta", DRAFT), "tr": ("Cevap", DRAFT),
    "pl": ("Odpowiedź", DRAFT), "uk": ("Відповідь", DRAFT), "nl": ("Antwoord", DRAFT),
    "el": ("Απάντηση", DRAFT), "id": ("Jawaban", DRAFT), "vi": ("Đáp án", DRAFT),
}  # fmt: skip
FULL_STOP = {"ja": "。", "zh": "。", "hi": "।", "bn": "।"}
FULLWIDTH = "０１２３４５６７８９"
DIGITS = {
    "beng": "০১২৩৪৫৬৭৮৯", "telu": "౦౧౨౩౪౫౬౭౮౯", "thai": "๐๑๒๓๔๕๖๗๘๙",
    "arabext": "۰۱۲۳۴۵۶۷۸۹", "arab": "٠١٢٣٤٥٦٧٨٩", "deva": "०१२३४५६७८९",
}  # fmt: skip

out = {}
for code, (word, source) in WORDS.items():
    loc = Locale.parse(code)
    latin = loc.number_symbols["latn"]
    pattern = loc.decimal_formats[None].pattern
    styles = {
        "latin": {
            "digits": "0123456789",
            "decimal": latin["decimal"],
            "group": latin["group"],
            "minus": latin["minusSign"],
        }
    }
    native = loc.other_numbering_systems.get("native")
    if code in ("ja", "zh"):
        # CLDR "fullwide" digits: common in Japanese and Chinese typing.
        styles["fullwidth"] = {**styles["latin"], "digits": FULLWIDTH}
    elif native in DIGITS:
        symbols = loc.number_symbols.get(native, {})
        styles["native"] = {
            "digits": DIGITS[native],
            "decimal": symbols.get("decimal") or latin["decimal"],
            "group": symbols.get("group") or latin["group"],
            "minus": symbols.get("minusSign") or latin["minusSign"],
        }
    out[code.replace("_", "-")] = {
        "name": loc.english_name,
        "word": word,
        "word_source": source,
        "full_stop": FULL_STOP.get(code, "."),
        "indian_grouping": pattern.startswith("#,##,##0"),
        "styles": styles,
    }

path = Path(__file__).parents[1] / "src/numglot/data/locales.json"
meta = {"source": f"Unicode CLDR {get_cldr_version()} via Babel {babel.__version__}"}
path.write_text(
    json.dumps({"meta": meta, "locales": out}, ensure_ascii=False, indent=1) + "\n", "utf-8"
)
print(path, len(out), meta)
