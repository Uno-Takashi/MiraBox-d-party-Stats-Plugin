"""The version agrees in pyproject.toml, the manifest and the version module."""

import json
import tomllib
from pathlib import Path

from dparty_stats._version import VERSION

ROOT = Path(__file__).resolve().parents[1]


def test_versions_agree():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    manifest = json.loads(
        (ROOT / "com.unotakashi.d-party-stats.sdPlugin" / "manifest.json").read_text(encoding="utf-8")
    )
    assert project == manifest["Version"] == VERSION
