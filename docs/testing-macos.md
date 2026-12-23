# Testing on macOS

d-party Stats has not been tried on macOS yet: the macOS binary is built and smoke-tested by CI only (on the
simulated d-party and against a local fake d-party, with a fake Stream Dock). These steps check it on a real Mac with MiraBox Stream Dock. They take
about 20 minutes. The plugin only reads d-party's public statistics, and nothing is installed outside Stream Dock's
plugins folder.

## What you need

- A Mac with Apple silicon (the build is arm64 only), macOS 11 or later.
- MiraBox Stream Dock 3.10.206 or later and a Stream Dock device with keys; an N4 Pro (or another device with knobs
  and a control bar) for the knob steps.
- Internet access to `https://d-party.net` and a browser, to compare the figures with
  [d-party.net/stats](https://d-party.net/stats). No account or token is needed.
- The plugin zip `com.unotakashi.d-party-stats.sdPlugin.zip`, from the
  [latest release](https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/releases/latest) or, before the first
  release, from the `release-files` artifact of a CI run.

## Install

1. Quit MiraBox Stream Dock completely (its menu bar icon, Quit).
2. Unzip into `~/Library/Application Support/HotSpot/StreamDock/plugins/`, so that
   `com.unotakashi.d-party-stats.sdPlugin` is a folder there.
3. Clear the download's quarantine flag, or macOS will refuse to start the binary (it is not signed by Apple):
   `xattr -dr com.apple.quarantine ~/Library/Application\ Support/HotSpot/StreamDock/plugins/com.unotakashi.d-party-stats.sdPlugin`
4. Start Stream Dock.

## Steps and expected results

Keep d-party.net/stats open in the browser to compare. The figures there and on the device are read at slightly
different moments, so a live figure may differ by a little until the next minute. The steps follow the acceptance
scenarios of [specs/001-d-party-stats/spec.md](../specs/001-d-party-stats/spec.md).

| # | Do | Expected |
|---|---|---|
| 1 | Open Stream Dock's action list | a **d-party Stats** category with three actions, Live, Totals and Daily trend, each with its icon; no Terminal window opened when Stream Dock started |
| 2 | Drag **Live** onto a knob | within 5 seconds the knob's control-bar segment shows LIVE, the users connected and the rooms open, as on the stats page |
| 3 | Turn that knob both ways | nothing changes |
| 4 | Press the knob and release it | the stats page opens in the default browser |
| 5 | Drag **Live** onto a key, open its settings, set Show to "Users connected" | the key shows one figure with "users"; when that figure changes on the stats page, the key follows within about a minute |
| 6 | Drag **Totals** onto a knob | "365 DAYS", four dots (the last one lit), and USERS, ROOMS and REACTIONS as on the stats page for 365 days |
| 7 | Turn the totals knob right | nothing changes (365 days is the end) |
| 8 | Turn it left one step | "30 DAYS" at once, its figures within 5 seconds (`--` until then) |
| 9 | Turn it quickly left as far as it goes, then once more | it stops at "1 DAY"; the extra turn changes nothing |
| 10 | Turn it right to "7 DAYS", quit Stream Dock completely and start it again | the knob shows "7 DAYS" again |
| 11 | Turn it to "30 DAYS" and press it | the stats page opens for 30 days (`https://d-party.net/stats?days=30`) |
| 12 | Drag **Totals** onto a key; set Figure to "Reactions" and Period to "7 days" | "7 DAYS", the reactions of the last 7 days and "reactions"; a press opens `?days=7` |
| 13 | Drag **Daily trend** onto a knob | ENTRIES, 7 DAYS, "today" with today's entries, and seven bars with the last one (today) marked |
| 14 | Turn it right, then left | 30 bars at once, then 7 bars again; a press opens `?days=30` or `?days=7` for the window shown |
| 15 | In its settings, set Series to "Rooms per day" | ROOMS, today's rooms created and the bars for rooms |
| 16 | On any control, set Look to "d-party red" | the live dot, today's bar or the current period dot turn red; "White" brings back white on black |
| 17 | Turn off Wi-Fi for about three minutes, then turn it on again | the figures stay, faded, with an age such as "2m ago"; a few minutes after Wi-Fi is back they are bright again |
| 18 | Quit Stream Dock, turn off Wi-Fi, start Stream Dock | every control shows `--`, then `--` with OFFLINE; when Wi-Fi is back, the figures appear by themselves (within 15 minutes at the most) |
| 19 | Turn off Wi-Fi and put the Mac to sleep straight away (within a minute) for at least five minutes, wake it, then turn Wi-Fi on | while Wi-Fi is still off after waking, the figures are faded with an age of at least the time asleep (for example "5m ago", not "0m ago" or "1m ago"); within a few minutes after Wi-Fi is back they are bright again (each failed read lengthens the wait: 1, 2, 4 minutes) (this checks that the plugin's clock counts sleep on macOS) |
| 20 | Optional: leave everything running for an hour | the figures keep matching the stats page; `plugin.log` (below) has no line with `ERROR` |

The period totals and the daily series can trail the stats page by a few minutes: d-party recounts them every 5
minutes, the plugin reads them every minute. If you happen to watch when the day changes on d-party's calendar, a
new bar for the new day appears after the next refresh.

## If something goes wrong

- The plugin's log:
  `~/Library/Application Support/HotSpot/StreamDock/plugins/com.unotakashi.d-party-stats.sdPlugin/logs/plugin.log`
- Stream Dock's own logs: look under `~/Library/Application Support/HotSpot/StreamDock/` (the exact folder is not
  verified on macOS).
- The actions do not appear, or the controls stay empty: check that step 3 of Install was done, then quit and start
  Stream Dock again.
- TLS or certificate errors in the log: report them (the binary carries its own root certificates, from certifi).

## What to send back

Open an issue (the "Bug report or platform report" form) with:

- the Mac model, macOS version, Stream Dock version and device;
- for each step above: OK or not OK, and what you saw (a photo of the device helps);
- whether a Terminal window opened at any point;
- the end of `plugin.log` (it holds no personal data).

## Uninstall

Quit Stream Dock completely, delete the `com.unotakashi.d-party-stats.sdPlugin` folder, start Stream Dock.
