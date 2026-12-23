# Contract: d-party Stats -> d-party

Everything d-party Stats sends to d-party, how it is encoded, where it comes from and what was verified. Every
request in the code is listed here; add new ones in the same change. `domain/gate.py` must allow exactly these
requests, and `tests/test_gate_contract.py` compares it with this file. Sources and the reasoning behind each choice
are in `../research.md`.

## Sources

| Source | What it covers | License / terms | Checked |
|---|---|---|---|
| [d-party repository](https://github.com/d-party/d-party), `backend/openapi.json` (schema version 1.0.0) | every statistics endpoint, `days`, the answers | MIT | 2026-12-24 |
| d-party repository, `backend/api/views.py`, `backend/d_party/settings.py`, `nginx/conf.d/http.conf` | caching, no authentication, the proxy's limit | MIT | 2026-12-24 |
| Probes in `../research.md` | three endpoints on the real service | - | 2026-12-24 |

## Connection and authentication

- Base URL: `https://d-party.net`. For tests and development only, `DPARTY_STATS_BASE_URL` may name
  `http://127.0.0.1:<port>`, `http://[::1]:<port>` or `http://localhost:<port>`; any other value is ignored with a
  warning in the log and the real base is used.
- No authentication: no `Authorization` header, no cookie (no cookie handler), no token anywhere.
- Headers on every request: `User-Agent: d-party-stats-streamdock/<version> (+https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin)`,
  `Accept: application/json`; `If-None-Match` / `If-Modified-Since` when the last answer for that resource carried
  an `ETag` / `Last-Modified`.
- TLS: the certifi bundle. Timeout: 10 s for the whole request (DNS, connect, TLS, headers and body together): the
  request runs on a helper thread; when it is not done in time it is abandoned, its sockets are shut down (a TLS
  handshake under way is cut short) and it sends nothing more; at most a TCP connect already under way completes and
  is closed at once. The host's addresses are raced (IPv4 and IPv6 alternate, a new attempt every 250 ms). Redirects are not followed (a `3xx` is a failed read). At most 256 KiB of body is read; a longer
  body is a failed read.
- Proxies: a loopback test base never uses one; the real base uses the system's proxy settings (as a browser does),
  so the request still goes only to `d-party.net`, through the proxy the user configured.
- One request at a time for the whole plugin.

## Requests used

All are `GET`, read only, JSON answers.

| Name | Request | Answer | Used by | Verified |
|---|---|---|---|---|
| users connected | `GET /api/v1/statistics/user-alive-count` | `{"data": {"count": int}}` | live | real service, 2026-12-24 |
| rooms open | `GET /api/v1/statistics/room-alive-count` | `{"data": {"count": int}}` | live | real service, 2026-12-24 |
| users in a period | `GET /api/v1/statistics/user-all-count?days=<d>` | `{"data": {"count": int}}` | totals | real service (`days=365`), 2026-12-24 |
| rooms in a period | `GET /api/v1/statistics/room-all-count?days=<d>` | `{"data": {"count": int}}` | totals | real service, 2026-12-24 (device check) |
| reactions in a period | `GET /api/v1/statistics/reaction-all-count?days=<d>` | `{"data": {"count": int}}` | totals | real service, 2026-12-24 (device check) |
| entries per day | `GET /api/v1/statistics/active-user-per-day?days=30` | `{"data": [{"day": "YYYY-MM-DD", "count": int}, ...]}` | trend (entries) | real service, 2026-12-24 (device check) |
| rooms per day | `GET /api/v1/statistics/active-room-per-day?days=30` | the same shape | trend (rooms) | real service, 2026-12-24 (device check) |

`<d>` is one of 1, 7, 30, 365 in the code; the gate accepts any integer from 1 to 365 written in plain digits, the
range the API documents. No other query parameter is sent or allowed.

## The allow-list (what `domain/gate.py` checks)

| Method | Host | Path | Query |
|---|---|---|---|
| GET | `d-party.net` (HTTPS) or the loopback base above | `/api/v1/statistics/user-alive-count` | none |
| GET | same | `/api/v1/statistics/room-alive-count` | none |
| GET | same | `/api/v1/statistics/user-all-count` | `days` = 1 to 365 |
| GET | same | `/api/v1/statistics/room-all-count` | `days` = 1 to 365 |
| GET | same | `/api/v1/statistics/reaction-all-count` | `days` = 1 to 365 |
| GET | same | `/api/v1/statistics/active-user-per-day` | `days` = 1 to 365 |
| GET | same | `/api/v1/statistics/active-room-per-day` | `days` = 1 to 365 |

Anything else is refused before it leaves the process and logged as `refused <METHOD> <path pattern>`.

## Errors and limits

| Code / condition | Meaning | What the plugin does |
|---|---|---|
| `200` with a valid answer | a good read | store the reading and the validators; next read in 60 s |
| `304` | unchanged (only after a conditional request) | keep the reading; a good read |
| `200` with an unexpected answer | changed format or an error page | a failed read; nothing drawn from it |
| `3xx` | a redirect | a failed read; not followed |
| `400` | bad `days` (should not happen: the gate allows only valid values) | a failed read |
| `404`, other `4xx` | the endpoint is gone or refused | a failed read |
| `429`, `503` | slow down (the proxy's limit) or unavailable | a failed read; wait at least `Retry-After` (seconds or an HTTP date, counted from the answer, at most 3600 s, for every resource; a wake-up does not shorten it) |
| other `5xx`, timeout, connection or TLS error | offline or broken | a failed read |

Failed reads keep the last reading (stale) and back off: 60, 120, 240, 480, then 900 s.

Rate limits: the proxy allows 20 requests a second per client with a burst of 50; the plugin sends at most one
request per resource per 60 s and one at a time (worst case 16 a minute). Period figures are cached by the backend
for 5 minutes.

## Safety rules

- Only the requests in the table above are sent, enforced by the allow-list in `domain/gate.py` (constitution
  principle I).
- Never sent: any `POST`, `PUT`, `PATCH` or `DELETE`; any path outside `/api/v1/statistics/` (rooms, fixed rooms,
  bookmarks, history, sessions, announcements, health, the admin site, WebSocket endpoints); cookies; credentials.
- Tests and CI never call `d-party.net`: they use the fake d-party server or the simulator.

## Untested

- None of the seven requests is untested on the real service any more: the device check of 2026-12-24 read all of
  them (the user confirmed the pictures).
- `304`, `429` and `503` from the real service (never provoked on purpose; the fake server covers them).
- macOS.
