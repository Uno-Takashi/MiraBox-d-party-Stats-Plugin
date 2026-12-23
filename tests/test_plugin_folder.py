"""The plugin folder: every image the manifest names exists at its size, the actions match the code, and the
manifest says the plugin is not affiliated with MiraBox (FR-018)."""

import json
from pathlib import Path

from PIL import Image

from dparty_stats.domain.controls import ACTIONS

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "com.unotakashi.d-party-stats.sdPlugin"
MANIFEST = json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))


def size(rel: str) -> tuple[int, int]:
    with Image.open(PLUGIN / rel) as img:
        return img.size


def test_manifest_images_have_their_sizes():
    assert size(MANIFEST["Icon"]) == (144, 144) and size(MANIFEST["CategoryIcon"]) == (56, 56)
    for action in MANIFEST["Actions"]:
        assert size(action["Icon"]) == (72, 72)
        for state in action["States"]:
            assert size(state["Image"]) == (144, 144)


def test_actions_match_the_code():
    suffixes = [a["UUID"].rsplit(".", 1)[1] for a in MANIFEST["Actions"]]
    assert suffixes == list(ACTIONS)
    assert all(a["UUID"].startswith("com.unotakashi.d-party-stats.") for a in MANIFEST["Actions"])
    assert all(a["Controllers"] == ["Keypad", "Knob"] for a in MANIFEST["Actions"])
    assert all(not a["UserTitleEnabled"] for a in MANIFEST["Actions"])
    assert all((PLUGIN / a["PropertyInspectorPath"]).exists() for a in MANIFEST["Actions"])


def test_not_affiliated_with_mirabox():
    assert "Not affiliated with MiraBox" in MANIFEST["Description"]
    assert MANIFEST["CodePathWin"] == "d-party-stats.exe" and MANIFEST["CodePathMac"] == "d-party-stats"
