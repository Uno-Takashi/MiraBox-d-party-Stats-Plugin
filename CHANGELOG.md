# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

No version has been released yet.

### Added

- Live (key and knob): users connected to d-party and rooms open right now; a key shows both or the one chosen in
  its settings.
- Totals (key and knob): users, rooms and reactions over 1, 7, 30 or 365 days; turning the knob steps the period
  and stops at both ends, and the period is saved with the control; a key shows the figure and period chosen in its
  settings.
- Daily trend (key and knob): entries or rooms per day as 7 or 30 bars with today's figure, today on d-party's
  calendar; turning the knob switches the window.
- A press on any key or knob opens the d-party stats page in the browser, for the period or window shown.
- Loading, stale ("3m ago") and offline pictures for every control; figures too long for their picture are
  shortened (486,301 as 486.3k).
- Themes mono (white on black, the default) and red.
- Read-only access to d-party's public statistics API: seven `GET` endpoints checked against one allow-list, each
  statistic read at most once a minute, one request at a time and only for visible controls, back-off from 60
  seconds up to 15 minutes, `Retry-After` obeyed up to an hour, conditional requests when d-party sends validators.
  No credentials, cookies or telemetry.
- Windows and macOS (Apple silicon) builds in CI with a smoke test, licence texts and checksums, and a release
  workflow that adds build provenance; the macOS build is built and smoke-tested by CI only.
