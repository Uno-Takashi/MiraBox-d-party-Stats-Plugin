# Quickstart: d-party Stats

## Prerequisites

- uv and Python 3.12; Node.js 24+ for the Stream Dock skill's checks (`<skill folder>` below is the skill's
  `building-streamdock-integrations` folder); set-up in [docs/development.md](../../docs/development.md).
- No network or device for scenarios 1 to 5; nothing in them calls d-party.net.

## 1. Tests (no device, no network)

    uv run --frozen pytest -q
    uv run --frozen ruff check . && uv run --frozen ruff format --check .

Expected: all pass, branch coverage at least 90 %.

## 2. The plugin folder

    node <skill folder>/scripts/check-plugin.mjs com.unotakashi.d-party-stats.sdPlugin

Expected: no errors (the binaries are added by packaging).

## 3. Against a fake Stream Dock and the simulator

    DPARTY_STATS_SIMULATOR=1 node <skill folder>/scripts/fake-streamdock.mjs --plugin-dir com.unotakashi.d-party-stats.sdPlugin --scenario tests/e2e/scenario.json -- uv run --frozen python main.py

Expected: the plugin registers; every action sends a picture on keys and knobs; every image is 144x144 (keys) or
176x112 (knobs).

## 4. End to end against the fake d-party server

    uv run --frozen pytest -q tests/e2e

Expected: `main.py` registers with a fake Stream Dock and draws every action at its exact size; the live knob shows
the fake server's figures and follows a change; turning the totals knob shows each period and stops at the ends;
the trend knob switches between 7 and 30 bars; presses record the stats page addresses (`DPARTY_STATS_OPEN_LOG`, no
browser); after the fake server fails, the pictures turn stale and recover; the fake server received only requests on
the allow-list, never two for one resource within 60 s (the test's clock runs fast through `DPARTY_STATS_TIME_SCALE`).

## 5. The binary's smoke test (the same check CI runs on the Windows and macOS builds)

    uv run --frozen python scripts/exe_smoke.py -- uv run --frozen python main.py

Expected: two scenarios, the simulator and the real HTTP client against a local fake d-party (`DPARTY_STATS_BASE_URL`
on 127.0.0.1): each time the program registers with a fake Stream Dock, sends pictures of the right sizes, records a
press, exits when the connection closes and logs no error; the second also logs figures read from the fake server.

## 6. On the device (with the user)

1. Quit MiraBox Stream Dock completely (tray icon, Quit).
2. Install the Windows build: copy `com.unotakashi.d-party-stats.sdPlugin` (with `d-party-stats.exe`) into
   `%APPDATA%\HotSpot\StreamDock\plugins\`.
3. Start Stream Dock; place Live, Totals and Daily trend on knobs and on keys.
4. Check each user story's acceptance scenarios in `spec.md` against https://d-party.net/stats: the figures match;
   turning the totals knob changes the period and stops at 1 and 365 days; the trend knob switches 7 and 30 bars;
   every press opens the stats page for the shown period.
5. Leave it running for an hour (SC-006) and read `logs/plugin.log` next to the executable: no errors, and the
   `read <resource>: ...` lines show each resource at most once a minute.

Record what was seen (device, Stream Dock version, OS, date) in `research.md`, "Verified and unverified".
macOS: `docs/testing-macos.md`.
