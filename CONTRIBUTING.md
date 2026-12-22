# Contributing

The most useful help is from **native speakers**. Open an issue if:

- the word for "answer" in your language is wrong or odd (`numglot locales` lists the languages);
- people in your country write numbers in a way that numglot does not cover;
- `numglot read "..."` gives a value you disagree with.

To add a locale, add it to `WORDS` in `scripts/build_locales.py`, say where the word comes from,
and run the script. Number formats come from Unicode CLDR, so please do not edit
`locales.json` by hand.

To add a grader, add an adapter to `src/numglot/graders.py`. It must call the tool's own code, not
a copy of it.

```console
$ uv sync
$ uv run pytest
$ uv run ruff check . && uv run ruff format --check . && uv run mypy
```
