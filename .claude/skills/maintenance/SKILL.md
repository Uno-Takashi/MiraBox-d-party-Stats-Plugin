---
name: maintenance
description: Periodic maintenance of this repository. Fixes known vulnerabilities first, then updates the Dev Container, the GitHub Actions (pinned to commit SHAs), Python and the uv dependencies (Pillow, websocket-client, certifi, PyInstaller), fixes the code when an update breaks it, checks the upstream sources (d-party's statistics API in the d-party repository, the MiraboxSpace SDK) for changes, keeps the request gate and contracts/d-party.md in step, and merges small pull requests once CI is green. Asks whether to publish a patch release afterwards. Use when asked for "maintenance", "update the dependencies", "security patches", "upgrade", or when called by bulk-maintenance.
metadata:
  internal: "true"
---

# maintenance — security fixes, dependency and toolchain updates

Read [AGENTS.md](../../../AGENTS.md) and `.specify/memory/constitution.md` first; their rules (read-only d-party,
a gentle client, nothing personal in the public repository, tests against fakes, English) apply here.

- Working directory `<W>` is `.maintenance/` at the repository root (git-ignored): notes, logs, worktrees.
- `<D>` is today's date (`date +%F`), used in branch names.
- **Ask** only where this file says **ask** (`AskUserQuestion`; when running as a bulk-maintenance subagent, stop
  there and return the question as "waiting for the user"). Decide everything else yourself and explain the decision
  in the pull request.
- Small pull requests, one per section below (§2–§5), Conventional Commits, never push to `main` directly. Always
  branch from a fresh `origin/main` (`git fetch origin` first).
- **Merging**: once every CI check is green, merge with `gh pr merge --merge`. Never merge red or undecided PRs.
- Only use versions published at least a day ago (`exclude-newer = "1 day"` in `pyproject.toml`, Dependabot
  `cooldown`).
- **d-party itself**: tests and CI never reach d-party.net (the fake server and the simulator,
  `DPARTY_STATS_SIMULATOR=1`). Never read any `.env` file, including the d-party repository's. A read-only check
  against the real service needs the user's agreement (§7).
- **Before every push**: `uv run python scripts/scan_public.py --commits origin/main..HEAD` (with the user's own words in `SCAN_PUBLIC_WORDS` or
  `--words-file`, never committed) must report nothing.

## 1. Prepare

1. `git status` must be clean on `main`; `git pull --ff-only`. If not clean, **ask** (do not touch it).
2. `mkdir -p .maintenance`.
3. Record the current state in `<W>/before.md`: `uv --version`, `uv run python --version`, `.python-version`,
   `uv tree --outdated --depth 1`, the feature versions in `.devcontainer/devcontainer-lock.json`, every `uses:` line
   in `.github/workflows/*.yml`, the SDK commit named in `THIRD_PARTY_NOTICES.md`, and the date of the last upstream
   review (§5) from the previous `before.md`.
4. Open pull requests: `gh pr list --state open`. Dependabot PRs are handled in the matching section (merge as is when
   CI is green; if your PR supersedes one, comment "included in #<yours>" and close it). Do not touch PRs opened by
   people.

## 2. Security first (`fix/security-<D>`)

1. Known vulnerabilities in the locked dependencies:
   ```bash
   uv export --frozen --no-hashes --no-emit-project --all-groups --format requirements-txt > .maintenance/req.txt
   uvx pip-audit -r .maintenance/req.txt
   ```
2. GitHub's view: `gh api repos/{owner}/{repo}/dependabot/alerts --jq '.[] | select(.state=="open") | [.security_advisory.severity, .dependency.package.name, .security_advisory.summary] | @tsv'`
   (if the API refuses, note it in the report).
3. Upgrade every package with a fix (`uv lock --upgrade-package <name>`), raise the lower bound in `pyproject.toml`
   when the fixed version needs it, run §4's checks, and merge this PR before anything else. A vulnerability without a
   fix: write it down for the report with what it affects (code shipped in the binaries, or development tools only).
   certifi carries the CA bundle: a new certifi release is a security update for the binaries.

## 3. Dev Container and CI (`ci/maintenance-<D>`)

1. **Dev Container features**: update `.devcontainer/devcontainer-lock.json` (the Dependabot devcontainers PR, else
   `devcontainer upgrade --workspace-folder .`). A new feature major: read its release notes and update
   `devcontainer.json`. A newer Ubuntu tag of `mcr.microsoft.com/devcontainers/base` is a candidate too.
2. **GitHub Actions** are pinned to commit SHAs with the version in a comment (`tests/test_workflows.py` checks both,
   and that one action has one pin everywhere). For each `uses:`, find the latest release
   (`gh api repos/<owner>/<action>/releases/latest --jq .tag_name`), resolve its commit (follow an annotated tag:
   `gh api repos/<o>/<a>/git/ref/tags/<tag>`, then `git/tags/<sha>` if the object is a tag), and update the SHA and
   the comment in every workflow. Read the release notes for renamed inputs. Run
   `uvx --from actionlint-py actionlint .github/workflows/*.yml` and `uvx zizmor --offline .github/workflows`.
3. **Merging**: lockfile-only changes, feature minor/patch updates and Actions updates: merge when CI is green. A base
   image or feature major goes in its own PR, merged only when `devcontainer build --workspace-folder <checkout>`
   passes on the host.

## 4. Python dependencies (`chore/deps-python-<D>`)

1. `uv lock --upgrade`, then `uv sync --frozen`. Raise the lower bounds in `pyproject.toml` to the versions you
   tested.
2. Majors deserve care:
   - **Pillow**: drawing or the built-in font may change. Run `scripts/screenshots.py`; if `docs/images` changes,
     look at the pictures (before/after) and commit the new ones in this PR. The static icons are exported from
     `design/final` with the Stream Dock skill's `svg-tools.mjs export` and do not change with Pillow.
   - **certifi**: nothing to change; it is the TLS root bundle of the frozen binaries.
   - **PyInstaller** (and pyinstaller-hooks-contrib): macOS one-file and console notes, the certifi hook;
     CI's smoke tests of the binaries must pass on Windows and macOS.
   - **websocket-client**: the MiraBox Stream Dock runtime (`adapters/streamdock/runtime`) and the end-to-end tests.
     **websockets** (dev only) is the fake Stream Dock.
   - `scripts/licenses.py` must still find a licence text for everything the binaries bundle (CI fails otherwise).
3. **Python patch version**: `.python-version` pins the exact 3.12.x (the file lists in `tests/data` were recorded
   with uv's CPython 3.12.16). Move it to the newest 3.12.x uv offers (`uv python list 3.12`) and refresh
   `tests/data/python-files-*.txt` from the `toc-windows-x86_64` and `toc-macos-arm64` artifacts of that PR's CI
   build (`build/main/PKG-00.toc`: its BINARY and EXTENSION entries whose source is in `sys.base_prefix`).
4. **Python itself**: when a newer stable Python has been out for three months and Pillow and PyInstaller
   support it, update `.python-version`, `requires-python`, ruff's `target-version` and the docs in one PR.
5. Checks (fix until they all pass):
   ```bash
   uv run ruff check . && uv run ruff format --check .
   uv run pytest --cov                       # fails under the threshold in pyproject.toml
   uv run python scripts/screenshots.py --check
   uv run python scripts/exe_smoke.py -- python main.py
   ```
   The Windows and macOS builds are checked by CI (`build.yml`); wait for both to be green.

## 5. Upstream sources (report, do not adopt blindly)

List what changed since the last review; adopt nothing without tests.

1. **d-party's statistics API** ([repository](https://github.com/d-party/d-party), `backend/openapi.json`,
   `backend/api/views.py`): changes to the seven endpoints in `specs/001-d-party-stats/contracts/d-party.md` (paths,
   the `days` range, the answers), the backend's statistics cache (`STATS_CACHE_SECONDS`), and whether answers now
   carry `ETag` or `Last-Modified` (the client already sends them back).
2. **The stats page** (`frontend/src/infrastructure/stats.ts`, `frontend/src/app/stats/page.tsx`): its labels and
   its `?days=` parameter, which the presses open.
3. **MiraboxSpace/StreamDock-Plugin-SDK**: commits to `SDPythonSDK/` since the commit named in
   `THIRD_PARTY_NOTICES.md`; fixes relevant to `adapters/streamdock/runtime` may be ported in a PR.

A request the plugin needs that is not on the allow-list goes into `domain/gate.py` and `contracts/d-party.md` in the
same PR (`tests/test_gate_contract.py` keeps them equal), and only if it reads public statistics: never a write.

## 6. Final checks

1. On `main` with everything merged: `git pull --ff-only && uv sync --frozen`, then §4's checks.
2. Independent review: give the merged diffs to a `general-purpose` subagent without your conclusions and fix what it
   finds that is real (in a new PR).
3. Run §2's `pip-audit` again; anything high/critical left goes in the report.

## 7. Read-only check against the real d-party (ask)

Only if the user is at the machine: **ask** "Check the plugin against d-party.net (a few read-only GETs, once a
minute)?". If yes, run the plugin under the skill's fake Stream Dock for a couple of minutes with the simulator off
(`env -u DPARTY_STATS_SIMULATOR -u DPARTY_STATS_BASE_URL -u DPARTY_STATS_TIME_SCALE uv run python main.py`: the Dev
Container sets `DPARTY_STATS_SIMULATOR=1`), or in MiraBox Stream Dock, and compare the figures with
https://d-party.net/stats.

## 8. Release (ask)

If the merged changes reach users (a security fix, or an update of a dependency shipped in the binaries: Pillow,
websocket-client, certifi, PyInstaller), **ask** "Publish v<next patch> with these
updates?". If yes, follow [the release skill](../release/SKILL.md) (`/release`) with the patch version chosen.

## 9. Report

```markdown
## maintenance <D>
- Security: fixed <packages / none>; left <package, severity, why / none>
- Merged PRs: #<n> <title> …
- Left open: #<n> <title> — <reason>
- Versions: Python <a> → <b> · uv · Pillow · certifi · PyInstaller · websocket-client (majors only) · Actions
- Upstream: d-party statistics API <changes / none> · stats page <changes / none> · StreamDock SDK <new commits / none>
- Behaviour changes: <pictures, requests, build output / none>
- Release: <v<x.y.z> published / not released (why)>
- Gates: ruff · pytest --cov · images · CI build (Windows, macOS) · devcontainer build (majors only) · public scan · real d-party check (SKIP unless asked)
- Follow-ups for the user: <…>
```

## 10. Clean up

Remove worktrees under `.maintenance/wt/` and delete merged local branches. Keep `.maintenance/` (git-ignored).
