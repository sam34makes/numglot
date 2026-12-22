"""numglot: test whether LLM graders can read numbers in other languages."""

from .audit import Report, assert_reads, audit
from .cases import Case, build_cases
from .locales import LOCALES
from .reading import Verdict, find_numerals, grade, readings

__version__ = "0.1.0"
__all__ = [
    "LOCALES",
    "Case",
    "Report",
    "Verdict",
    "assert_reads",
    "audit",
    "build_cases",
    "find_numerals",
    "grade",
    "readings",
]
