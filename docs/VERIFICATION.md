# Starter verification

Verified in preparation environment (Linux x86_64, not the owner's Mac):

- Python 3.12.16; uv resolved dependencies and installed package.
- `uv run pytest`: 7 tests passed (CLI and SQLite persistence, invalid provider, state permissions, symlink rejection).
- `uv run ruff check .`: passed.
- `uv run mypy src`: passed.
- `continuum --help` and `continuum doctor`: worked; Claude binary absent in this environment.
- Interactive PTY smoke test: saved a task, set Claude preference, set sonnet model preference, previewed handoff, quit successfully.
- SVG assets rendered as PNG and inspected visually.

Not verified: macOS installation/Apple Silicon, authentication or subscription billing, live Codex/Claude running, native session persistence, quota events, actual handoff and switching. These are the next engineering tasks; no provider calls were made by the starter tests.
