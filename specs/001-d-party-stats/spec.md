# Feature Specification: d-party Stats

**Feature Branch**: `feat/initial` (feature folder `specs/001-d-party-stats`)

**Created**: 2026-12-24

**Status**: Confirmed by the user on 2026-12-24 (every recommended option: spec as written; feasibility approved as "go";
designs chosen in `design.md`)

**Input**: User description: "d-party Stats: a MiraBox Stream Dock plugin that shows the public statistics of
d-party (the figures on https://d-party.net/stats) on keys and on the N4 Pro control bar. Device: N4 Pro E (keys
and knobs with a control bar), Stream Dock 3.10.206, Windows 11 (macOS built by CI). Actions: a live key and knob
(users connected now and rooms open now), a period totals key and knob (users, rooms and reactions in the last
1, 7, 30 or 365 days; turning the knob changes the period), a daily trend key and knob (entries and rooms per
day over the last 7 or 30 days, with today's figure; turning the knob changes the window). Pressing a key or a
knob opens the stats page in the browser. The figures refresh every 60 seconds. Never: anything that changes
d-party, any request other than reading the public statistics, any credentials. Tests must never touch the real
d-party."

## User Scenarios & Testing *(mandatory)*

Every control follows the same conventions, so the stories below only list what is specific:

- **Shows**: what the key (144x144) or the knob's control-bar segment (176x112) draws, in the default mono theme
  (white on black) or the optional colour theme chosen in the control's settings.
- **Press / turn**: a key acts on release; a knob acts on release of a press and on each turn step. A press only
  ever opens the d-party stats page in the user's browser; nothing on d-party changes.
- **Refresh**: the figures refresh every 60 seconds while the control is visible on the device.
- **Shared states** (every control has a picture for each): *loading* (nothing read yet, `--`), *stale* (the
  last figures dimmed with a stale mark, after a failed refresh or when the figures are more than two minutes old), *offline* (nothing read yet and the service
  cannot be reached, `--` with an offline mark).

### User Story 1 - Live activity on a knob and a key (Priority: P1)

The user glances at the control bar and sees how many people are in d-party rooms right now and how many rooms
are open.

- **Shows (knob)**: two figures with their labels: users connected now and rooms open now.
- **Shows (key)**: the figure chosen in the key's settings (users connected, rooms open, or both; default both).
- **Knob turn**: nothing changes (live figures have no period).
- **Press (key or knob)**: opens the d-party stats page in the browser.

**Why this priority**: "is anyone watching right now?" is the question the user asks most often, and it is the
smallest useful slice (two figures, no period).

**Independent Test**: start the plugin between a fake Stream Dock and a fake d-party that serves fixed live
figures; place the live action as a knob and as a key; check the pictures carry the fake figures and a release
opens the stats page in the browser.

**Acceptance Scenarios**:

1. **Given** a live knob is placed and d-party reports 10 users and 6 rooms, **When** the first refresh
   completes, **Then** the segment shows 10 users and 6 rooms.
2. **Given** a live key set to "users", **When** d-party's figure changes from 10 to 12, **Then** within one
   refresh the key shows 12.
3. **Given** a live knob, **When** the knob turns, **Then** the picture does not change and nothing is
   requested from d-party.
4. **Given** a live key or knob, **When** it is released after a press, **Then** the stats page opens in the
   browser and nothing is sent to d-party.
5. **Given** figures are shown, **When** a refresh fails, **Then** the last figures stay, dimmed with the stale
   mark, until a refresh succeeds.

---

### User Story 2 - Period totals with the period on the knob (Priority: P2)

The user sees how many users, rooms and reactions d-party has had over a chosen period, and turns the knob to
compare periods.

- **Shows (knob)**: the period ("1 day", "7 days", "30 days" or "365 days") and three totals for it: users, rooms
  and reactions.
- **Shows (key)**: one total chosen in the key's settings (users, rooms or reactions; default users) for the
  period chosen in the key's settings (default 365 days), with the period.
- **Knob turn**: right steps to a longer period, left to a shorter one, in the order 1, 7, 30, 365 days; the knob
  stops at both ends. The new period shows at once (with its figures if known, `--` otherwise) and its figures
  follow.
- **Press (key or knob)**: opens the d-party stats page for the same period.

**Why this priority**: totals show how d-party grows; the knob makes the period comparison a turn away.

**Independent Test**: fake d-party serves different totals per period; turn the knob through every period in
the fake Stream Dock and check the label and figures of each picture, that the ends clamp, and that a release
opens the stats page for the shown period.

**Acceptance Scenarios**:

1. **Given** a totals knob showing 365 days, **When** the knob turns left one step, **Then** the segment shows
   "30 days" at once and the 30-day totals as soon as they are read.
2. **Given** a totals knob showing 365 days, **When** the knob turns right, **Then** nothing changes and nothing
   is requested.
3. **Given** a totals knob showing 1 day, **When** the knob turns left, **Then** nothing changes.
4. **Given** the user turns the knob quickly through several periods, **When** it stops, **Then** only the
   period left showing is read from d-party.
5. **Given** a totals knob showing 7 days, **When** Stream Dock restarts, **Then** the knob shows 7 days again.
6. **Given** a totals knob or key showing 30 days, **When** it is released after a press, **Then** the stats page
   opens showing 30 days.

---

### User Story 3 - Daily trend with today's figure (Priority: P3)

The user sees today's figure and how it compares with the previous days, as small bars.

- **Shows (knob and key)**: the series chosen in the control's settings (entries per day, meaning users entering
  rooms, or rooms created per day; default entries), today's figure and one bar per day for the window (7 or 30
  days), today's bar marked.
- **Knob turn**: switches the window between 7 and 30 days (right to 30, left to 7); the knob stops at both ends.
- **Press (key or knob)**: opens the d-party stats page for the same number of days.

**Why this priority**: the trend is the richest picture on the control bar, but the figures in stories 1 and 2
answer the everyday questions first.

**Independent Test**: fake d-party serves a 30-day series with known values; check today's figure, the number
of bars and their relative heights for both windows, and the series switch from the settings.

**Acceptance Scenarios**:

1. **Given** a trend knob on entries and a 7-day window, **When** the series is read, **Then** the segment shows
   today's entries and seven bars, the last one marked as today.
2. **Given** a 7-day window, **When** the knob turns right, **Then** the segment shows 30 bars at once if the
   30-day series is known.
3. **Given** d-party has only 3 days of data, **When** a 7-day window is shown, **Then** the missing days show
   as empty bars, not as an error.
4. **Given** the day changes on d-party's calendar, **When** the next refresh completes, **Then** a new bar for
   the new day appears with its figure.

---

### Edge Cases

- **Nothing read yet**: every control shows `--` in the loading state; when the first read fails it shows the
  offline state, still `--`.
- **Service offline or slow**: the last figures stay, dimmed with the stale mark; refreshes are retried at
  growing intervals (up to 15 minutes), not every 60 seconds; when the service answers again the figures update
  and the stale mark goes.
- **The service asks the plugin to slow down** (too many requests or temporarily unavailable): the plugin waits
  at least as long as the service asks before reading again.
- **An unexpected answer** (an error page, a changed format, a negative or missing figure): treated as a failed
  refresh; nothing is drawn from it.
- **Several controls showing the same figures** (two live keys and a live knob, or a totals key and knob on the
  same period): d-party is read once per refresh for all of them.
- **Controls not visible** (another Stream Dock page or profile is shown): nothing is read for them; when they
  come back, figures less than 60 seconds old are shown at once and older ones are refreshed.
- **A period changed while its figures are being read**: the answer for the old period is kept for later but
  does not replace the figures of the new one.
- **Figures too long to fit**: large figures are shortened (for example 52,827 stays whole in the totals rows,
  1,234,567 becomes 1.23M) so that every figure fits its picture.
- **Stream Dock restarted or the plugin restarted**: settings, including the knob's period or window, come back;
  figures are read again.
- **The computer's clock is wrong**: "today" is always d-party's own today, as reported in the daily series.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The live action MUST show the number of users connected to d-party now and the number of rooms
  open now, on a knob (both) and on a key (the figure or figures chosen in its settings).
- **FR-002**: The totals action MUST show the users, rooms and reactions d-party counts for a period of 1, 7, 30
  or 365 days, with the period shown; on a knob all three, on a key the one chosen in its settings.
- **FR-003**: Turning a totals knob MUST step through the periods 1, 7, 30 and 365 days (right longer, left
  shorter) and stop at both ends; the chosen period MUST be saved with the control.
- **FR-004**: The trend action MUST show, for the series chosen in its settings (entries per day or rooms created
  per day), today's figure and one bar per day for a 7- or 30-day window, with today's bar marked.
- **FR-005**: Turning a trend knob MUST switch the window between 7 and 30 days and stop at both ends; the window
  MUST be saved with the control.
- **FR-006**: Releasing any key or knob MUST open the d-party stats page in the user's browser, for the period
  or window the control shows where it has one.
- **FR-007**: Figures MUST refresh every 60 seconds while a control that shows them is visible, and MUST NOT be
  read while no visible control shows them.
- **FR-008**: Each distinct figure (one statistic for one period) MUST be read from d-party at most once every 60
  seconds, however many controls show it, and reads MUST be made one at a time.
- **FR-009**: After a failed read the control MUST keep the last figures, dimmed with a stale mark, and the
  interval before the next read of that figure MUST grow, up to 15 minutes; a wait the service asks for MUST be
  respected.
- **FR-010**: The plugin MUST only read d-party's public statistics. It MUST NOT send anything that could change
  d-party (rooms, fixed rooms, bookmarks, history, sessions, announcements, the admin site) and MUST NOT read any
  other part of d-party.
- **FR-011**: The plugin MUST NOT send, store or ask for credentials, tokens or cookies.
- **FR-012**: The plugin MUST identify itself to d-party by name and version on every read.
- **FR-013**: Each control's settings (figure or series, period or window, theme) MUST be chosen in Stream Dock's
  settings panel for that control and MUST survive restarts.
- **FR-014**: Keys and the control bar MUST default to the mono theme (white on black); a colour theme MUST be
  available as a setting.
- **FR-015**: Every control MUST have a picture for each shared state (loading, stale, offline) and MUST shorten
  figures that do not fit.
- **FR-016**: The service MUST be written "d-party" (lower case, with the hyphen) in every label, setting and
  document.
- **FR-017**: Tests MUST NOT touch the real d-party: they run against a fake d-party and a fake Stream Dock, are
  written before the code they cover, and pass with the network off.
- **FR-018**: The README MUST say that the plugin is not affiliated with or endorsed by MiraBox.

### Key Entities

- **Control**: one placed key or knob of one action (live, totals or trend); it is visible or hidden, and has
  settings.
- **Control settings**: the figure (live, totals key) or series (trend), the period (totals) or window (trend),
  and the theme.
- **Statistic**: one figure or series d-party publishes (users connected, rooms open, users, rooms or reactions in
  a period, entries or rooms per day), identified with its period where it has one.
- **Reading**: the last value read for a statistic, when it was read, and whether the last attempt failed.
- **Period**: 1, 7, 30 or 365 days for totals; 7 or 30 days for the trend window.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With d-party reachable, a newly placed control shows real figures within 5 seconds.
- **SC-002**: With every action placed on several keys and knobs for one hour, d-party receives at most one read
  per distinct figure in any 60 seconds, and none while no control showing it is visible.
- **SC-003**: A knob turn shows the new period or window on the control within 0.2 seconds, and its figures
  within 5 seconds when they were not known yet.
- **SC-004**: During a 10-minute outage d-party receives no more than 6 reads per distinct figure, and after it
  returns every control shows fresh figures within 15 minutes.
- **SC-005**: The figures on every control match those on d-party.net/stats for the same period, read within the
  same minute.
- **SC-006**: The plugin runs on the device for one hour with every action placed and writes no error to its log
  while d-party is reachable.
- **SC-007**: Every state of every control has a picture the user approved.

## Assumptions

- Device: N4 Pro E with keys (144x144 pictures) and knobs with a control-bar segment each (176x112), MiraBox
  Stream Dock 3.10.206 or later, Windows 11. macOS builds are made and smoke-tested by CI only.
- d-party's statistics are public and need no sign-in; the figures are the same ones the stats page shows, with
  the same meaning and the same labels translated to English (users, rooms, reactions; users connected, rooms
  open; entries per day, rooms per day).
- d-party itself may hold period totals and daily series for a few minutes before recomputing them, so those
  figures can lag by a few minutes even though they are read every 60 seconds.
- "Today" and the days of the trend follow d-party's own calendar.
- Behaviour defaults: keys act on release; knobs act on release of a press and on each turn step; knobs stop at
  their ends; a fast series of turns reads only the period left showing.
- Defaults for new controls: live key shows both figures; totals key shows users for 365 days; totals knob starts
  at 365 days; trend shows entries over 7 days; theme mono.
- The live knob's turn does nothing; touching the control bar above a knob does the same as pressing the knob
  where Stream Dock reports it.

### Out of Scope

- Reactions and effects by type, and the hourly and weekday averages of the stats page (possible later features).
- Alerts or thresholds (for example flashing when users exceed a number).
- Any other d-party host (a staging server) as a user setting; any write; any sign-in.
- Keeping a history of figures beyond what d-party returns.
