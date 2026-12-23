# d-party Stats Plugin Constitution

## Core Principles

### I. d-party is read-only; the service is protected (NON-NEGOTIABLE)

- The plugin only reads d-party's public statistics. It MUST send nothing but `GET` requests over HTTPS to
  `d-party.net`, to the paths under `/api/v1/statistics/` listed in `specs/*/contracts/d-party.md`, with no query
  parameter other than `days` (an integer from 1 to 365) where the contract allows it.
- Every request MUST pass one allow-list in the domain layer (the request gate): method, host, path and query
  parameters, exactly as listed in the contract. Anything else is refused before it leaves the process and logged
  by its method and path pattern only.
- Never sent: any `POST`, `PUT`, `PATCH` or `DELETE`; any path outside `/api/v1/statistics/` (rooms, fixed rooms,
  bookmarks, history, sessions, announcements, health, the admin site, the WebSocket endpoints); cookies; and any
  load test or burst. A later feature that needs another endpoint MUST amend the contract first, and this
  principle first if it is not a `GET` of public statistics.
- Tests, CI and development runs MUST NOT call `d-party.net`: they use a local fake d-party server, hand-written
  fixtures and a fake Stream Dock. A development or test run may point the plugin at a loopback address
  (`127.0.0.1`, `::1` or `localhost`) only, through an environment variable reserved for that purpose. Requests to
  the real service from a development machine happen only with the user's consent: read-only, a few at a time,
  with the plugin's User-Agent.

Rationale: a display has no reason to change anything on the service, and the service runs on a small self-hosted
cluster that the plugin must never put at risk.

### II. A gentle client of a small cluster

- d-party runs on a small self-hosted cluster. The plugin MUST request each distinct resource (endpoint and `days`
  value) at most once every 60 seconds. Controls that show the same data share one poller and one cache; requests
  are sent one at a time; only resources that a visible control needs are polled, and polling stops when no
  control is visible.
- Every request carries a User-Agent that names the plugin and its version, and a timeout of at most 10 seconds.
  The plugin MUST use conditional requests (`If-None-Match`, `If-Modified-Since`) whenever a response carries an
  `ETag` or `Last-Modified`.
- After a failure (a timeout, a connection error, `429` or any `5xx`), the failing resource backs off
  exponentially up to 15 minutes, and a `Retry-After` header is obeyed (clamped to at most one hour). The plugin
  never retries in a tight loop. The last value stays on screen, marked stale.

Rationale: a desk display that polls too often, retries too fast or multiplies requests per key would turn into
load on the service it is meant to watch.

### III. No credentials, nothing personal

- The statistics API is public. The plugin MUST NOT send or store credentials, tokens or cookies. A later feature
  that needs authentication MUST amend this principle first; such a token would live only in the operating
  system's credential store, never in Stream Dock settings, logs or the repository.
- Logs hold status codes, durations, counts and path patterns only.
- Developers and agents never open, print or copy any credentials file or token store while building or testing
  (any `.env`, another application's token store), including the d-party repository's own environment files.
- The public repository MUST NOT contain a person's name or email address, a path from a developer's machine, or
  a list of other software installed there. Every push is preceded by a scan for them.

### IV. Test-first against fakes

- Tests are written before the code they cover and fail first. Every user story has unit tests (domain and
  application), adapter tests against the fake d-party server, and an end-to-end test that starts the plugin
  between a fake Stream Dock and the fake d-party server.
- The suite MUST pass with the network off and no Stream Dock running. Tests are organised by layer
  (`tests/domain`, `tests/application` with in-memory fakes, `tests/adapters/*`, `tests/e2e`).
- Quality bar: `pytest` with branch coverage at or above 90 % (the run fails below it), `ruff check` and
  `ruff format --check` with line length 120, a test that enforces the dependency rule, a test that the versions
  agree, and a test that lists every method, path and query parameter the request gate allows.

### V. Clean Architecture

- `domain <- application <- adapters <- composition roots`. The domain is pure Python (no I/O, threads, clocks,
  HTTP, Pillow or WebSocket). Application code reaches time, HTTP and the browser only through ports
  (`typing.Protocol`). The d-party client, rendering and Stream Dock live in adapters; the renderer takes plain
  view models and imports neither the domain nor the application.
- `tests/test_architecture.py` fails when an inner layer imports an outer one.
- Network calls run off the WebSocket thread.

### VI. Verified facts only

- Every statement about Stream Dock or the d-party API is verified (say the device, OS, versions and date) or
  labelled "upstream" with its source, or "CI only". Documents and specs match the code; unverified behaviour is
  written down as unverified.

## Product Constraints

- The service is written "d-party" (lower case, with the hyphen) in every user interface string, document and
  name. The README's first paragraph says the plugin is not affiliated with or endorsed by MiraBox; "MiraBox" and
  "Stream Dock" are used only to say what the plugin works with.
- The user makes every user-facing choice: the spec, go / no-go, icons, colours, the control-bar layout and
  releases. The control bar and keys default to mono (white on black); colour themes are optional settings.
- Action UUIDs never change after a release. Versions agree in `pyproject.toml`, `manifest.json` and the version
  module.
- Stack: Python 3.12, uv, websocket-client, Pillow, PyInstaller built per OS in CI; licence MIT, with the licences
  of bundled packages in `THIRD_PARTY_NOTICES.md`.
- Supported: MiraBox Stream Dock 3.10.206 or later on Windows 11 (the device verified is an N4 Pro E) and macOS 11
  or later (built and smoke-tested by CI only; `docs/testing-macos.md` until tried on a Mac).

## Development Workflow

- Spec Kit flow per feature: specify, clarify, research and feasibility (approved by the user before any design
  or code), design, plan, tasks, analyze, implement, converge. Documents live in `specs/<NNN-name>/`.
- English for code, comments, documents, UI strings and commit messages; Conventional Commits.
- Installing anything outside the project, quitting MiraBox Stream Dock, copying into its plugins folder,
  pushing, tagging and publishing happen only with the user's consent.
- CI runs the tests, lint and the per-OS builds on every pull request and every push to `main`; GitHub Actions are
  pinned to commit SHAs.

## Governance

This constitution overrides other practices in this repository. Amendments go through `speckit-constitution`
with a version bump (MAJOR for removing or redefining a principle, MINOR for a new principle or materially
expanded guidance, PATCH for wording) and a note in the pull request. Every plan re-checks these principles in
its Constitution Check; reviews of pull requests check the request gate, the never-send list, the polling limits
and the public-repository scan. Runtime guidance for agents lives in `AGENTS.md`.

**Version**: 1.0.1 | **Ratified**: 2026-12-24 | **Last Amended**: 2026-12-24
