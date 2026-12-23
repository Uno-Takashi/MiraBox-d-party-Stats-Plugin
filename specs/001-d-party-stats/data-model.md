# Data model: d-party Stats

Names here are the names in the code (`src/dparty_stats/`), the property inspector and the mockups in `design/`.

## Control (action instance)

One placed key or knob, identified by Stream Dock's `context`.

| Field | Type | Source | Notes |
|---|---|---|---|
| context | string | `willAppear` | unique per placed control |
| action | `live` / `totals` / `trend` | `willAppear` (the last segment of the action UUID) | `com.unotakashi.d-party-stats.<action>`; never renamed after a release |
| controller | `Keypad` / `Knob` | `willAppear` `payload.controller` | 144x144 key face or 176x112 control-bar segment |
| settings | Settings | `willAppear`, `didReceiveSettings` | see below; unknown or invalid values fall back to the default |
| visible | bool | `willAppear` / `willDisappear`, `deleteAction` | only visible controls subscribe to resources |

## Settings (per action)

Every action has `theme`: `mono` (default) / `red`. No setting holds a secret; no setting names a host.

| Action | Key | Type | Allowed | Default | Property inspector | Notes |
|---|---|---|---|---|---|---|
| live | show | string | `both` / `users` / `rooms` | `both` | select | keys only; the knob always shows both |
| totals | metric | string | `users` / `rooms` / `reactions` | `users` | select | keys only; the knob shows all three |
| totals | days | int | 1 / 7 / 30 / 365 | 365 | select | the knob steps through it and saves it |
| trend | series | string | `entries` / `rooms` | `entries` | select | |
| trend | window | int | 7 / 30 | 7 | select | the knob switches it and saves it |
| all | theme | string | `mono` / `red` | `mono` | select | |

Knob steps: `totals.days` moves by as many places in 1, 7, 30, 365 as the event has ticks (positive ticks longer),
clamped at both ends; `trend.window` is 7 for negative ticks and 30 for positive ones. Each turn that changes the
value redraws once and saves it with `setSettings`; a turn at an end changes and saves nothing.

## Resource (domain)

One statistic for one period: the unit the scheduler reads, caches and shares.

| Field | Type | Notes |
|---|---|---|
| key | string | `user-alive`, `room-alive`, `user-all:<days>`, `room-all:<days>`, `reaction-all:<days>`, `entries-per-day`, `rooms-per-day` |
| path | string | the endpoint path in [contracts/d-party.md](./contracts/d-party.md) |
| days | int or None | 1 / 7 / 30 / 365 for the `*-all` counts, 30 for the per-day series, None for the live counts |
| kind | `count` / `series` | how the answer is parsed |

## Readings (domain, parsed from answers)

| Reading | Fields | Valid when |
|---|---|---|
| Count | value: int | `{"data": {"count": n}}` with `n` an int (not a bool), 0 <= n < 10^12 |
| Series | days: list of (date, int) | `{"data": [{"day": "YYYY-MM-DD", "count": n}, ...]}`, 1 to 400 items, dates strictly increasing, every `n` as for Count; "today" is the last item |

Anything else (not JSON, another shape, a missing or negative figure, an empty series) is an *unexpected answer*:
a failed read.

## Resource state (application, one per resource)

All times are on the Clock port's monotonic time, which keeps counting while the computer sleeps
(`adapters/system/clock.py`: Python's on Windows, `CLOCK_MONOTONIC` on macOS), so a sleep counts toward the 60 s
rule, a Retry-After hold and the age of a reading.

| Field | Type | Notes |
|---|---|---|
| reading | Count / Series / None | the last good reading |
| read_at | monotonic seconds / None | when the last good reading arrived (for the age note and the two-minute stale rule) |
| last_attempt | monotonic seconds / None | the start of the last request, good or failed; the next request is never sooner than 60 s after it |
| failures | int | consecutive failures; 0 after a success |
| next_due | monotonic seconds | the back-off: last attempt + 60 s after a success; + 60, 120, 240, 480 or 900 s after a failure; a wake-up may bring it forward |
| validators | `etag`, `last_modified` (strings or None) | sent back as `If-None-Match` / `If-Modified-Since`; a `304` keeps the reading and counts as a success |
| subscribers | set of contexts | visible controls that need it; no reads while empty |
| subscribed_at | monotonic seconds | a resource becomes due no sooner than 0.6 s after its first subscriber arrived |

Back-off after the n-th consecutive failure: 60, 120, 240, 480, then 900 s (n >= 5), from the start of the failed read.
A read is due at the latest of next_due, `Scheduler.retry_until`, last attempt + 60 s and subscribed_at + 0.6 s.

## Scheduler (application, one for the plugin)

| Field | Type | Notes |
|---|---|---|
| retry_until | monotonic seconds | a wait the service asked for: when a `Retry-After` answer (seconds, at most ten digits, or an HTTP date, on `429` or `503`) arrived + the wait, at most 3600 s; it holds every resource; a wake-up never brings it forward |

## View models (what a picture shows)

Figures arrive formatted, as a tuple of candidates from longest to shortest (`("52,827", "52.83k", "52.8k")`); the
renderer draws the first that fits at the layout's size, and shrinks the last one when none does. ASCII text only.

| Picture | Fields | Text drawn (mockup) |
|---|---|---|
| LiveKnob (layout A, 176x112) | users, rooms, state, note, theme | "LIVE", live dot, two figures, "users", "rooms", note |
| LiveKey (144x144) | show, users, rooms, state, note, theme | "LIVE", live dot, one or two figures with captions, note |
| TotalsKnob (layout A) | period_label, period_index (0 to 3), users, rooms, reactions, state, note, theme | "365 DAYS", four position dots, three rows "USERS / ROOMS / REACTIONS" with figures |
| TotalsKey | period_label, metric_label, value, state, note, theme | "365 DAYS", the figure, "users" / "rooms" / "reactions" |
| TrendKnob (layout A) | series_label, window_label, today, bars (list of 0..1 or None), state, note, theme | "ENTRIES" / "ROOMS", "7 DAYS" / "30 DAYS", "today 64", bars with today's last |
| TrendKey | series_label, window_short ("7D" / "30D"), today, bars, state, note, theme | the same, smaller |

`bars` are the window's counts divided by the window's largest (all 0 when every count is 0). Missing days before
d-party's first day are 0 (the backend fills gaps), so a short history draws empty bars, not an error.

Figure formats (`domain/text.py`): the candidates are the whole figure with thousands separators ("486,301"), then,
from 1,000 up, the figure with a unit (k, M, G) to four and to three significant digits ("486.3k", "486k"; "52.83k",
"52.8k"; "1.235M", "1.23M"), trailing zeros dropped ("1k", not "1.000k"). The renderer draws the first candidate
that fits at the layout's size (20 px in the totals rows, 34 px on the live knob); when none fits, it shrinks the
shortest down to the layout's smallest size. So 52,827 stays whole in the totals rows and becomes 52.8k on the live
knob.

## States and transitions

The same four states for every control; the picture is computed from the resource states it subscribes to.

| State | When | Picture (mono / red) |
|---|---|---|
| loading | nothing read yet for a needed resource and no failure yet | `--` in the figure colour; live dot grey |
| ok | every needed resource has a reading and its last attempt succeeded | the figures; live dot and today's bar white / #fb2c36 |
| stale | at least one needed resource has a reading but its last attempt failed, or its reading is more than two minutes old (a control back after a long hide) | the last figures and bars faded (#5a5a5a); note "Nm ago" ("Nh ago" from an hour, "Nd ago" from two days, at most "99d ago"; the age of the oldest needed reading) in white / #f5a623 |
| offline | a needed resource has no reading and its last attempt failed | `--` faded; note "OFFLINE" in #6e6e6e |

Transitions: loading -> ok (first good read) or offline (first failed read); ok -> stale (a failed read, or a reading more than two minutes old); stale or
offline -> ok (a good read). A setting change that needs other resources starts from their state (for example a
knob turned to a period never read is loading). The note "Nm ago" is redrawn when the minute changes.
