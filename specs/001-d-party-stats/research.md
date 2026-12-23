# Research: d-party Stats

Phase 0 of the plan. This part is the feasibility check (step 2 of the Stream Dock skill), written before
`speckit-plan`; the plan adds its own decisions under "Plan decisions". Checked on 2026-12-24; verdict approved by
the user on 2026-12-24.

## Feasibility verdict

- **Decision**: **Go**, approved by the user on 2026-12-24 (chosen from Go / Go with limits / Stop, together with
  the spec and the design picks, all as recommended).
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
- Operating systems: Windows 11 (probed with `curl`, then the plugin built and run on the device, 2026-12-24); macOS expected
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

| Path under `/api/v1/statistics/` | `days` | Answer | Stats page label (in English) | Spec |
|---|---|---|---|---|
| `user-alive-count` | no | `{"data": {"count": int}}` | users connected | story 1 |
| `room-alive-count` | no | `{"data": {"count": int}}` | rooms open | story 1 |
| `user-all-count` | yes | `{"data": {"count": int}}`, users created in the period | users | story 2 |
| `room-all-count` | yes | `{"data": {"count": int}}`, rooms created in the period | rooms | story 2 |
| `reaction-all-count` | yes | `{"data": {"count": int}}`, reactions in the period | reactions | story 2 |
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
- Verified on the device (N4 Pro E, MiraBox Stream Dock 3.10.206, Windows 11, 2026-12-24): the plugin, built on this
  PC with PyInstaller and installed into Stream Dock's plugins folder, registered and read d-party.net; the user
  placed the actions and confirmed the pictures and the controls ("display OK"). After the address race was added,
  the log showed every visible resource read exactly every 60 s (six resources, 05:33 to 05:40 and, with the
  current build, 05:41 to 05:47 including knob turns, no warning or error). The computer then slept (05:48 to 06:43,
  Windows' power events); after the wake Stream Dock restarted the plugin and switched pages, so the d-party controls
  were hidden and, as designed, nothing more was read. An hour-long run with the d-party page shown (SC-006) has not
  been recorded.
- Verified from the source only: the shapes of the four endpoints the plugin does not use, the 5-minute cache, the
  proxy's limit, the days without data filled with 0.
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

Added by `speckit-plan` in step 5 (2026-12-24).

### HTTP client: the standard library

- **Decision**: `urllib.request` with an opener that has no cookie handler and a redirect handler that refuses every
  redirect; TLS roots from certifi; a 10 s timeout; at most 256 KiB read.
- **Rationale**: seven small `GET`s need no HTTP library; refusing redirects keeps every request on the host the
  gate approved; certifi gives the frozen macOS binary the same roots as Windows (as in the GitHub Monitor plugin).
- **Alternatives considered**: `requests` or `httpx` (more dependencies and licences to bundle for no gain); following
  redirects (a redirect could leave the allowed host).

### The whole-request timeout

- **Decision**: run each request on a helper thread and wait at most 10 s for it; a request still running then is
  abandoned: its sockets (registered as soon as they exist, the TLS one before its handshake) are shut down and its
  connection class refuses to send anything more; at most a TCP connect already under way completes and is closed
  at once. Added after the
  review of 2026-12-24.
- **Rationale**: urllib's timeout applies to each socket operation, so slow headers or several addresses could hold
  the only worker for much longer than 10 s (measured: 3 s with a 0.5 s timeout); DNS cannot be interrupted at all.
  The guard keeps "one request at a time" even when a late DNS answer arrives for an abandoned request.
- **Alternatives considered**: a timer that only closes sockets (cannot stop DNS or a connect before the socket
  exists); setting the remaining time before every socket operation (needs http.client internals, still not DNS).

### Racing the addresses (Happy Eyeballs)

- **Decision**: connect with connect.py's race (RFC 8305): the address families alternate, a new attempt starts every
  250 ms or as soon as one fails, the first connection made wins and the others are closed.
- **Rationale**: on the device PC (Windows 11, 2026-12-24) IPv6 connects to d-party.net timed out (5 s each in a
  probe) while IPv4 connected in 0.03 s; `socket.create_connection` tries the addresses in turn, so every read of the
  installed plugin timed out although curl, which races the addresses, answered in 0.7 s.
- **Alternatives considered**: IPv4 only (breaks IPv6-only networks); a shorter connect timeout per address (still
  slow, and wrong on slow links); asyncio's happy eyeballs (the client is synchronous).

### Retry-After holds every resource

- **Decision**: a `Retry-After` on any resource stops every read until it has passed (review of 2026-12-24).
- **Rationale**: the proxy's limit is per client, and the spec says the plugin waits before reading again.
- **Alternatives considered**: per resource (the other resources would keep hitting a client that is over its limit).

### A clock that counts sleep

- **Decision**: the clock adapter's monotonic time is Python's `time.monotonic` on Windows and `CLOCK_MONOTONIC` on
  macOS; the scheduler uses it for the 60 s rule, Retry-After holds and the ages of readings.
- **Rationale**: Python's `time.monotonic` counts sleep on Windows (GetTickCount64) but not on macOS
  (mach_absolute_time); Apple documents `CLOCK_MONOTONIC` as continuing to increment while the system is asleep
  (upstream, not tried on a Mac). Without it, figures read before a long sleep would look fresh on a Mac and a
  Retry-After hold would last longer than asked. The wall clock was tried first (review of 2026-12-24) and dropped:
  a time synchronisation step could then cut the 60 s minimum short.
- **Alternatives considered**: the wall clock (steps); the wall clock only on wake-up (still trusts a step).

### Proxies

- **Decision**: a loopback test base never uses a proxy; the real base uses the system's proxy settings.
- **Rationale**: test traffic must stay on the machine (constitution I); for the real service a proxy only carries
  the same request to d-party.net, as the user's browser does.
- **Alternatives considered**: no proxy at all (the plugin would not work behind a required proxy); the system proxy
  for every base (an environment proxy would receive the tests' requests).

### One scheduler for every resource

- **Decision**: one scheduler entry per resource (endpoint and `days`), shared by all controls, read by one worker
  thread one at a time; the next read of a resource is never sooner than 60 s after its last attempt; a new
  subscription waits 0.6 s before it is due.
- **Rationale**: FR-007 and FR-008 and constitution II; the settle delay makes a fast series of knob turns read only
  the period left showing (spec story 2, scenario 4) at the cost of 0.6 s.
- **Alternatives considered**: one poller thread per control (duplicate requests); a fixed global tick reading
  everything (reads hidden resources).

### Trend series read once for both windows

- **Decision**: the per-day series are always read with `days=30`; the 7-day window shows the last 7 items.
- **Rationale**: one resource instead of two per series, and switching the window is instant without a request.
- **Alternatives considered**: `days=7` and `days=30` as separate resources (twice the requests, a `--` after each
  switch).

### Back-off and Retry-After

- **Decision**: after the n-th consecutive failure wait 60, 120, 240, 480, then 900 s; on `429` or `503` wait at least
  `Retry-After` (seconds or an HTTP date), clamped to 3600 s.
- **Rationale**: four reads per resource during a 10-minute outage and fresh figures within 15 minutes after it
  (SC-004); never a tight loop.
- **Alternatives considered**: a fixed 60 s retry (keeps loading a struggling service); no cap on `Retry-After` (a
  wrong header could silence the plugin for days).

### Conditional requests ready, not relied on

- **Decision**: store `ETag` and `Last-Modified` when an answer carries them and send them back; treat `304` as a
  good read.
- **Rationale**: constitution II asks for it; the probes found no such header today, so the code is exercised by the
  fake server only.
- **Alternatives considered**: leaving it out until d-party sends the headers (the constitution would then need an
  exception).

### Test and development switches

- **Decision**: `DPARTY_STATS_BASE_URL` (a loopback base only), `DPARTY_STATS_SIMULATOR=1` (invented figures, no
  network), `DPARTY_STATS_OPEN_LOG` (presses append the page address to a file instead of starting a browser),
  `DPARTY_STATS_TIME_SCALE` (makes the scheduler's clock run faster so the end-to-end test can see a 60 s interval
  and a back-off in seconds; honoured only with the simulator or a loopback base, never against d-party.net), and
  `PLUGIN_LOG_DIR` (where the log goes, as in the skill's template).
- **Rationale**: the end-to-end test and the binary's smoke test must run without d-party.net, a browser or a minute
  of waiting, while the real plugin can never be made to poll the real service faster.
- **Alternatives considered**: a shorter interval setting (could be pointed at the real service); no time scale (the
  end-to-end test would wait minutes, or could not check the interval at all).

### Pictures: Pillow's built-in font

- **Decision**: draw with Pillow's built-in scalable font at twice the size and scale down, ASCII text only; figures
  come as candidate strings and the renderer draws the first that fits.
- **Rationale**: no font file to bundle or license; the same look on Windows and macOS; the GitHub Monitor plugin
  does the same on the same device.
- **Alternatives considered**: bundling a font (a licence to carry, little gain for digits and capitals); SVG images
  (`setImage` with SVG is upstream-only).

### Pages open with the system browser

- **Decision**: Python's `webbrowser` from the plugin process; `showAlert` when it reports failure.
- **Rationale**: works the same on Windows and macOS; `openUrl` is upstream-only in the skill's notes.
- **Alternatives considered**: Stream Dock's `openUrl` (unverified here).
