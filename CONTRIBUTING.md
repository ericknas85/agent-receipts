# Contributing

Thanks for helping make agent completion claims verifiable.

1. Open an issue describing the false-done pattern and the agent involved.
2. Keep the core zero-dependency and local-first.
3. Add a regression test for every new gate or hook dialect.
4. Run `python -m unittest discover -s tests -v` before opening a pull request.
5. Never include secrets, tokens or private transcripts in fixtures.
