---
name: release
description: Publish a new version of the d-party Stats plugin as a GitHub release. Picks the version (Semantic Versioning), bumps it in pyproject.toml, manifest.json and src/dparty_stats/_version.py, writes the CHANGELOG section, merges the release pull request once CI is green, pushes the vX.Y.Z tag, watches the release workflow build Windows and macOS, and checks the published zip, checksums and build provenance. Asks before anything public happens. Use when asked to "release", "publish a version", "cut vX.Y.Z", "tag a release", or when maintenance decides to publish a patch release.
metadata:
  internal: "true"
---

# release — publish vX.Y.Z

Read [AGENTS.md](../../../AGENTS.md) first. Nothing public happens without the user: **ask** before pushing the tag.

## 1. Choose the version

- Semantic Versioning. While `0.x`, a breaking change bumps the minor. A renamed or removed action UUID or setting key
  is breaking (placed keys lose their settings).
- `git fetch origin --tags && git log --oneline $(git describe --tags --abbrev=0 2>/dev/null || git rev-list --max-parents=0 HEAD)..origin/main`
  lists what is new. **Ask** the user to confirm the version when it is not obvious.

## 2. The release pull request (`release/vX.Y.Z`)

1. Bump the version in `pyproject.toml`, `com.unotakashi.d-party-stats.sdPlugin/manifest.json` and
   `src/dparty_stats/_version.py` (`tests/test_versions.py` checks they agree); `uv lock` (the project version is in
   the lock).
2. Move `CHANGELOG.md`'s Unreleased entries into `## [X.Y.Z] - <date>`; the release workflow uses that section as the
   notes. Say what was tested on a real device and what only in CI (macOS: CI only, `docs/testing-macos.md`).
3. Update the README if install steps or settings changed.
4. `uv run ruff check . && uv run ruff format --check . && uv run pytest --cov && uv run python scripts/screenshots.py --check`.
5. Open the PR, wait for every CI check (the Windows and macOS builds included), merge with `gh pr merge --merge`.

## 3. Tag and publish (ask)

**Ask** "Push tag vX.Y.Z and publish the release?". If yes:

```bash
git switch main && git pull --ff-only
git tag -a vX.Y.Z -m vX.Y.Z && git push origin vX.Y.Z
gh run watch $(gh run list --workflow release.yml --limit 1 --json databaseId --jq '.[0].databaseId')
```

The workflow runs the tests again, builds both binaries, smoke-tests them, packages one zip (it fails when the tag
does not match the version), attests its provenance and creates the release from the CHANGELOG section.

## 4. Check the published release

In an empty temporary folder:

```bash
gh release download vX.Y.Z --repo Uno-Takashi/MiraBox-d-party-Stats-Plugin
sha256sum -c SHA256SUMS.txt
gh attestation verify com.unotakashi.d-party-stats.sdPlugin.zip --repo Uno-Takashi/MiraBox-d-party-Stats-Plugin
unzip -l com.unotakashi.d-party-stats.sdPlugin.zip   # d-party-stats.exe, d-party-stats, LICENSE, notices, licences
python3 -c "import zipfile;z=zipfile.ZipFile('com.unotakashi.d-party-stats.sdPlugin.zip');print(oct(z.getinfo('com.unotakashi.d-party-stats.sdPlugin/d-party-stats').external_attr>>16))"
```

The macOS binary must be `0o100755`; the manifest's `Version` must be X.Y.Z. Never move or delete a pushed tag and
never replace a published file: fix a broken release with the next patch version.

## 5. Report

The version, the release URL, the checks above (PASS / FAIL), what is tested on a device and what only in CI.
