# Contract: Stream Dock <-> d-party Stats

Plugin id `com.unotakashi.d-party-stats`; MiraBox Stream Dock 3.10.206 or later. The plugin connects to
`ws://127.0.0.1:<port>` and registers with `registerEvent` and the plugin UUID it was started with (`-port`,
`-pluginUUID`, `-registerEvent`, `-info`). Protocol details (verified or upstream): the Stream Dock skill's
`references/protocol.md`.

## Events handled

| Event | Actions | Fields used | What the plugin does |
|---|---|---|---|
| willAppear | all | context, action, payload.controller, payload.settings | create the control, clear the title, draw its current state (`--` before any read), subscribe to its resources |
| willDisappear | all | context | unsubscribe (resources with no subscriber stop being read); keep nothing for the context |
| deleteAction | all | context | the same |
| didReceiveSettings | all | payload.settings | validate, re-subscribe if the needed resources changed, redraw |
| keyUp | all (keys) | (the stored settings) | open the stats page for the control's period (totals) or window (trend) |
| dialRotate | totals, trend (knobs) | payload.ticks | step the period or window, clamped; redraw at once; save with `setSettings`; live ignores turns |
| dialUp | all (knobs) | | open the stats page as for keyUp |
| touchTap (upstream) | all (knobs) | | the same as dialUp |
| systemDidWakeUp (upstream) | - | | make every subscribed resource due now (still never sooner than 60 s after its last attempt, nor before the end of a `Retry-After` the service sent; the plugin's clock counts the time the computer slept) |

`keyDown` and `dialDown` are received and ignored (act on release).

## Commands sent

| Command | When | Payload |
|---|---|---|
| setImage | after any change of the control's picture, never twice the same picture in a row | target 0, a PNG data URL of 144x144 (key) or 176x112 (knob) |
| setTitle | once on willAppear | `""` (the picture carries the text) |
| setSettings | after a knob turn changed `days` or `window` | the whole settings object |
| showAlert | a press when no browser could be started | none |

No `openUrl`: pages open with the system browser from the plugin process (Python `webbrowser`), as in the GitHub
Monitor plugin, without relying on an upstream-only command.

Stats page addresses: `https://d-party.net/stats` (live), `https://d-party.net/stats?days=<days>` (totals),
`https://d-party.net/stats?days=<window>` (trend). Always the real site, even when `DPARTY_STATS_BASE_URL` points
the API at a loopback fake.

## Property inspector

One page (`propertyInspector/index.html` with `pi.js`, a dependency-free script from the skill's template) shows the
rows of the current action and placement and saves the whole settings object with `setSettings` (no messages to the
plugin). Values are saved as the strings the selects hold; the plugin validates them:

| Action | Rows |
|---|---|
| live | Show (keys): both / users / rooms; Look |
| totals | Figure (keys): users / rooms / reactions; Period: 1 / 7 / 30 / 365 days; Look |
| trend | Series: entries / rooms; Window: 7 / 30 days; Look |

Look (the `theme` setting): mono ("White") / red ("d-party red"). Values and defaults: [../data-model.md](../data-model.md), Settings.

## Manifest

`com.unotakashi.d-party-stats.sdPlugin/manifest.json`: Name "d-party Stats", category "d-party Stats" with the
d-party mark as plugin and category icon; three actions, each with controllers `Keypad` and `Knob`:

| Action UUID | Name | Icon |
|---|---|---|
| `com.unotakashi.d-party-stats.live` | Live | the filled live icon |
| `com.unotakashi.d-party-stats.totals` | Totals | the filled sigma |
| `com.unotakashi.d-party-stats.trend` | Daily trend | the filled bars |

`CodePath` `d-party-stats.exe` (Windows) and `d-party-stats` (macOS). Stream Dock reads the manifest only at start-up.
