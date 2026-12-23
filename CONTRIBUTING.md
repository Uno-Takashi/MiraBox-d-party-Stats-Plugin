# Contributing

Thanks for helping! Issues and pull requests are welcome.

## Reporting a problem or a platform

Open an issue with the operating system, the MiraBox Stream Dock device and version, the action (on a key or a knob,
which theme), what you expected and what you saw, and the end of `logs/plugin.log` in the plugin's folder (Windows:
`%APPDATA%\HotSpot\StreamDock\plugins\com.unotakashi.d-party-stats.sdPlugin\logs\plugin.log`). The log holds status
codes, durations and path patterns only. A report that macOS works ([docs/testing-macos.md](docs/testing-macos.md))
is as useful as a bug report.

## Pull requests

1. `uv sync`, then make your change with tests (no network needed: the simulator, `DPARTY_STATS_SIMULATOR=1`, and
   the fakes in `tests/`; tests never call d-party.net). Keep the dependency rule of the layers.
2. `uv run pytest -q`, `uv run ruff check .` and `uv run ruff format --check .` must pass.
3. If you changed the drawing, run `scripts/screenshots.py` and commit the new `docs/images`.
4. Add a line to `CHANGELOG.md` under *Unreleased* for user-visible changes.
5. Write code, comments and docs in English.

The plugin only reads d-party's public statistics, at most once a minute per statistic. Changes that would send
anything else to d-party (a write, another endpoint, credentials) or poll faster will not be merged. A new read
request goes into `src/dparty_stats/domain/gate.py` and `specs/001-d-party-stats/contracts/d-party.md` together.
Larger changes start as a Spec Kit feature (`specs/<NNN-name>/`, see [docs/development.md](docs/development.md)).
