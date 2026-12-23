# Research: d-party Stats

Phase 0 of the plan. This part is the feasibility check (step 2 of the Stream Dock skill), written before
`speckit-plan`; the plan adds its own decisions under "Plan decisions". Checked on 2026-12-24.

## Feasibility verdict

- **Decision**: **Go** (proposed; waiting for the user's approval).
- **Rationale**: every figure the spec asks for is served by d-party's own statistics API, the same API the
  stats page uses: public `GET` endpoints with no authentication, reachable over plain HTTPS from Windows and
  macOS with no elevation, driver or other app. Three endpoints were probed read-only and answered as the schema
  says.
- **Alternatives considered**: scraping the stats page (its figures are rendered on the server from the same API,
  so scraping adds fragility and no data); reading the database or the backend's cache directly (needs access to
  the cluster and credentials: out of the question for a desk display); a push channel such as a WebSocket (the
  backend offers none for statistics).
- Not possible / limits:
  - no push: figures are polled (every 60 seconds, the user's choice);
  - period totals and daily series are cached by the backend for 5 minutes by default, so they can lag by up to
    5 minutes even when read every 60 seconds; live figures are computed on each request;
  - no `ETag`, `Last-Modified` or `Cache-Control` header is sent, so conditional requests cannot save anything
    today (the client still uses them if they appear);
  - macOS is built and smoke-tested by CI only.

## Summary

- Interface: d-party backend REST API v1, `https://d-party.net/api/v1/statistics/*`, described by the OpenAPI
  schema in the public d-party repository (`backend/openapi.json`, schema version 1.0.0) and used by the stats
  page (`frontend/src/infrastructure/stats.ts`).
- Authentication: none. The REST API sets no authentication classes and allows anyone; the schema lists no
  security requirement.
- Limits: the reverse proxy limits `/api/` to 20 requests per second per client with a burst of 50 (from the
  repository's nginx configuration, not probed); the backend caches period statistics for `STATS_CACHE_SECONDS`
  (default 300). The plugin's own limit is far lower: at most one read per distinct figure per 60 seconds.
- Operating systems: Windows 11 (probed from this machine with `curl`; the plugin is not built yet); macOS expected
  (plain HTTPS), built and tested by CI only.
- Stream Dock: N4 Pro E: keys 144x144, knob segment 176x112, Stream Dock 3.10.206 (verified by the skill's
  plugins); `touchTap` and `openUrl` are upstream-only in the skill's notes and were used by the GitHub Monitor
  plugin.
- Spec Kit: 1.5.1 via `specify init` (integration `claude`, scripts `sh`).

## Sources

| Source | Official or undocumented | What it covers | Checked |
|---|---|---|---|
| [d-party repository](https://github.com/d-party/d-party), `backend/openapi.json` | official (the service's own schema) | every statistics endpoint, its `days` parameter (1 to 365, default 365) and its response shape | 2026-12-24 |
| d-party repository, `backend/api/views.py` | official (source) | the 5-minute cache of period statistics, live figures computed per request, `400` for a bad `days` | 2026-12-24 |
| d-party repository, `backend/d_party/settings.py` | official (source) | no authentication, JSON only, `STATS_CACHE_SECONDS` default 300, day boundaries in the server's `TIME_ZONE` | 2026-12-24 |
| d-party repository, `nginx/conf.d/http.conf` | official (source) | 20 requests per second, burst 50, `429` when exceeded | 2026-12-24 |
| d-party repository, `frontend/src/infrastructure/stats.ts` and `frontend/src/components/stats/` | official (source) | which endpoints the stats page reads and the labels it shows | 2026-12-24 |
| [d-party stats page](https://d-party.net/stats) | official | the figures the plugin must match; `?days=N` (1 to 365) selects the period | 2026-12-24 |

## Findings

| Question | Answer | Source | Checked |
|---|---|---|---|
| Interface exists and is documented | Yes: eleven `GET` endpoints under `/api/v1/statistics/`, in the OpenAPI schema; the stats page reads all eleven | `backend/openapi.json`, `stats.ts` | 2026-12-24 |
| Authentication and credentials | None needed; no cookie or token is sent | `settings.py`, probes | 2026-12-24 |
| Elevation (administrator, driver, another app running) | None: plain HTTPS from the signed-in user | probes | 2026-12-24 |
| Rate limits, push or poll, latency | Poll only. 20 r/s per client at the proxy. Period figures cached 5 minutes by the backend; live figures fresh per request (response times not measured) | `http.conf`, `views.py`, probes | 2026-12-24 |
| Caching headers | None: no `ETag`, `Last-Modified` or `Cache-Control`; Cloudflare in front reports `cf-cache-status: DYNAMIC` (not cached at the edge) | probes | 2026-12-24 |
| Reach on Windows | HTTPS to `d-party.net` works from this PC | probes | 2026-12-24 |
| Reach on macOS | Expected (plain HTTPS); not tried | none | unknown |
| Stream Dock controls on the user's device | N4 Pro E keys and knobs, as in the user's other plugins | skill notes | 2026-12-24 |
| Exclusive access (vendor software, other processes) | None | n/a | 2026-12-24 |
| Write risks | The same API has write endpoints (fixed rooms, bookmarks, history, sessions): never sent; the request gate allows only the statistics paths and `GET` | `backend/openapi.json` | 2026-12-24 |

### The endpoints and what the spec uses them for

All answer `200` with JSON. `days` is optional, an integer from 1 to 365 (default 365); anything else answers
`400` with `{"message": ...}`.

| Path under `/api/v1/statistics/` | `days` | Answer | Stats page label | Spec |
|---|---|---|---|---|
| `user-alive-count` | no | `{"data": {"count": int}}` | users connected (接続中ユーザー) | story 1 |
| `room-alive-count` | no | `{"data": {"count": int}}` | rooms open (接続中ルーム) | story 1 |
| `user-all-count` | yes | `{"data": {"count": int}}`, users created in the period | users (累計ユーザー) | story 2 |
| `room-all-count` | yes | `{"data": {"count": int}}`, rooms created in the period | rooms (累計ルーム) | story 2 |
| `reaction-all-count` | yes | `{"data": {"count": int}}`, reactions in the period | reactions (累計リアクション) | story 2 |
| `active-user-per-day` | yes | `{"data": [{"day": "YYYY-MM-DD", "count": int}, ...]}`, room entries per day, every day from the start of the period to today, oldest first | daily chart, users | story 3 |
| `active-room-per-day` | yes | same shape, rooms created per day | daily chart, rooms | story 3 |
| `reaction-count`, `effect-count` | yes | per-type counts | reactions and effects by type | out of scope |
| `hourly-average-user`, `weekday-average-user` | yes | averages per hour or weekday | hourly and weekday charts | out of scope |

"Today" is the last day of a daily series: the backend counts days in its own `TIME_ZONE` and fills days without
data with 0, so the plugin needs no clock of its own for the trend.

## Probes on the real service or device

User-Agent `DParty-Stats-StreamDock-Plugin/0.0 (feasibility check)`, one request every two seconds, plain `GET`,
no cookies.

| Date | Command or request (read-only) | Device / account | Result |
|---|---|---|---|
| 2026-12-24 | `GET /api/v1/statistics/user-alive-count` | none (public) | `200`, `{"data":{"count":10}}`, no caching headers |
| 2026-12-24 | `GET /api/v1/statistics/room-alive-count` | none (public) | `200`, `{"data":{"count":6}}`, no caching headers |
| 2026-12-24 | `GET /api/v1/statistics/user-all-count?days=365` | none (public) | `200`, `{"data":{"count":52827}}`, no caching headers |

## Verified and unverified

- Verified on the real service: the three probed endpoints, their answers and headers, from Windows 11 on
  2026-12-24.
- Verified from the source only: the other eight endpoints' shapes, the 5-minute cache, the proxy's limit.
- Not verified: macOS (no Mac here: CI only); the behaviour under a `429` or `503` from the real service (never
  provoked on purpose; the fake d-party covers it).

## Risks and safety rules

- The service runs on a small self-hosted cluster: at most one read per distinct figure per 60 seconds, one
  request at a time, only for visible controls, backoff up to 15 minutes, `Retry-After` obeyed (constitution,
  principle II).
- Only `GET` to the statistics paths in `contracts/d-party.md`, with only `days` (constitution, principle I).
- A changed or broken answer must never crash the plugin or draw nonsense: it counts as a failed read.

## Open questions

- None blocking. The labels on the device are English versions of the stats page's labels (spec, Assumptions).

## Plan decisions

Added by `speckit-plan` in step 5.
