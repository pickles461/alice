# Contributing to Alice

A good first change starts with a small, reproducible example. Pick a
[starter issue](docs/starter-issues.md) or describe the behavior you want
to improve. Use invented inputs and include your Python version.

## Development

1. Work on a topic branch. Keep conversation rules in `src/alice/conversation.py`,
   reasoning helpers in `src/alice/reasoning.py`, HTTP in `src/alice/client.py`
   and turn handling in `src/alice/session.py`. The terminal entry point is
   `scripts/chat.py`.
2. Add a regression test in `tests/`. Use the loopback fixture for transport
   changes. Keep the default suite independent of model files and GPU access.
3. Run `python -B -m unittest discover -s tests -v` from the project root.
   If you run a live test, report it separately from offline results.
4. Review `git diff --cached` and `git status --short`. The ignore rules allow
   only specific source and documentation paths. Extend them narrowly when
   adding a new file type.
5. In the pull request, describe the behavior change, how you tested it and
   any effect on data retention or network access.

## Privacy and ownership

Keep real conversations, personal names, local settings, credentials, model files,
recordings and screenshots out of commits and issue reports. Reproduce errors
with synthetic text. Never paste secrets into a public issue.

Submit only material you have the right to distribute under MIT. Leave external
assets and third-party characters out of the project.
