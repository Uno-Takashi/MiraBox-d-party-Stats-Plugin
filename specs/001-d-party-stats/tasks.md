# Tasks: d-party Stats

**Input**: Design documents from `specs/001-d-party-stats/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md, design.md

**Tests**: required (constitution IV, spec FR-017): every story lists its tests first; they must fail before the
code exists.

**Organization**: by user story; each phase names the Stream Dock skill step it follows (`steps/NN-*.md`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1 live, US2 totals, US3 trend

## Phase 1: Setup (Shared Infrastructure) - skill step 6

**Purpose**: repository layout, tooling, the plugin folder and the chosen icons

- [x] T001 Create `pyproject.toml` (Python 3.12, websocket-client, Pillow, certifi; dev: pytest, pytest-cov, ruff, websockets, pyinstaller; `exclude-newer = "1 day"`, coverage gate 90 % branch, ruff line length 120), `uv.lock`, and extend `.gitignore` from the skill's `assets/python/gitignore`
- [x] T002 [P] Create the package skeleton `src/dparty_stats/__init__.py`, `src/dparty_stats/_version.py` (0.1.0), `src/dparty_stats/{domain,application,adapters}/__init__.py`, the entry point `main.py` and `tests/conftest.py`
- [x] T003 [P] Write `com.unotakashi.d-party-stats.sdPlugin/manifest.json` per `contracts/streamdock.md` Manifest (three actions, controllers Keypad and Knob, CodePath `d-party-stats.exe` / `d-party-stats`), from the skill's `assets/manifest.json`
- [x] T004 Copy the icons the user chose (colour round 1 in `design.md`) into `design/final/` under the image names (`plugin.svg`, `category.svg`, `icon-live.svg`, `icon-totals.svg`, `icon-trend.svg`, `glyph-*.svg` if the key faces use them) and export them with `svg-tools.mjs export --plugin-dir com.unotakashi.d-party-stats.sdPlugin design/final`; record it in `design.md`
- [x] T005 Run `check-plugin.mjs com.unotakashi.d-party-stats.sdPlugin` until it reports no errors
- [x] T006 [P] Write `tests/test_versions.py` (versions agree in `pyproject.toml`, `manifest.json`, `_version.py`) and `tests/test_architecture.py` (domain <- application <- adapters; the renderer imports neither domain nor application)
- [x] T007 [P] Write `scripts/scan_public.py` and `tests/test_public_repo.py`: tracked files hold no home-folder path, Windows user folder or e-mail address other than `noreply` ones (constitution III), and the user-facing files (manifest, property inspector, README) write the service only as "d-party" (FR-016)
- [x] T008 [P] Add `.github/dependabot.yml`, `.github/ISSUE_TEMPLATE/`, `.github/pull_request_template.md` and `.devcontainer/` following the GitHub Monitor plugin

---

## Phase 2: Foundational (Blocking Prerequisites) - skill steps 7, 8, 13

**Purpose**: the request gate, answer parsing, the scheduler, the d-party client and the Stream Dock runtime

**CRITICAL**: no user story work begins until this phase is complete

### Tests for the foundation

- [x] T009 [P] Write the fakes: `tests/fakes/fake_dparty.py` (a local `http.server` in a thread serving the seven endpoints from a mutable table, recording every request, able to answer 304, 429 with `Retry-After`, 503, a redirect, bad JSON, an oversized body and a slow answer) and the fake Stream Dock (a websockets server that records commands and plays events) inside `tests/e2e/test_e2e.py` and `scripts/exe_smoke.py`
- [x] T010 [P] Write `tests/domain/test_gate.py`: every request of `contracts/d-party.md` is allowed; other methods, paths, hosts, schemes, query parameters, `days` outside 1 to 365 or not plain digits are refused; `DPARTY_STATS_BASE_URL` accepted only for loopback `http` bases
- [x] T011 [P] Write `tests/test_gate_contract.py`: the gate's allow-list equals the table in `contracts/d-party.md`
- [x] T012 [P] Write `tests/domain/test_stats.py`: resource keys, paths and `days` per `data-model.md Resource.key` and `data-model.md Resource.days`; parsing per `data-model.md Count.value` (ints only, no bools, 0 <= n < 10^12) and `data-model.md Series.days` (1 to 400 items, strictly increasing dates); every unexpected answer is a parse error
- [x] T013 [P] Write `tests/domain/test_backoff.py`: 60, 120, 240, 480, 900 s per `data-model.md ResourceState.failures`; `Retry-After` in seconds and as an HTTP date, clamped to 3600 s
- [x] T014 [P] Write `tests/domain/test_text.py`: figure candidates per `data-model.md` "Figure formats" (52,827; 486,301 -> 486.3k, 486k; 1,234,567 -> 1.235M, 1.23M; 1,000 -> 1k), ages ("0m ago" to "59m ago", "2h ago")
- [x] T015 [P] Write `tests/application/test_scheduler.py` with a fake clock and an in-memory source: never two reads of one resource within 60 s (`data-model.md ResourceState.last_attempt`, `ResourceState.next_due`); one read at a time; no reads without subscribers; a new subscriber waits 0.6 s (`data-model.md ResourceState.subscribed_at`); fast re-subscriptions read only the last resource; back-off and `Retry-After`; `ETag` / `Last-Modified` sent back and `304` kept as a good read (`data-model.md ResourceState.validators`); wake makes subscribed resources due (still 60 s apart); subscribers are told after each read
- [x] T016 [P] Write `tests/adapters/dparty/test_client.py` against the fake server: the User-Agent and `Accept` headers, no cookie, conditional headers, 200 / 304 / 429 / 503 / 3xx (not followed) / bad JSON / oversized body / timeout outcomes, a refused request never reaches the server, base URL selection from `DPARTY_STATS_BASE_URL`
- [x] T017 [P] Write `tests/adapters/streamdock/test_runtime.py`: registration with the start arguments, event dispatch to handlers, commands sent as JSON, from the skill's `assets/python/tests`

### Implementation for the foundation

- [x] T018 [P] Implement `src/dparty_stats/domain/gate.py` (the allow-list and the allowed base URLs)
- [x] T019 [P] Implement `src/dparty_stats/domain/stats.py` (resources per `data-model.md Resource.key`, `data-model.md Resource.path`, `data-model.md Resource.days` and `data-model.md Resource.kind`; parsing and validation per `data-model.md Count.value` and `data-model.md Series.days`)
- [x] T020 [P] Implement `src/dparty_stats/domain/backoff.py` (the schedule per `data-model.md ResourceState.failures`, the `Retry-After` clamp)
- [x] T021 [P] Implement `src/dparty_stats/domain/text.py`
- [x] T022 Implement `src/dparty_stats/application/ports.py` (StatsSource, Browser, Clock, Log)
- [x] T023 Implement `src/dparty_stats/application/scheduler.py` (entries with `data-model.md ResourceState.last_attempt`, `data-model.md ResourceState.next_due`, `data-model.md ResourceState.failures`, `data-model.md ResourceState.validators`, `data-model.md ResourceState.subscribed_at`, `data-model.md ResourceState.read_at`, `data-model.md ResourceState.subscribers`; subscriptions, the worker thread, back-off, wake)
- [x] T024 Implement `src/dparty_stats/adapters/dparty/client.py` (urllib opener without cookies or redirects, certifi, gate, conditional requests, 10 s timeout, 256 KiB cap) and `src/dparty_stats/adapters/dparty/simulator.py` (invented figures)
- [x] T025 [P] Implement `src/dparty_stats/adapters/system/browser.py` (webbrowser, or `DPARTY_STATS_OPEN_LOG`) and `src/dparty_stats/adapters/system/clock.py` (`DPARTY_STATS_TIME_SCALE` honoured only with the simulator or a loopback base)
- [x] T026 Implement `src/dparty_stats/adapters/streamdock/runtime.py` from the skill's `assets/python/streamdock.py`, with logging to `PLUGIN_LOG_DIR` or a file next to the executable
- [x] T027 Implement the composition root `src/dparty_stats/main.py`; run `fake-streamdock.mjs` and see the plugin register (skill step 7)

**Checkpoint**: the foundation's tests pass; the plugin registers with a fake Stream Dock

---

## Phase 3: User Story 1 - Live activity on a knob and a key (Priority: P1) - skill steps 9 to 12

**Goal**: users connected and rooms open, on knobs (both) and keys (as chosen), press opens the stats page

**Independent Test**: spec story 1: the fake Stream Dock and the fake d-party server with fixed live figures

### Tests for User Story 1

- [x] T028 [P] [US1] Write `tests/domain/test_controls.py` (live part): settings validation and defaults per `data-model.md Settings.show` and `data-model.md Settings.theme`; the live resources; the page address `https://d-party.net/stats`; the four states per `data-model.md` "States and transitions"
- [x] T029 [P] [US1] Write `tests/application/test_presenter.py` (live part): view models for loading, ok, stale ("Nm ago" from the oldest reading) and offline; a redraw only when the picture changes
- [x] T030 [P] [US1] Write `tests/adapters/render/test_pictures.py` (live part): LiveKnob 176x112 and LiveKey 144x144 for every state and both themes; the longest candidate that fits is drawn
- [x] T031 [P] [US1] Write `tests/adapters/streamdock/test_actions.py` (live part): willAppear subscribes and draws `--`, keyUp / dialUp / touchTap open the page, dialRotate changes nothing and requests nothing, the same picture is not sent twice, willDisappear and deleteAction unsubscribe

### Implementation for User Story 1

- [x] T032 [US1] Implement the live part of `src/dparty_stats/domain/controls.py` (settings per `data-model.md Settings.show`, `data-model.md Settings.theme`; resources; page address; state)
- [x] T033 [US1] Implement the live part of `src/dparty_stats/application/presenter.py`
- [x] T034 [US1] Implement `src/dparty_stats/adapters/render/pictures.py` (with its `THEMES` table) for LiveKnob (layout A) and LiveKey, themes mono and red per `design.md`
- [x] T035 [US1] Implement `src/dparty_stats/adapters/streamdock/actions.py` (one dispatcher for all actions per `data-model.md Control.action`, `data-model.md Control.controller` and `data-model.md Control.visible`: events of `contracts/streamdock.md`, image de-duplication, `showAlert` when no browser started)
- [x] T036 [US1] Write the property inspector `com.unotakashi.d-party-stats.sdPlugin/propertyInspector/index.html`, `pi.js`, `pi.css` from the skill's `assets/property-inspector/`, with the live rows (Show, Theme)
- [x] T037 [US1] Add the live scenario to `tests/e2e/test_e2e.py`: `main.py` between the fake Stream Dock and the fake server; the knob shows the figures within 5 s of willAppear (SC-001) and follows a change; a press records `https://d-party.net/stats`

**Checkpoint**: story 1 works on its own

---

## Phase 4: User Story 2 - Period totals with the period on the knob (Priority: P2) - skill steps 9 to 12

**Goal**: users, rooms and reactions for 1, 7, 30 or 365 days; the knob steps the period and saves it

**Independent Test**: spec story 2: the fake server serves different totals per period; turn the knob through them

### Tests for User Story 2

- [x] T038 [P] [US2] Extend `tests/domain/test_controls.py`: `data-model.md Settings.metric` and `data-model.md Settings.days` validation and defaults; knob steps clamp at 1 and 365; a key subscribes only to its metric, a knob to all three; the page address `?days=<days>`
- [x] T039 [P] [US2] Extend `tests/application/test_presenter.py`: TotalsKnob and TotalsKey view models, the period label and index, a turn to an unread period draws `--` at once
- [x] T040 [P] [US2] Extend `tests/adapters/render/test_pictures.py`: TotalsKnob (layout A, five digits whole) and TotalsKey in every state and theme
- [x] T041 [P] [US2] Extend `tests/adapters/streamdock/test_actions.py`: dialRotate steps and clamps, redraws once per event, saves with `setSettings`; a fast series of turns reads only the period left showing (with the scheduler's settle delay); presses open the page for the shown period

### Implementation for User Story 2

- [x] T042 [US2] Implement the totals part of `src/dparty_stats/domain/controls.py` (`data-model.md Settings.metric`, `data-model.md Settings.days`, knob steps)
- [x] T043 [US2] Implement the totals part of `src/dparty_stats/application/presenter.py`
- [x] T044 [US2] Draw TotalsKnob and TotalsKey in `src/dparty_stats/adapters/render/pictures.py`
- [x] T045 [US2] Handle the totals turn and `setSettings` in `src/dparty_stats/adapters/streamdock/actions.py`
- [x] T046 [US2] Add the totals rows (Figure, Period) to the property inspector
- [x] T047 [US2] Add the totals scenario to `tests/e2e/test_e2e.py`: turn through every period, each new period's picture arrives within 0.2 s of the turn (SC-003), the ends clamp, a press records `?days=30`

**Checkpoint**: stories 1 and 2 work on their own

---

## Phase 5: User Story 3 - Daily trend with today's figure (Priority: P3) - skill steps 9 to 12

**Goal**: today's figure and 7 or 30 bars for entries or rooms per day; the knob switches the window and saves it

**Independent Test**: spec story 3: the fake server serves a known 30-day series

### Tests for User Story 3

- [x] T048 [P] [US3] Extend `tests/domain/test_controls.py`: `data-model.md Settings.series` and `data-model.md Settings.window` validation and defaults; the window is the last 7 or 30 days of the 30-day series; bars normalised to the largest (all 0 when every count is 0); today is the last item; a short series pads with empty bars
- [x] T049 [P] [US3] Extend `tests/application/test_presenter.py`: TrendKnob and TrendKey view models; a window switch redraws without a request
- [x] T050 [P] [US3] Extend `tests/adapters/render/test_pictures.py`: TrendKnob (layout A) and TrendKey with 7 and 30 bars, today's bar marked, every state and theme
- [x] T051 [P] [US3] Extend `tests/adapters/streamdock/test_actions.py`: dialRotate switches the window, clamps, saves with `setSettings`; presses open `?days=<window>`

### Implementation for User Story 3

- [x] T052 [US3] Implement the trend part of `src/dparty_stats/domain/controls.py` (`data-model.md Settings.series`, `data-model.md Settings.window`, bars)
- [x] T053 [US3] Implement the trend part of `src/dparty_stats/application/presenter.py`
- [x] T054 [US3] Draw TrendKnob and TrendKey in `src/dparty_stats/adapters/render/pictures.py`
- [x] T055 [US3] Handle the trend turn in `src/dparty_stats/adapters/streamdock/actions.py`
- [x] T056 [US3] Add the trend rows (Series, Window) to the property inspector
- [x] T057 [US3] Add the trend scenario to `tests/e2e/test_e2e.py`: 7 and 30 bars, a new day appears after the fake server's series moves on

**Checkpoint**: all three stories work on their own

---

## Phase 6: Polish & Cross-Cutting Concerns - skill steps 13 to 17

- [x] T058 Add the failure scenario to `tests/e2e/test_e2e.py` (with `DPARTY_STATS_TIME_SCALE`): the fake server fails, pictures turn stale with "Nm ago" (offline when nothing was read), back off, recover; the server saw only allow-listed requests and never two for one resource within a (scaled) minute (SC-002, SC-004)
- [x] T059 Write `tests/e2e/scenario.json` and run quickstart scenario 3 (`fake-streamdock.mjs` with the simulator): every image at its exact size
- [x] T060 Reach branch coverage of at least 90 % and clean `ruff check` / `ruff format --check`
- [x] T061 [P] Write `main.spec` (PyInstaller one-file `d-party-stats`), `scripts/exe_smoke.py` (the binary against the fake Stream Dock and the fake server), `scripts/package.py` (the plugin folder with both binaries, one zip, checksums), `scripts/licenses.py` and `THIRD_PARTY_NOTICES.md` with `packaging/licenses/` (bundled packages and runtime), following the GitHub Monitor plugin (skill step 14)
- [x] T062 [P] Write `.github/workflows/test.yml` (lint, tests with coverage and the docs/images check on Ubuntu), `.github/workflows/build.yml` (the tests, PyInstaller and the smoke test on Windows and macOS, the zip as an artifact) and `.github/workflows/release.yml` (on a tag only; run only if the user asks), actions pinned to commit SHAs (skill step 15)
- [x] T063 Build the Windows binary and, with the user's consent, quit Stream Dock, copy the plugin folder into `%APPDATA%\HotSpot\StreamDock\plugins\` and start Stream Dock (skill step 14)
- [x] T064 Check every acceptance scenario on the device with the user against d-party.net/stats; run for an hour and read the log (SC-001, SC-003, SC-005, SC-006, SC-007); record the results in `research.md` (skill step 16)
- [x] T065 [P] Write `docs/testing-macos.md` from the skill's `assets/doc-testing-platform.md`
- [x] T066 [P] Write `scripts/screenshots.py` (pictures from the simulator into `docs/images/`), `README.md` (first paragraph: not affiliated with or endorsed by MiraBox; "d-party" written as such), `docs/development.md`, `AGENTS.md` with `CLAUDE.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md` from the skill's templates (skill step 17)
- [x] T067 [P] Add `.claude/skills/maintenance/SKILL.md` and `.claude/skills/release/SKILL.md` runbooks following the GitHub Monitor plugin
- [x] T068 Run `speckit-converge`; bring the Spec Kit documents and the root documents in line with the code
- [x] T069 Review the change recursively (independent reviewers, excluding the initial commit) and fix until no problem remains; run `scripts/scan_public.py`; then push, open the pull request, wait for CI to pass and merge
- [ ] T070 Report to the user in Japanese with every claim verified (skill step 18)

---

## Review fixes (appended 2026-12-24, after the first review of the pull request)

- [x] T071 Make the client's 10 s timeout cover the whole request (a helper thread; an abandoned request shuts its sockets and sends nothing more) and add a slow-headers test in `tests/adapters/dparty/test_client.py`
- [x] T072 Keep `Retry-After` apart from the back-off (`data-model.md Scheduler.retry_until`, for every resource), count it from the answer, never shorten it on wake, and cap its digits, in `src/dparty_stats/application/scheduler.py` and `src/dparty_stats/domain/backoff.py`
- [x] T073 Fit today's figure on the trend knob so its caption clears the window label (`trend_today` in `src/dparty_stats/adapters/render/pictures.py`) with a test
- [x] T074 Hide a control under its drawing lock (`src/dparty_stats/adapters/streamdock/actions.py`); match whole strings in the gate, stats and controls regexes
- [x] T075 No proxy for a loopback base; the real base keeps the system proxy settings (`contracts/d-party.md`)
- [x] T076 Log every read with its result and duration (scheduler), for the device check
- [x] T077 Smoke-test the binary's real HTTP client against a local fake d-party too (`scripts/exe_smoke.py`)
- [x] T078 Write regular-file modes and a Unix origin into the zip (`scripts/package.py`); upload the build's `PKG-00.toc`; record this plugin's Windows file list in `tests/data/`
- [x] T079 Close the gaps of `scripts/scan_public.py` (paths without a trailing slash, WSL paths, UTF-16 files, commit authors with `--commits`)
- [x] T080 Correct the leftovers from the GitHub Monitor plugin (release notes, runbooks, templates) and the Spec Kit documents (constitution 1.0.1: CI on pull requests and pushes to `main`)

- [x] T081 Race the host's addresses (`src/dparty_stats/adapters/dparty/connect.py`, RFC 8305) so a dead IPv6 route cannot stall reads, with `tests/adapters/dparty/test_connect.py`
- [x] T082 Fix the release packager's check of the licence texts (`scripts/package.py` against the header `scripts/licenses.py` writes) and build the test fixture with `licenses.render`
- [x] T083 Register sockets with the guard as soon as they exist (the TLS socket before its handshake); a test that a request abandoned during connect never reaches the server
- [x] T084 A broken Retry-After date never stops the back-off; a reading older than two minutes is drawn stale; ages in days from two days; the smoke test reports a plugin that does not exit
- [x] T085 `scripts/scan_public.py --commits` also scans commit messages and every added line; the end-to-end test checks the 30 bars and a new day

- [x] T086 A monotonic clock that counts sleep on macOS too (`CLOCK_MONOTONIC` in `src/dparty_stats/adapters/system/clock.py`), so a sleep counts toward the 60 s rule, Retry-After holds and the ages of readings (`data-model.md ResourceState.read_at`); a test that the worker sleeps through a Retry-After hold
- [x] T087 The commit scan follows the diff structure (headers, hunks, C-quoted and non-ASCII names, fixed diff prefixes, merges, UTF-8 output, lines split only at line feeds) with a test on a real repository that also runs on Windows; the connect tests model Windows' and Linux' ways of reporting a failed connect; a test that HTTPS through a proxy checks the tunnel host's certificate

- [ ] T088 Record an hour-long run on the device with the d-party page shown (SC-006); the runs of 2026-12-24 lasted six and seven minutes before the computer slept and the page was switched

## Dependencies & Execution Order

- Phase 1 first (T004 waits for the user's colour pick; the rest of Phase 1 does not).
- Phase 2 after Phase 1; it blocks every story.
- Stories in priority order US1 -> US2 -> US3: they share `controls.py`, `presenter.py`, `pictures.py`, `actions.py`
  and the property inspector, so each story extends what the previous one built; each is still testable alone.
- Phase 6 after the stories; T063 and T064 need the user; T069 last but one.

### Parallel opportunities

- Phase 1: T002, T003, T006, T007, T008 together.
- Phase 2: the tests T009 to T017 together, then the domain modules T018 to T021 together.
- In each story, its test tasks marked [P] together.
- Phase 6: T061, T062, T065, T066, T067 together.

## Implementation Strategy

- MVP: Phases 1 and 2 and story 1 (live figures on the control bar).
- Then story 2, story 3, and the polish phase; device checks with the user once all three stories pass against the
  fakes.
