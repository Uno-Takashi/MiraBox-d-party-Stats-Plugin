# Implementation Plan: d-party Stats

**Branch**: `feat/initial` (feature folder `specs/001-d-party-stats`) | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

**Note**: written by following the `speckit-plan` command, with the Stream Dock skill's additions.

## Summary

A read-only MiraBox Stream Dock plugin that shows d-party's public statistics: users connected and rooms open now
(live), users, rooms and reactions over 1, 7, 30 or 365 days (totals, the period on the knob), and entries or rooms
per day over 7 or 30 days with today's figure (trend, the window on the knob); every press opens the d-party stats
page. The feasibility verdict, approved on 2026-12-24, is **go** ([research.md](./research.md)): the figures come
from d-party's own public statistics API (`GET https://d-party.net/api/v1/statistics/*`, no authentication), polled
every 60 seconds; period figures can lag by up to the backend's 5-minute cache; no conditional request is possible
today; macOS is CI only. Every request passes a request gate (allow-list) in the domain layer; one scheduler shares
each resource between all controls and reads one at a time. The pictures follow [design.md](./design.md): filled
icons, the d-party mark as the plugin icon, layout A on every knob, the key faces as shown, themes mono (default)
and red.

## Technical Context

**Language/Version**: Python 3.12 (`.python-version` 3.12.16)

**Primary Dependencies**: websocket-client (Stream Dock connection), Pillow (pictures), certifi (TLS roots, also for
the frozen macOS binary); the standard library's `urllib.request` for HTTPS and `webbrowser` for the stats page;
PyInstaller for the binaries. Development: pytest, pytest-cov, ruff, websockets (the fake Stream Dock). uv with
`uv.lock` and `exclude-newer = "1 day"`.

**Storage**: action settings in Stream Dock (no secrets exist). Readings, `ETag` and `Last-Modified` values in memory
only.

**Testing**: pytest with branch coverage (fails under 90 %); a local fake d-party server (`http.server` in a thread)
for the HTTP adapter, the end-to-end test and the binary's smoke test; an in-memory stats source and a fake clock for
the application; a fake Stream Dock (websockets) and the skill's `fake-streamdock.mjs`; a simulator with invented
figures for screenshots and the fake-Stream-Dock run. `DPARTY_STATS_OPEN_LOG` makes presses write the page address
to a file instead of starting a browser in tests; `DPARTY_STATS_TIME_SCALE` speeds up the scheduler's clock for the
end-to-end test, honoured only with the simulator or a loopback base ([research.md](./research.md), Plan decisions).

**Target Platform**: MiraBox Stream Dock 3.10.206 or later on Windows 11 (device: N4 Pro E) and macOS 11 or later
(built and smoke-tested by CI only).

**Project Type**: desktop plugin (a PyInstaller one-file executable started by Stream Dock).

**Performance Goals**: figures within 5 s of placing a control (SC-001); a knob turn redraws within 0.2 s
(SC-003); pictures are redrawn only when they change.

**Constraints**: each resource read at most once per 60 s, one request at a time, only for visible controls
(FR-007, FR-008, constitution II); back-off up to 15 min and `Retry-After` obeyed (FR-009); pictures 144x144 (keys)
and 176x112 (knob segments), PNG data URLs; the manifest is read only at start-up; ASCII text only (Pillow's
built-in font).

**Scale/Scope**: 3 actions (each on keys and knobs); a typical desk holds 3 to 8 placed controls; 7 endpoints.

## Constitution Check

*GATE: checked before the research and again after this design (2026-12-24): passes.*

| Principle | How the plan meets it |
|---|---|
| I. d-party is read-only | `domain/gate.py` holds the only allow-list: `GET` on the seven paths of [contracts/d-party.md](./contracts/d-party.md), `days` only where allowed and only 1 to 365, host `d-party.net` over HTTPS. `adapters/dparty/client.py` asks the gate before every request, refuses redirects (a redirect could leave the host) and sends no cookies. `tests/test_gate_contract.py` compares the gate with the contract. Tests and CI use the fake server or the simulator; `DPARTY_STATS_BASE_URL` may only name `http://127.0.0.1`, `http://[::1]` or `http://localhost` (any port), otherwise it is ignored with a warning. A press opens a page with the system browser; nothing is sent to d-party. |
| II. A gentle client | `application/scheduler.py` keeps one entry per resource (endpoint and `days`): at most one read per 60 s, one worker thread reading one at a time, only resources a visible control subscribes to, a 0.6 s settle delay so fast knob turns read only the period left showing; back-off 60, 120, 240, 480 then 900 s after failures; `Retry-After` obeyed up to an hour for every resource, counted from the answer, and kept apart from the back-off so a wake-up cannot shorten it; `ETag` / `Last-Modified` sent back when present; User-Agent `d-party-stats-streamdock/<version>`; a 10 s timeout for the whole request (a helper thread; an abandoned request's sockets are shut and it sends nothing more); the host's addresses raced (RFC 8305); no proxy for a loopback base. |
| III. No credentials, nothing personal | No credential, token or cookie anywhere: no store, no setting, no header. Logs hold resource keys, results (status codes, error kinds), durations and path patterns: one line per read (and one when a resource recovers after failures). `tests/test_public_repo.py` scans the tracked files for home-folder paths, Windows user folders and e-mail addresses other than `noreply` ones; the same scan runs before every push. |
| IV. Test-first against fakes | `tasks.md` puts every test task before its code; layers have their own tests; the end-to-end test starts `main.py` between a fake Stream Dock and the fake d-party server; coverage gate 90 % (branch), ruff check and format, `tests/test_architecture.py`, `tests/test_versions.py`, `tests/test_gate_contract.py`. |
| V. Clean Architecture | `src/dparty_stats/{domain,application,adapters}` and the composition root `src/dparty_stats/main.py`; the domain is pure; ports in `application/ports.py`; HTTP never runs on the WebSocket thread: each request runs on a helper thread that the scheduler's worker waits for (at most 10 s); the renderer takes plain view models (with the figure already formatted in its candidate forms) and imports neither the domain nor the application. |
| VI. Verified facts only | Response shapes come from the schema and the probes in `research.md`; `touchTap`, `systemDidWakeUp` and macOS are marked upstream or unverified in `research.md` and the README. |

## Project Structure

### Documentation (this feature)

```text
specs/001-d-party-stats/
├── spec.md              # stories, requirements
├── research.md          # feasibility (approved), plan decisions
├── design.md, design/   # icon, colour, control-bar and key-face rounds; the user's picks
├── plan.md              # this file
├── data-model.md        # settings, resources, readings, view models, states
├── quickstart.md        # runnable scenarios
├── contracts/
│   ├── streamdock.md    # events handled, commands sent, the manifest
│   └── d-party.md       # every request to d-party, the allow-list
├── checklists/requirements.md
└── tasks.md             # the work (speckit-tasks)
```

### Source Code (repository root)

```text
main.py, main.spec                   entry point and PyInstaller build (d-party-stats.exe / d-party-stats)
src/dparty_stats/
├── _version.py
├── main.py                          composition root
├── domain/                          pure rules
│   ├── stats.py                     resources (endpoint, days), periods, windows, answer parsing and validation
│   ├── gate.py                      the request allow-list and the allowed base URLs
│   ├── backoff.py                   the back-off schedule and the Retry-After clamp
│   ├── controls.py                  settings -> resources; knob steps; the stats page address; states
│   └── text.py                      figure formats (whole, shortened), ages ("3m ago")
├── application/
│   ├── ports.py                     StatsSource, Browser, Clock, Log
│   ├── scheduler.py                 one entry per resource, subscriptions, the worker, back-off
│   └── presenter.py                 readings + settings -> view models; redraw only on change
└── adapters/
    ├── dparty/                      client (urllib, gate, conditional requests, no redirects, size cap), connect
    │                                (the address race), simulator
    ├── render/                      Pillow pictures from plain view models (pictures.py), themes mono and red
    ├── system/                      browser (webbrowser or the open log), clock
    └── streamdock/                  runtime (WebSocket, from the skill's template), actions, settings
com.unotakashi.d-party-stats.sdPlugin/   manifest.json, propertyInspector/, static/img/
design/                              icon and mockup sources; design/final -> svg-tools.mjs export
scripts/                             package.py, licenses.py, exe_smoke.py, screenshots.py, scan_public.py
tests/                               domain/, application/, adapters/, e2e/, fakes/ and repository-wide checks
docs/                                development.md, testing-macos.md, images/
.github/                             workflows (test, build, release), templates, dependabot
.devcontainer/, .claude/skills/      development container; maintenance and release runbooks
```

**Structure Decision**: the layout of the user's other plugins (GitHub Monitor, Corsair Headset): a `src/` package
with Clean Architecture layers, the plugin folder at the root, PyInstaller entry `main.py`. Identifiers that cannot
hold a hyphen (the Python package) use `dparty`; everything a person reads says "d-party".

## Integration details

| Resource (one scheduler entry each) | Request | Interval (visible) | Used by |
|---|---|---|---|
| `user-alive` | `GET /api/v1/statistics/user-alive-count` | 60 s | live key and knob |
| `room-alive` | `GET /api/v1/statistics/room-alive-count` | 60 s | live key and knob |
| `user-all:<days>` | `GET /api/v1/statistics/user-all-count?days=<1,7,30,365>` | 60 s | totals key and knob |
| `room-all:<days>` | `GET /api/v1/statistics/room-all-count?days=<days>` | 60 s | totals knob, totals key on rooms |
| `reaction-all:<days>` | `GET /api/v1/statistics/reaction-all-count?days=<days>` | 60 s | totals knob, totals key on reactions |
| `entries-per-day` | `GET /api/v1/statistics/active-user-per-day?days=30` | 60 s | trend on entries (both windows: 7 days are the last 7 of 30) |
| `rooms-per-day` | `GET /api/v1/statistics/active-room-per-day?days=30` | 60 s | trend on rooms |

A totals key subscribes only to the figure it shows; a totals knob to all three for its period. Polling budget, a
typical desk (one knob of each action and three keys): 2 live + 3 totals + 1 trend (+ up to 3 more for keys on
other periods) = 6 to 9 requests a minute, under 13,000 a day, each answered from the backend's cache or a cheap
count; the proxy allows 20 a second. The worst case (every period and both series visible at once) is 16 a minute.

Every read is logged as `read <resource>: ok in 0.12 s` (or `not modified`); failures as `<resource>: <reason>; next try in N s`.

Feedback: before the first read a picture shows `--` (loading); a failed first read shows `--` with OFFLINE
(offline); a failed later read keeps the last figures faded with "Nm ago" (stale); a press opens the page and flashes
`showAlert` only when no browser could be started. A knob turn redraws at once with the new period's figures if
known (`--` otherwise) and saves the setting with `setSettings`. Stream Dock restarting restarts the plugin, which
starts fresh.

## Design

The icon, colour, control-bar and key-face picks are in [design.md](./design.md) (`design/final/` once the icon
colour is chosen). Theme names in code and in the property inspector: `mono` (default), `red`; state names are those
of [data-model.md](./data-model.md).

## Complexity Tracking

No constitution violations.
