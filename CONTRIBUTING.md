# Contributing to QueryArgus

Thanks for contributing to QueryArgus.

This guide describes the expected development workflow for code, tests, packaging, and documentation changes.

## Development setup

Recommended workflow:

```bash
uv sync --all-extras --group lint
uv run pytest
uv run ruff check .
uv run mypy src
```

General guardrails:

- keep generated artifacts, caches, credentials, and machine-specific files out of commits
- update tests and documentation when behavior changes
- keep public examples and CLI documentation aligned with actual package behavior

## Pull request checklist

Before opening a PR, make sure:

- tests pass
- Ruff passes
- mypy passes
- documentation matches the current behavior
- generated or machine-specific files are not included in the diff

## Documentation guidance

When updating docs:

- keep user-facing docs clear and stable
- prefer English for canonical open source contributor docs
- add Brazilian Portuguese documentation when it improves onboarding for the intended community
