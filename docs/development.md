# Development

## Set-up

```bash
uv sync --frozen               # Python 3.12 (.python-version) and the locked dependencies (uv.lock)
uv run --frozen pytest -q      # every test, branch coverage (fails under 90 %); no device, network or Stream Dock
uv run --frozen ruff check . && uv run --frozen ruff format --check .
```

`uv run --frozen pytest -q --no-cov tests/domain` runs a part of the suite without the coverage gate. Dependencies:
websocket-client, Pillow and certifi; for development pytest, pytest-cov, ruff, websockets (the fake Stream Dock) and
PyInstaller. `uv.lock` resolves nothing published less than a day before (`exclude-newer = "1 day"`).

On a PC with network-filtering software that inspects local traffic (seen on Windows on 2026-12-24), a few tests
that talk to the local fake d-party server may fail at random with `ConnectionResetError` or a timeout, different
ones on every run. CI's runners do not have that software. The comparison of `docs/images` with what the code draws
runs on Linux only (Pillow draws text slightly differently on Windows and macOS).

### Dev Container

`.devcontainer/` (Ubuntu with uv, gh and Claude Code) runs `uv sync --frozen` after it is created and sets
`DPARTY_STATS_SIMULATOR=1`, so a plugin started there shows invented figures and never reaches d-party.net. Your
`~/.claude` and `~/.config/gh` are bind-mounted.

### Maintenance and releases

`.claude/skills/maintenance/SKILL.md` (`/maintenance`) and `.claude/skills/release/SKILL.md` (`/release`).

## Commands

```bash
uv run --frozen python scripts/screenshots.py            # write docs/images (the README's pictures)
uv run --frozen python scripts/screenshots.py --check    # exit 1 when docs/images is not what the code draws now
uv run --frozen python scripts/exe_smoke.py              # the built binary in dist/ against a fake Stream Dock
uv run --frozen python scripts/exe_smoke.py -- python main.py   # the same smoke test on the source
uv run --frozen python scripts/licenses.py --platform windows-x86_64 --build build/main \
    --out dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
uv run --frozen python scripts/package.py plugin --win dist/d-party-stats.exe \
    --licenses dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
uv run --frozen python scripts/scan_public.py --commits origin/main..HEAD   # before every push: nothing personal
```

- `scripts/screenshots.py` runs the simulator through the real scheduler (on a fixed clock), presenter and renderer,
  and writes `keys-mono.png`, `keys-red.png`, `knobs-mono.png`, `knobs-red.png` and `knob-states.png`.
- `scripts/exe_smoke.py` runs two scenarios: the simulator (`DPARTY_STATS_SIMULATOR=1`) and the real HTTP client,
  with its TLS set-up from certifi, against a local fake d-party (`DPARTY_STATS_BASE_URL` on 127.0.0.1). Each time it
  places a live knob, a totals key and a trend knob with a temporary log folder and an open log, and checks the
  registration, that pictures of the exact sizes arrive, that a press records the stats page (no browser), that the
  plugin exits with code 0 when the connection closes and that its log has no error; the second scenario also checks
  that figures were read. It never reaches d-party.net or a real Stream Dock.
- `scripts/licenses.py` writes the full licence texts of everything a PyInstaller build bundles, traced from
  PyInstaller's tables of contents in the build folder. Run it after PyInstaller, on the system the binary is for
  (`--platform windows-x86_64` or `macos-arm64`). When anything bundled has no licence text it names it, writes
  nothing and exits 1.
- `scripts/package.py plugin` writes `dist/com.unotakashi.d-party-stats.sdPlugin.zip`: the plugin folder with the
  binaries given (`--win`, `--mac`), `LICENSE`, `THIRD_PARTY_NOTICES.md` and `THIRD_PARTY_LICENSES.txt` (joined from
  the `--licenses` files). Logs, `*.env` files and binaries left in the plugin folder are never packed.
  `--require-all` (releases) fails unless both binaries and both licence files are given; `--check-tag vX.Y.Z` fails
  unless the tag matches the version.
- `scripts/scan_public.py` scans the files git tracks (so `git add` new files first) for home-folder paths, Windows
  user folders, WSL paths and e-mail addresses other than no-reply ones, reads UTF-16 files too and reports files that
  are not text for a check by hand. `--commits origin/main..HEAD` also checks what the commits about to be pushed would
  publish: their authors and committers, messages and added lines. Extra words to look for, such as a name, can be
  given without committing them: `--words-file <file>` (one per line) or `SCAN_PUBLIC_WORDS` (comma-separated). Exit
  code 1 on any finding. Lists of installed software are not recognised: look at new files before a push.

## Layout

```
main.py, main.spec                         entry point and PyInstaller build (d-party-stats.exe / d-party-stats)
src/dparty_stats/                          the plugin, in the layers below
com.unotakashi.d-party-stats.sdPlugin/     manifest, property inspector, images (what Stream Dock loads)
.specify/, specs/                          GitHub Spec Kit: constitution; the feature's spec, research, design, plan
design/                                    icon and mockup sources; design/final holds the plugin's icons
docs/                                      this file, testing-macos.md, images/ (the README's pictures)
scripts/                                   screenshots, smoke test, licence texts, packaging, public scan
packaging/licenses/                        licence texts the build environment does not ship
tests/                                     by layer, end to end, fakes and repository-wide checks
.github/, .devcontainer/, .claude/skills/  CI, the Dev Container, the maintenance and release runbooks
```

## Layers and the dependency rule

```
domain  <-  application  <-  adapters  <-  composition root (src/dparty_stats/main.py)
```

- `domain/`: pure Python (no I/O, threads, clocks, HTTP, Pillow or WebSocket). `stats.py` (the resources: endpoint
  and `days`; periods, windows; parsing and validating answers), `gate.py` (the request allow-list and the allowed
  bases), `backoff.py` (the 60 s interval, the back-off schedule, the `Retry-After` clamp), `controls.py` (settings,
  the resources a control needs, knob steps, the stats page address, the four states), `text.py` (figure formats,
  ages such as "3m ago").
- `application/`: imports only the domain and the standard library (plus `threading`). `ports.py` (`StatsSource`,
  `Clock`, `Browser`, `Log`), `scheduler.py` (one entry per resource shared by every control, subscriptions, the one
  worker thread that reads, back-off, wake), `presenter.py` (readings and settings into plain view models).
- `adapters/`: `dparty/client.py` (urllib through the gate, no cookie handler, redirects refused, certifi, 10 s
  deadline, at most 256 KiB, conditional requests), `dparty/connect.py` (racing the host's IPv4 and IPv6 addresses),
  `dparty/simulator.py` (invented figures), `render/pictures.py`
  (Pillow pictures from plain view models, themes mono and red, ASCII text in Pillow's built-in font),
  `system/browser.py` (the system browser, or the open log), `system/clock.py` (the system clock, optionally sped
  up), `streamdock/runtime.py` (WebSocket connection and event dispatch, derived from the MiraboxSpace SDK),
  `streamdock/actions.py` (one action class for live, totals and trend, on keys and knobs).
- `src/dparty_stats/main.py` wires the client or the simulator, the browser and the clock from the environment. The
  root `main.py` only puts `src` on the path.

`tests/test_architecture.py` enforces the rule: inner layers never import outer ones, the renderer imports neither
the domain nor the application, the d-party and system adapters import neither the Stream Dock nor the render
adapter, `certifi` is used only by the d-party client and `webbrowser` only by the browser adapter.

## Tests

| Folder or file | What it tests, and with what |
|---|---|
| `tests/domain/` | the gate, parsing, back-off, controls and text formats: pure functions, no fakes needed |
| `tests/application/` | the scheduler and the presenter, with `fakes.py`: `FakeClock` (moved by hand), `FakeSource` (answers from a table, records every call), `FakeLog`, `FakeBrowser` |
| `tests/adapters/dparty/` | the client against the fake d-party server (the headers, no cookie, conditional requests and `304`; failures: redirects not followed, `4xx`, `429` and `503` with `Retry-After`, `5xx`, unexpected answers, oversized or slow answers, a closed port; refused requests never reach the server); the simulator |
| `tests/adapters/render/` | every picture at its exact size, in every state and theme; shortening; ASCII only |
| `tests/adapters/streamdock/` | the runtime with a fake socket; the actions with a fake plugin, the real scheduler, a fake clock and source |
| `tests/adapters/system/` | the browser adapters and the clock (and its guarded time scale) |
| `tests/e2e/test_e2e.py` | `main.py` in its own process between a fake Stream Dock (a websockets server in the test) and the fake d-party, with the clock 30 times faster (a minute is 2 s): figures, knob turns, presses, a failing service, only allow-listed requests and never two for one resource within a (scaled) minute |
| `tests/e2e/scenario.json` | the scenario for the Stream Dock skill's `fake-streamdock.mjs` (below) |
| `tests/fakes/fake_dparty.py` | the fake d-party: the seven endpoints on `127.0.0.1`, every request recorded, canned answers per path (status, headers, body, delay, a dripping body), ETags |
| `tests/test_*.py` | repository-wide: the dependency rule, the gate against the contract, versions, the public scan and the "d-party" spelling, the plugin folder, packaging and `main.spec`, `scripts/licenses.py`, the smoke test on the source, `docs/images`, the workflows, the composition root |

`tests/conftest.py` fails any test that replaces `time.sleep` itself (it would make every background thread spin):
patch the module's own name instead (`main.sleep`). No test reaches d-party.net.

## Running without d-party or Stream Dock

Environment switches (read by `src/dparty_stats/main.py`):

| Variable | Effect |
|---|---|
| `DPARTY_STATS_SIMULATOR=1` | invented figures from `adapters/dparty/simulator.py`; no network |
| `DPARTY_STATS_BASE_URL` | the API base for tests: only `http://127.0.0.1:<port>`, `http://[::1]:<port>` or `http://localhost:<port>`. Anything else is ignored with a warning in the log, and the real `https://d-party.net` is used. A press still opens the real stats page. |
| `DPARTY_STATS_OPEN_LOG=<file>` | a press appends the page address to the file instead of starting a browser |
| `DPARTY_STATS_TIME_SCALE=<1 to 1000>` | the scheduler's clock runs that many times faster; honoured only with the simulator or a loopback base, otherwise ignored with a warning, so the real service is never read more than once a minute per statistic |
| `PLUGIN_LOG_DIR=<folder>` | where `plugin.log` goes (default: `logs/` next to the executable; from the source, `logs/` in the repository root) |

The plugin with the simulator against the Stream Dock skill's fake Stream Dock (`<skill>` is the skill's
`building-streamdock-integrations` folder; Node.js 24 or later):

```bash
DPARTY_STATS_SIMULATOR=1 node <skill>/scripts/fake-streamdock.mjs \
    --plugin-dir com.unotakashi.d-party-stats.sdPlugin --scenario tests/e2e/scenario.json \
    -- uv run --frozen python main.py
node <skill>/scripts/check-plugin.mjs com.unotakashi.d-party-stats.sdPlugin   # checks the plugin folder
```

More runnable scenarios: [specs/001-d-party-stats/quickstart.md](../specs/001-d-party-stats/quickstart.md).

## Talking to the real d-party

Tests, CI and development runs never call d-party.net. A run from the source without `DPARTY_STATS_SIMULATOR` and
`DPARTY_STATS_BASE_URL` reads the real service; do that only with the user's consent: read-only, a few requests at a
time, with the plugin's User-Agent (constitution, principle I). To see the real figures, install a build in Stream
Dock (below). A new request goes into `src/dparty_stats/domain/gate.py` and
`specs/001-d-party-stats/contracts/d-party.md` in the same change, and only if it is a `GET` of public statistics.

## Building

PyInstaller does not cross-compile: build the Windows binary on Windows and the macOS binary on macOS, or let CI do
both.

```bash
uv run --frozen pyinstaller --noconfirm main.spec     # dist/d-party-stats.exe on Windows, dist/d-party-stats on macOS
uv run --frozen python scripts/exe_smoke.py           # the binary against a fake Stream Dock and a fake d-party
uv run --frozen python scripts/licenses.py --platform windows-x86_64 --build build/main \
    --out dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
uv run --frozen python scripts/package.py plugin --win dist/d-party-stats.exe \
    --licenses dist/THIRD_PARTY_LICENSES-windows-x86_64.txt
```

On macOS use `--platform macos-arm64` and `--mac dist/d-party-stats`. The Windows binary has no console window (its
log is the only output); the macOS binary is a console build, which Stream Dock is expected to start without opening
a Terminal window (not observed on a Mac).

CI (`.github/workflows/ci.yml`, on pushes to `main` and pull requests) runs `test.yml` (on Linux: ruff, the tests
with coverage, the check that `docs/images` is up to date) and `build.yml` (on Windows and on macOS (arm64): the
tests, PyInstaller, the smoke test, the licence texts; then, on Linux, one zip with both binaries and
`SHA256SUMS.txt`, kept as the `release-files` artifact). macOS is built and smoke-tested there only.

### Installing for a local try

1. Quit MiraBox Stream Dock completely (right-click its tray icon, Quit).
2. Unzip `dist/com.unotakashi.d-party-stats.sdPlugin.zip` into `%APPDATA%\HotSpot\StreamDock\plugins\`, replacing
   the `com.unotakashi.d-party-stats.sdPlugin` folder if there is one.
3. Start Stream Dock: it reads the manifest only at start-up. Logs: `logs/plugin.log` next to the executable.

Coding agents do this only when the user asks (constitution, Development Workflow).

## Images

- README pictures: `scripts/screenshots.py` writes `docs/images`; commit them after changing the renderer or the
  presenter. CI's test job regenerates them on Linux and fails on any difference.
- Plugin icons (`com.unotakashi.d-party-stats.sdPlugin/static/img`): exported from `design/final/*.svg` with the
  Stream Dock skill's `svg-tools.mjs export --plugin-dir com.unotakashi.d-party-stats.sdPlugin design/final`. CI
  cannot reproduce this step and does not compare them.
- Design rounds and the user's choices:
  [specs/001-d-party-stats/design.md](../specs/001-d-party-stats/design.md).

## Releasing

1. Bump the version in `pyproject.toml`, `com.unotakashi.d-party-stats.sdPlugin/manifest.json` and
   `src/dparty_stats/_version.py` (`tests/test_versions.py` checks they agree), run `uv lock`, and move the
   CHANGELOG entries into a dated `## [X.Y.Z] - YYYY-MM-DD` section (the release notes are taken from it).
2. Merge with green CI, then `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. `release.yml` runs the tests again, builds Windows and macOS, checks the tag against the version, and publishes
   the zip, `SHA256SUMS.txt` and build provenance. Check: `sha256sum -c SHA256SUMS.txt`,
   `gh attestation verify com.unotakashi.d-party-stats.sdPlugin.zip --repo Uno-Takashi/MiraBox-d-party-Stats-Plugin`.

The release runbook (`.claude/skills/release/SKILL.md`) does all of it and asks before anything public happens.

## Specs (GitHub Spec Kit 1.5.1)

The rules every change is checked against: `.specify/memory/constitution.md`. The feature folder
`specs/001-d-party-stats/` holds `spec.md`, `research.md` (feasibility, sources, probes, decisions), `design.md` and
`design/`, `plan.md`, `data-model.md`, `contracts/` (`d-party.md`: every request; `streamdock.md`: events, commands,
the manifest), `quickstart.md` (how to run and try it), `checklists/` and `tasks.md`. In Claude Code the commands are
the `/speckit-<command>` skills in `.claude/skills/`.

New or changed behaviour starts with `speckit-specify` (a new feature folder), then `speckit-plan`,
`speckit-tasks`, `speckit-analyze`, the work and `speckit-converge`. For a defect or a code-only fix, point
`.specify/feature.json` at the existing folder, update its documents (contract, research, tasks), run
`speckit-analyze`, then change the code, run the tests and `speckit-converge`, and update README.md and
CHANGELOG.md.

A fresh clone has no `.specify/feature.json` (Spec Kit git-ignores it). Before any Spec Kit command other than
`speckit-constitution` and `speckit-specify`, write it for the feature you work on, and never re-run
`speckit-specify` for that (it would create a second folder):

    echo '{"feature_directory": "specs/001-d-party-stats"}' > .specify/feature.json
    bash .specify/scripts/bash/check-prerequisites.sh --json --paths-only   # FEATURE_DIR must name the folder
