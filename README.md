# d-party Stats for MiraBox Stream Dock

A MiraBox Stream Dock plugin that shows d-party's public statistics, the figures of
[d-party.net/stats](https://d-party.net/stats), on keys and on the N4 Pro's knobs: users connected and rooms open
right now, totals for a period, and daily trends. It only reads: a press opens the stats page in your browser, and
nothing on d-party changes. The plugin is not affiliated with or endorsed by MiraBox; "MiraBox" and "Stream Dock" are
used only to say what it works with.

![Keys in the default mono theme](docs/images/keys-mono.png)

![Knobs (control bar) in the default mono theme](docs/images/knobs-mono.png)

The figures in these pictures are invented by the plugin's simulator (`scripts/screenshots.py` draws them with the
plugin's own renderer).

## Actions

Each action works on a key (144x144) and on a knob, whose segment of the N4 Pro's control bar (176x112) shows it. A
key acts when released; a knob acts when a press is released and on every turn step.

| Action | On | Shows | Press | Turn (knob) |
|---|---|---|---|---|
| **Live** | key, knob | knob: users connected and rooms open now; key: both (default), or only one of them | opens `https://d-party.net/stats` | nothing |
| **Totals** | key, knob | knob: the period ("1 DAY", "7 DAYS", "30 DAYS", "365 DAYS"), four position dots and the users, rooms and reactions of that period; key: one of the three (default users) for the period set in its settings (default 365 days) | opens the stats page for the period shown (`?days=30`) | right: a longer period, left: a shorter one, in the order 1, 7, 30, 365 days; it stops at both ends |
| **Daily trend** | key, knob | entries per day (users entering rooms; the default) or rooms created per day: today's figure and one bar per day for 7 (default) or 30 days, today's bar last and marked | opens the stats page for the window shown (`?days=7` or `?days=30`) | right: 30 days, left: 7 days |

- A knob turn shows the new period or window at once, with its figures if they are known and `--` until they are
  read. The new period or window is saved with the control and comes back after Stream Dock restarts.
- On a totals knob, turning quickly through several periods reads only the period you stop at.
- "Today" and the days of the trend follow d-party's own calendar, not your computer's clock. Days on which d-party
  has no data show as empty bars (d-party's source fills them with 0).
- A figure too long for its picture is shortened: 52,827 stays whole where five digits fit, 486,301 becomes 486.3k
  or 486k, 1,234,567 becomes 1.235M or 1.23M.
- Tapping the control bar above a knob does the same as pressing the knob, where Stream Dock reports the tap
  (`touchTap`, upstream Stream Dock behaviour, not tried yet).

When there are no figures or d-party cannot be reached, every control shows it the same way:

| Shows | Means |
|---|---|
| `--` | nothing read yet (loading) |
| the last figures faded, with "3m ago" (or "2h ago", "3d ago") | the last read failed, or the figures are more than two minutes old (a page shown again after a long time, a wait d-party asked for); the note gives the age of the oldest figure shown. The faded look goes when a read succeeds. |
| `--` with OFFLINE | the first read failed, so there is nothing to show yet |

![Stale (top) and offline (bottom) knobs in the red theme](docs/images/knob-states.png)

The same keys and knobs in the red theme:

![Keys in the red theme](docs/images/keys-red.png)

![Knobs in the red theme](docs/images/knobs-red.png)

### Settings

Select a placed key or knob in Stream Dock to see its settings. Settings come back after Stream Dock restarts.

| Action | Setting | Values | Default | Shown for |
|---|---|---|---|---|
| Live | Show | Users and rooms, Users connected, Rooms open | Users and rooms | keys (the knob always shows both) |
| Totals | Figure | Users, Rooms, Reactions | Users | keys (the knob shows all three) |
| Totals | Period | 1, 7, 30, 365 days | 365 days | keys and knobs (turning a knob also changes it) |
| Daily trend | Series | Entries per day, Rooms per day | Entries per day | keys and knobs |
| Daily trend | Window | 7, 30 days | 7 days | keys and knobs (turning a knob also changes it) |
| all | Look | White (mono: white on black, like Stream Dock's own controls), d-party red (red live dot, today's bar and period dot) | White | keys and knobs |

## Requirements

- MiraBox Stream Dock 3.10.206 or later on Windows 11, or on macOS 11 or later with Apple silicon (the macOS build
  is arm64 only, and it is built and smoke-tested by CI only: see [Untested](#untested)).
- A Stream Dock device with keys. The knob actions need a device with knobs and a control bar, such as the N4 Pro;
  the plugin was made for an N4 Pro E.
- Internet access to `https://d-party.net`. No account, sign-in or token: the statistics are public.

## Install

1. Download `com.unotakashi.d-party-stats.sdPlugin.zip` and `SHA256SUMS.txt` from the
   [latest release](https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/releases/latest) and check the zip
   against `SHA256SUMS.txt` (and, if you like,
   `gh attestation verify com.unotakashi.d-party-stats.sdPlugin.zip --repo Uno-Takashi/MiraBox-d-party-Stats-Plugin`).
   No version has been released yet: until then, take the zip from the `release-files` artifact of a CI run, or
   build it yourself ([docs/development.md](docs/development.md), "Building").
2. **Quit MiraBox Stream Dock completely** (right-click its tray icon, Quit): it keeps running in the background
   otherwise.
3. Unzip into the plugins folder, so that `com.unotakashi.d-party-stats.sdPlugin` is a folder there:
   - Windows: `%APPDATA%\HotSpot\StreamDock\plugins\`
   - macOS: `~/Library/Application Support/HotSpot/StreamDock/plugins/`. The binary is not signed by Apple, so macOS
     keeps the download's quarantine flag and refuses to start it; clear the flag once:
     `xattr -dr com.apple.quarantine ~/Library/Application\ Support/HotSpot/StreamDock/plugins/com.unotakashi.d-party-stats.sdPlugin`
4. Start Stream Dock and drag the actions from the **d-party Stats** category onto keys or knobs.

**Update**: quit Stream Dock completely, replace the `com.unotakashi.d-party-stats.sdPlugin` folder with the new
zip's, start Stream Dock.

**Uninstall**: quit Stream Dock completely, delete the `com.unotakashi.d-party-stats.sdPlugin` folder, start Stream
Dock.

## How often it reads d-party, and what it never sends

- **Once a minute at most.** Each statistic (one figure for one period, such as users over 30 days) is read at most
  once every 60 seconds, however many keys and knobs show it. Requests go one at a time, and only for controls that
  are visible on the device: nothing is read for another Stream Dock page or profile. A control that comes back
  shows the figures already read at once and reads again those older than a minute.
- **Slower when something is wrong.** After a failed read the next try of that statistic waits 60, 120, 240, 480 and
  then 900 seconds (15 minutes). When d-party answers 429 or 503 with a `Retry-After` header, the plugin reads
  nothing at all for at least that long (at most an hour), even after the computer wakes up. Figures more than two
  minutes old are shown faded with their age until they are read again.
- **How much.** One knob of each action and three keys make 6 to 9 requests a minute; every period and both series
  visible at once make 16.
- **What it sends.** Only `GET` requests to seven paths under `https://d-party.net/api/v1/statistics/`
  (`user-alive-count`, `room-alive-count`, `user-all-count`, `room-all-count`, `reaction-all-count`,
  `active-user-per-day`, `active-room-per-day`), with no query but `days`. Every request passes one allow-list in
  the code ([src/dparty_stats/domain/gate.py](src/dparty_stats/domain/gate.py)), documented in
  [specs/001-d-party-stats/contracts/d-party.md](specs/001-d-party-stats/contracts/d-party.md). Each request names
  the plugin and its version in its User-Agent, has a 10-second timeout for the whole request, and does not follow
  redirects. It uses the system's proxy settings, like a browser; a dead IPv6 route does not hold it up, because the
  plugin tries d-party's IPv4 and IPv6 addresses side by side.
- **What it never sends.** No `POST`, `PUT`, `PATCH` or `DELETE`; no other part of d-party (rooms, bookmarks,
  history, sessions, announcements, the admin site); no cookies, credentials or tokens (it has none); no telemetry.
- **A press** opens the stats page in your default browser; the plugin itself sends nothing for it.
- **Lag.** According to d-party's source code, it keeps period totals and daily series for 5 minutes (its default)
  before it counts them again, so those figures can be a few minutes behind; the live figures are counted on every
  request.

The rules behind this: [.specify/memory/constitution.md](.specify/memory/constitution.md).

## Troubleshooting

The plugin's log is `logs/plugin.log` next to the executable, in the plugin folder (Windows:
`%APPDATA%\HotSpot\StreamDock\plugins\com.unotakashi.d-party-stats.sdPlugin\logs\plugin.log`). It records the start
and stop, each read (the resource, "ok" or "not modified", and how long it took), each failed read with its reason
(status code, timeout, connection error) and the wait before the next try, and nothing personal. It keeps up to about 1 MB and two older files.

| Problem | Fix |
|---|---|
| The actions do not appear | Check that `com.unotakashi.d-party-stats.sdPlugin` is a folder directly in the plugins folder, then quit Stream Dock completely and start it again: it reads new plugins only at start-up. |
| `--` with OFFLINE | d-party could not be reached. Check the network and https://d-party.net/stats; the plugin keeps trying (up to every 15 minutes) and the figures appear when a read succeeds. The log names the reason. |
| Faded figures with "Nm ago" | The last reads failed, or the figures are more than two minutes old; the figures shown are the last good ones. Nothing to do: they update when d-party answers again. |
| Totals or trend differ from the stats page for a few minutes | d-party recounts them every 5 minutes (from its source code); the plugin reads them every minute. |
| A press does nothing and the control flashes a warning | No browser could be started; set a default browser. |
| macOS: the plugin does not start | Clear the quarantine flag (Install, step 3). |

To report a problem, open an issue with the end of `plugin.log` ([CONTRIBUTING.md](CONTRIBUTING.md)).

## Untested

- **macOS**: built and smoke-tested by CI (on the simulated d-party, and with the HTTP client against a local fake
  d-party), not yet run on a Mac. A step-by-step test to
  run and send back: [docs/testing-macos.md](docs/testing-macos.md).
- **On the device**: on 2026-12-24 the user placed the actions on an N4 Pro E (MiraBox Stream Dock 3.10.206,
  Windows 11) and confirmed the pictures and the controls against d-party.net/stats; that read all seven requests on
  the real service. The log showed each visible statistic read exactly once a minute over two runs of six and seven minutes; an
  hour-long run has not been recorded yet.
- **`304`, `429` and `503` from the real service**: never provoked on purpose; tests cover them with a fake d-party.
- **Upstream-only Stream Dock events**: the tap on the control bar (`touchTap`) and waking from sleep
  (`systemDidWakeUp`, after which the plugin reads the visible figures again, still at most once a minute each) are
  upstream Stream Dock behaviour that has not been verified on the device.

## Development

[docs/development.md](docs/development.md) (set-up, tests, the simulator, building, releasing) and
[AGENTS.md](AGENTS.md) (for coding agents). How it was specified, researched and designed (GitHub Spec Kit):
[specs/001-d-party-stats/](specs/001-d-party-stats/) (spec, research, design, plan, data model, contracts,
quickstart, tasks) and the project's [constitution](.specify/memory/constitution.md).

## License

[MIT](LICENSE). Parts of the plugin runtime are derived from the MiraboxSpace StreamDock-Plugin-SDK (MIT). The plugin
and category icons are the d-party mark, from the d-party repository (MIT), used with the permission of the d-party
project. Those notices and the list of the software bundled in the binaries are in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md); the full licence texts of that software are in the zip's
`THIRD_PARTY_LICENSES.txt`. Not affiliated with or endorsed by MiraBox.
