## What and why

## Checks

- [ ] `uv run pytest -q` (branch coverage at least 90 %; no test reaches d-party.net)
- [ ] `uv run ruff check .` and `uv run ruff format --check .`
- [ ] Pictures regenerated (`scripts/screenshots.py`) if the drawing changed; icons re-exported from `design/final` if they changed
- [ ] `CHANGELOG.md` updated for user-visible changes
- [ ] Still read-only: a new request is in `src/dparty_stats/domain/gate.py` and `specs/*/contracts/d-party.md` together, and it is a GET of public statistics
- [ ] Still gentle: each statistic at most once a minute, one request at a time, only for visible controls
- [ ] `uv run python scripts/scan_public.py --commits origin/main..HEAD` finds nothing personal
- [ ] The Spec Kit documents (`specs/`) still match the code
