# Changelog

All notable changes to this project will be documented in this file.

## [0.1.2] - 2026-03-21

### Changed

- Improved HTML report usability with guided investigation sections such as "Where To Start" and "Recommended Next Steps".
- Added source locations directly to N+1 tables so reports point to the code path involved in repeated query sequences.
- Improved CLI output handling so badge and summary generation create parent directories automatically.
- Made HTML report output validation clearer when `--output` points to an existing file instead of a directory.
- Removed visual emojis from report and summary output for a more sober open source presentation.

## [0.1.1] - 2026-03-20

### Added

- Core tracing primitives for root traces, nested scopes, and active trace lookup.
- SQL query adapters for SQLAlchemy, psycopg 3, and asyncpg.
- FastAPI and Starlette integrations for request-scoped tracing.
- JSONL and in-memory sinks for offline analysis and test scenarios.
- Offline report generation in text, JSON, HTML, Markdown summary, and SVG badge formats.
- Pytest plugin fixtures and query-focused testing assertions.
- Packaging metadata required for professional PyPI publication.
- English and Brazilian Portuguese documentation sets.
- GitHub Actions CI workflow for pytest, Ruff, mypy, and build validation.
