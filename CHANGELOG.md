# Changelog

## 0.2.0 (2026-12-29)

First release on PyPI: `pip install numglot`.

- **Changed:** an audit no longer passes when the grader crashes, returns something other than true or
  false, or gives every answer the same mark. `numglot audit` then exits with 1 and `assert_reads`
  fails, so a check that passed with 0.1.0 can fail now.
- Added OpenCompass's own MGSM grader. The first release tested only its GSM8K grader.

## 0.1.0 (2026-12-22)

First release: 2,080 cases in 15 languages, adapters for nine graders from seven tools, and a number reader that reports
ambiguity instead of guessing.
