# AGENTS.md

Guidance for AI coding agents working on this repository. Humans: see [README.md](README.md) and
[docs/development.md](docs/development.md). `CLAUDE.md` only points here (`@AGENTS.md`). The project's rules are in
[.specify/memory/constitution.md](.specify/memory/constitution.md) (GitHub Spec Kit); the feature's spec, research,
design, plan, data model, contracts and tasks are in [specs/001-d-party-stats/](specs/001-d-party-stats/).

## What this is

d-party Stats: a read-only MiraBox Stream Dock plugin written in Python 3.12 and packaged with PyInstaller as
`d-party-stats.exe` (Windows) and `d-party-stats` (macOS, arm64). It shows d-party's public statistics, the figures
of https://d-party.net/stats, read with `GET` requests from seven endpoints under
`https://d-party.net/api/v1/statistics/` (no authentication). Three actions, each on keys (144x144) and on N4 Pro
knobs (a 176x112 control-bar segment): **Live** (users connected and rooms open now), **Totals** (users, rooms and
reactions over 1, 7, 30 or 365 days; the knob steps the period) and **Daily trend** (entries or rooms per day over 7
or 30 days with today's figure; the knob switches the window). A press opens the stats page in the browser. Themes
mono (the default) and red. Target: Stream Dock 3.10.206 or later on Windows 11 (an N4 Pro E); macOS 11 or later is
built and smoke-tested by CI only.

## Commands

```bash
uv sync --frozen
uv run --frozen pytest -q       # branch coverage, fails under 90 %; no device, network or Stream Dock needed
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen python scripts/screenshots.py               # after changing the renderer or the presenter
uv run --frozen python scripts/exe_smoke.py -- python main.py   # fake Stream Dock; simulator and fake d-party
uv run --frozen python scripts/scan_public.py --commits origin/main..HEAD   # before every push
```

Building: `uv run --frozen pyinstaller --noconfirm main.spec` (on Windows or macOS), then `scripts/exe_smoke.py`,
`scripts/licenses.py` and `scripts/package.py plugin` ([docs/development.md](docs/development.md), "Building"). CI
(`ci.yml`) runs `test.yml` (Linux: lint, tests, the `docs/images` check) and `build.yml` (Windows and macOS: tests,
binary, smoke test, licence texts; one zip) on pushes to `main` and pull requests; a `v*` tag runs `release.yml`.
Runbooks: `.claude/skills/maintenance/SKILL.md` and `.claude/skills/release/SKILL.md`.

## Layers

`src/dparty_stats/`, with the dependency rule enforced by `tests/test_architecture.py`:

```
domain  <-  application  <-  adapters  <-  composition root (src/dparty_stats/main.py)
```

- `domain/` is pure Python (only a few standard modules: no I/O, threads, clocks, HTTP, Pillow or WebSocket):
  `stats` (resources, parsing), `gate` (the request allow-list), `backoff`, `controls` (settings, resources per
  control, knob steps, page addresses, states), `text` (figure formats, ages).
- `application/` imports only the domain and the standard library (plus `threading`): `ports` (`StatsSource`,
  `Clock`, `Browser`, `Log`, as `typing.Protocol`), `scheduler` (one entry per resource, one worker thread),
  `presenter` (view models).
- `adapters/`: `dparty/` (the urllib client, `connect.py`'s address race, the simulator), `render/` (Pillow; takes plain view models and imports
  neither the domain nor the application), `system/` (browser, clock), `streamdock/` (the runtime derived from the
  MiraboxSpace SDK, one action class for all three actions).
- `src/dparty_stats/main.py` wires them from the environment; the root `main.py` only puts `src` on the path.
- `com.unotakashi.d-party-stats.sdPlugin/`: the manifest (three actions, controllers `Keypad` and `Knob`), the
  property inspector (`index.html`, `pi.js`: binds every `data-setting` field and saves with `setSettings`), the
  icons exported from `design/final/`.

## Spec Kit

- New or changed behaviour starts with a spec: a new feature folder through `speckit-specify`, then
  `speckit-plan`, `speckit-tasks`, `speckit-analyze`, the work, `speckit-converge`. In Claude Code these are
  `/speckit-<command>`. A defect or a code-only fix gets no new folder: point `.specify/feature.json` at the
  existing folder, update its affected documents (contract, research, tasks), run `speckit-analyze`, then
  change the code, run the tests and `speckit-converge`, and update README.md and CHANGELOG.md.
- A fresh clone has no `.specify/feature.json` (Spec Kit git-ignores it). Before any Spec Kit command other than
  `speckit-constitution` and `speckit-specify`, write `{"feature_directory": "specs/001-d-party-stats"}` (or the
  folder you work on) to it and check `bash .specify/scripts/bash/check-prerequisites.sh --json --paths-only`.
  Never run `speckit-specify` to fix it: that creates a second feature folder.
- The constitution overrides other guidance; change it only through `speckit-constitution`.
- Keep `contracts/` exact: every request (`contracts/d-party.md`) and every Stream Dock event and command
  (`contracts/streamdock.md`) the code uses is listed there.

## Rules

- **d-party is read-only** (constitution I). Every request passes `src/dparty_stats/domain/gate.py`: `GET` only, on
  `https://d-party.net` (or a loopback base in tests), to the seven paths under `/api/v1/statistics/`, with no query
  but `days` (1 to 365) where allowed. The gate and the "Requests used" and allow-list tables of
  `specs/001-d-party-stats/contracts/d-party.md` change together, in the same commit:
  `tests/test_gate_contract.py` fails when they differ. Never send `POST`, `PUT`, `PATCH` or `DELETE`, another path
  (rooms, fixed rooms, bookmarks, history, sessions, announcements, health, the admin site, WebSocket endpoints),
  cookies, or a load test. A new endpoint amends the contract first (and the constitution first if it is not a
  `GET` of public statistics).
- **Never call d-party.net from tests, CI or development runs.** Use the fake d-party server
  (`tests/fakes/fake_dparty.py`), the in-memory fakes (`tests/application/fakes.py`) or the simulator
  (`DPARTY_STATS_SIMULATOR=1`). `DPARTY_STATS_BASE_URL` accepts loopback bases only. Requests to the real service
  from a development machine only with the user present and agreeing: read-only, a few at a time, with the plugin's
  User-Agent.
- **The 60-second rule** (constitution II). Each resource (endpoint and `days`) is read at most once every 60 s,
  however many controls show it; one worker thread reads one request at a time; only resources a visible control
  subscribes to are read; back-off 60, 120, 240, 480, then 900 s; `Retry-After` on `429` and `503` holds every resource
  up to 3600 s, counted from the answer and never shortened by a wake-up; `ETag` / `Last-Modified` sent back when present;
  User-Agent with the version; a 10 s timeout for the whole request (an abandoned request sends nothing more); no
  proxy for a loopback base. Never add a setting or a switch that polls faster: `DPARTY_STATS_TIME_SCALE` works only
  with the simulator or a loopback base.
- **No credentials, nothing personal** (III). The plugin has no token, cookie or credential and must not gain one
  without amending the constitution. Never open, print or copy any `.env` file or token store, the d-party
  repository's own environment files included. Logs hold resource keys, results, durations and path patterns only.
  No person's name or e-mail address, path from a developer's machine (write `%APPDATA%` or `<user>`) or list of
  software installed on a PC goes into the repository. **Scan before every push**:
  `uv run --frozen python scripts/scan_public.py --commits origin/main..HEAD` (tracked files, and the authors,
  messages and added lines of the commits to push; `tests/test_public_repo.py` runs the file scan too). Commits use the GitHub noreply address.
- **Test-first against fakes** (IV). Tests before the code they cover, by layer (`tests/domain`,
  `tests/application`, `tests/adapters/*`, `tests/e2e`); the suite passes with the network off; branch coverage at
  least 90 %; ruff clean (line length 120). Never replace `time.sleep` itself (`tests/conftest.py` fails such a
  test): patch the module's own name.
- **Clean Architecture** (V). HTTP never runs on the WebSocket thread: each request runs on a helper thread that the
  scheduler's worker waits for (at most 10 s).
- **Verified facts only** (VI). Every statement about Stream Dock or the d-party API says where it was verified, or
  is labelled "upstream" (`touchTap`, `systemDidWakeUp`) or "CI only" (macOS). Documents match the code.
- **Names.** The service is always written "d-party" (lower case, with the hyphen) in UI strings, documents and
  names; identifiers that cannot hold a hyphen use `dparty`. `tests/test_public_repo.py` checks the manifest, the
  property inspector and the README. Write "MiraBox Stream Dock" with a capital B; MiraBox and Stream Dock are named
  only to say what the plugin works with, and the README's first paragraph says it is not affiliated with or
  endorsed by MiraBox.
- **Pictures.** Change drawing only in `adapters/render/pictures.py` and what is drawn only in the presenter; ASCII
  text only (Pillow's built-in font). Mono (white on black) is the default theme, red the other. Regenerate and
  commit `docs/images` with `scripts/screenshots.py` (CI compares it on Linux).
- **Versions** agree in `pyproject.toml`, `manifest.json` and `src/dparty_stats/_version.py`
  (`tests/test_versions.py`). Add a `CHANGELOG.md` entry for user-visible changes.
- **UUIDs and setting keys** in `manifest.json` and the settings (`show`, `metric`, `days`, `series`, `window`,
  `theme`) never change after a release: placed controls would lose their settings.
- **MiraBox Stream Dock.** Install nothing outside the project, quit Stream Dock, copy into its plugins folder, push,
  tag or publish only when the user agrees.
- **Language.** English for code, comments, documents, UI strings and commit messages; Conventional Commits.

## Gotchas

- Stream Dock must be quit before replacing the binary, and reads `manifest.json` only at start-up.
- `setImage` has no per-state picture: the actions resend the whole picture when the view model changes and skip
  identical ones. A refresh thread redraws every control every 15 s so the "Nm ago" note moves on.
- The packaged Windows plugin has no console; logs go to `logs/plugin.log` next to the executable
  (`PLUGIN_LOG_DIR` moves them). The macOS binary is a console build (no Terminal window is expected; not observed).
- d-party sends no `ETag`, `Last-Modified` or `Cache-Control` today, so conditional requests are exercised only by
  the fake server. Its source caches period totals and daily series for 5 minutes by default, so those lag a little.
- The per-day series are always read with `days=30`; the 7-day window is the last 7 days of it. "Today" is the last
  day of the series (d-party's calendar), never the computer's clock.
- A redirect is a failed read (not followed); so is any answer that does not parse exactly as `data-model.md` says.
- A press always opens the real `https://d-party.net/stats`, even when `DPARTY_STATS_BASE_URL` points the API at a
  fake; `DPARTY_STATS_OPEN_LOG` records the address instead of starting a browser.
- `docs/images` is compared byte for byte on Linux only (Pillow's text differs by platform). On a Windows PC with
  network-filtering software, tests that talk to the local fake d-party server may fail at random with
  `ConnectionResetError` or a timeout; CI is the reference.
- `release.yml` takes the release notes from the `## [X.Y.Z]` section of `CHANGELOG.md` and fails without one.
