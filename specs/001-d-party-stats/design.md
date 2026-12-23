# Design: d-party Stats

<!-- specs/001-d-party-stats/design.md: the icon, colour, control-bar and key-face rounds (steps 3 and 4 of the
     Stream Dock skill) and the user's picks. Sheets live next to it in design/; plan.md links this file; the
     state names here become the states of data-model.md. -->

Status: **decided on 2026-12-24** (every recommended option, in both rounds); the final icons are in `design/final/`
and exported into the plugin folder. All sample figures are invented.

The PNGs were rendered from each sheet's `sheet.svg` with headless Chrome on Windows (the optional resvg renderer
of `svg-tools.mjs` is not installed); text in the mockups uses the system font, while the device pictures will be
drawn by the plugin's renderer, so letter shapes and widths will differ slightly.

## Decisions

| Date | Decision | Chosen | From |
|---|---|---|---|
| 2026-12-24 | Icon family | **filled** (C, G, K, O of icons round 1) | outline, rounded, filled, pixel |
| 2026-12-24 | Plugin and category icon | **the d-party mark** (Q) | the family's chart bubble, the d-party mark |
| 2026-12-24 | Live knob | **layout A** (two columns) | A, B |
| 2026-12-24 | Totals knob | **layout A** (three rows, up to five digits whole) | A, B |
| 2026-12-24 | Trend knob | **layout A** (bars below) | A, B |
| 2026-12-24 | Key faces | **as shown** in key faces round 1 | one layout per action |
| 2026-12-24 | Default theme | **mono** (white on black), as the constitution requires | - |
| 2026-12-24 | Colour themes offered | **red** (the d-party mark's #fb2c36) besides mono | red, blue, none |
| 2026-12-24 | Icon colour | **flat** (column 2 of colour round 1: B, I, P, W): the mark in its red on a dark tile, the action icons red on the same tile | columns 1-7 |

The d-party mark is used with the permission of its owner, given on 2026-12-24 (the d-party project, MIT
licence).

## Icons

Round 1 (monochrome, 2026-12-24): [design/icons-round-1/sheet.png](design/icons-round-1/sheet.png) (letters in
`design/icons-round-1/labels.json`). One row per subject, one column per family; Q is the d-party mark.

| Letters (row) | Subject | Accent parts (`class="accent"`) |
|---|---|---|
| A-D | plugin: a speech bubble with a bar chart ("party" + "stats") | the bars |
| E-H | live: two people and a live dot | the live dot |
| I-L | totals: a sigma | the middle chevron |
| M-P | trend: daily bars, today's bar tallest | today's bar |
| Q | the d-party mark (dp), from the d-party repository | none |

| Column | Family | Description |
|---|---|---|
| 1 | outline | 6 px strokes, sharp (miter) corners, square ends |
| 2 | rounded | 10 px strokes, round corners and ends |
| 3 | filled | solid shapes with knocked-out details |
| 4 | pixel | drawn with 12 px cells, blocky |

Colour round 1 (2026-12-24, the chosen filled family and the mark):
[design/colour-round-1/sheet.png](design/colour-round-1/sheet.png) (letters in `design/colour-round-1/labels.json`).
One row per subject (A-G the mark, H-N live, O-U totals, V-AB trend), one column per treatment, accent #fb2c36
(the mark's red) and accent 2 #ff9f43 (orange).

| Column | Treatment | Look |
|---|---|---|
| 1 | mono | white on black |
| 2 | flat | red on a dark tile (#111418); the mark as on the d-party site |
| 3 | duotone | white with the accent parts (live dot, chevron, today's bar) red |
| 4 | gradient | red to orange |
| 5 | pastel | pale red tile, dark red lines |
| 6 | neon | glowing red, accent parts orange |
| 7 | off | dim grey (#5a5a5a), for a stale or disabled key |

The flat icons are what the actions list shows, and what a key shows for the moment before the plugin draws its
face; the faces the plugin draws follow the `theme` setting (mono by default).

## Control bar

Mockups (2026-12-24), one sheet per knob kind; each row is one state of one layout, the three columns are the
themes **mono** (default), **red** and **blue** side by side (letters in each sheet's `labels.json`).

| Kind | Sheet | Layout A | Layout B |
|---|---|---|---|
| live | [design/control-bar-round-1-live/sheet.png](design/control-bar-round-1-live/sheet.png) | "LIVE" and the live dot on top; users and rooms as two large figures side by side, captions below | the same top; two rows, caption left and figure right |
| totals | [design/control-bar-round-1-totals/sheet.png](design/control-bar-round-1-totals/sheet.png) | the period and four position dots on top; three rows (users, rooms, reactions), caption left and figure right | the same top; three columns with shortened figures and captions below |
| trend | [design/control-bar-round-1-trend/sheet.png](design/control-bar-round-1-trend/sheet.png) | series and window top left, today's figure top right; the bars across the bottom | series and window on top; today's figure large on the left, the bars on the right |

Rows and their letters (mono, red, blue):

| Row | live | totals | trend |
|---|---|---|---|
| A normal | A-C | A-C (365 days) | A-C (7 days) |
| A loading | D-F | D-F (just turned to 30 days) | D-F |
| A stale (3 minutes old) | G-I | G-I | G-I |
| A offline (nothing read) | J-L | J-L (7 days) | J-L (rooms) |
| A 30-day window | - | - | M-O |
| B normal | M-O | M-O | P-R |
| B loading | P-R | P-R | S-U |
| B stale | S-U | S-U | V-X |
| B offline | V-X | V-X | Y-AA |
| B 30-day window | - | - | AB-AD |

| Element | mono | red | blue |
|---|---|---|---|
| live dot, today's bar, current period dot | white | #fb2c36 | #60a5fa |
| other bars | #8a8a8a | #8a8a8a | #8a8a8a |
| figures | white | white | white |
| stale and offline figures, stale bars | #5a5a5a | #5a5a5a | #5a5a5a |
| stale note ("3m ago") | white | #f5a623 | #f5a623 |
| offline note | #6e6e6e | #6e6e6e | #6e6e6e |

Shortening figures: a figure that does not fit is shortened (52,827 becomes 52.8k, 486,301 becomes 486.3k or
486k, 1,234,567 becomes 1.23M); layout A of totals keeps up to five digits whole.

## Key faces

Mockups (2026-12-24): [design/key-faces-round-1/sheet.png](design/key-faces-round-1/sheet.png), 144x144, themes
mono / red / blue in the columns.

| Letters | Key | Row |
|---|---|---|
| A-C | live, both figures | normal |
| D-F | live, users only | normal |
| G-I | live, both figures | stale |
| J-L | live, both figures | offline |
| M-O | totals, users, 365 days | normal |
| P-R | totals, users, 30 days | loading |
| S-U | totals | stale |
| V-X | totals, 7 days | offline |
| Y-AA | trend, entries, 7 days | normal |
| AB-AD | trend | loading |
| AE-AG | trend | stale |
| AH-AJ | trend, rooms | offline |
| AK-AM | trend, entries, 30 days | normal |

## Regenerating

- Source SVGs (repository root): `design/icons/`, the colour treatments in `design/colour/` (`svg-tools.mjs treat
  <icon> --treatment all --accent "#fb2c36" --accent2 "#ff9f43"`, plus `--treatment off`) (written by `design/tools/make_icons.py <design/icons>
  <path to the d-party repository's frontend/src/components/logo-data.ts>`), control-bar and key-face mockups in
  `design/knob/` and `design/key/` (written by `design/tools/make_mockups.py design`).
- Sheets: `node <skill>/scripts/svg-tools.mjs sheet --size key|knob --columns <n> --png --browser <browser>
  --work <Windows temporary folder> --title <title> --out specs/001-d-party-stats/design/<sheet> <files in row
  order>`.
- Device pictures will be rendered by the plugin's renderer; the chosen icons go to `design/final/` and are
  exported into the plugin folder by `svg-tools.mjs export`.
