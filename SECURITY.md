# Security policy

Please report a security problem privately through
[GitHub's private vulnerability reporting](https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/security/advisories/new)
instead of a public issue. Expect a first answer within a week.

The plugin runs locally as the signed-in user and opens no network ports: it connects to MiraBox Stream Dock's local
WebSocket and sends read-only `GET` requests to d-party's public statistics API at `https://d-party.net`, each
checked against one allow-list in `src/dparty_stats/domain/gate.py` (seven paths under `/api/v1/statistics/`, no
query but `days`). It follows no redirect, sends no cookie, holds no credentials and sends no telemetry. Each
statistic is read at most once a minute, one request at a time, and only while a control showing it is visible. A
press opens the stats page in the default browser (HTTPS only).

Release builds are made by GitHub Actions from tagged commits; each release lists the SHA-256 of its files and
carries build provenance attestations.
