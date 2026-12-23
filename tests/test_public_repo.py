"""The public repository holds nothing personal (constitution III) and writes the service as "d-party" (FR-016)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import scan_public

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "com.unotakashi.d-party-stats.sdPlugin"
# Samples are assembled at run time, so this file does not itself hold what the scan looks for.
NAME = "al" + "ex"
WRONG_NAMES = re.compile(r"\bD-Party\b|\bD-party\b|\bd-Party\b|\bDParty\b|\bDparty\b|\bD Party\b|\bd party\b")


def test_tracked_files_hold_nothing_personal():
    assert scan_public.scan(ROOT) == []


@pytest.mark.parametrize(
    "line",
    [
        f"see /home/{NAME}/project/file.py",
        f"open /Users/{NAME}/Library",
        "C:\\Users\\" + NAME + "\\AppData",
        f"write to {NAME}" + "@mail.test",
        f"the mount /mnt/c/Users/{NAME}/AppData",
    ],
)
def test_the_scan_finds_personal_data(line):
    assert scan_public.scan_text("notes.md", line)


@pytest.mark.parametrize(
    "line",
    [
        "Co-Authored-By: Claude <noreply@anthropic.com>",
        "1234+someone@users.noreply.github.com",
        "runs-on: /home/runner/work",
        r"%APPDATA%\HotSpot\StreamDock\plugins",
        "/Users/Shared/",
        "/home/someone/project and /mnt/c/Users/<user>/AppData",
        "write to someone@example.com",
    ],
)
def test_the_scan_allows_what_is_not_personal(line):
    assert scan_public.scan_text("notes.md", line) == []


def test_licence_texts_may_carry_their_authors_addresses():
    assert scan_public.scan_text("THIRD_PARTY_NOTICES.md", "author" + "@mail.test") == []
    assert scan_public.scan_text("THIRD_PARTY_NOTICES.md", f"/home/{NAME}/") != []


def test_listed_words_are_found_case_insensitively(tmp_path):
    words = tmp_path / "words.txt"
    words.write_text("Secret Name\n\n", encoding="utf-8")
    loaded = scan_public.load_words(str(words), {"SCAN_PUBLIC_WORDS": "other, ,"})
    assert loaded == ["other", "Secret Name"]
    assert scan_public.scan_text("a.md", "by secret name", loaded) == ["a.md:1: listed word"]


def test_the_command_line_reports_and_exits(capsys):
    assert scan_public.main([]) == 0
    assert "OK" in capsys.readouterr().out


def test_the_script_runs_on_its_own():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "scan_public.py")], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


def _user_facing_texts() -> list[tuple[str, str]]:
    manifest = json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))
    texts = [("manifest Name", manifest["Name"]), ("manifest Description", manifest["Description"])]
    texts += [(f"manifest {a['UUID']}", a["Name"] + " " + a["Tooltip"]) for a in manifest["Actions"]]
    texts += [("property inspector", (PLUGIN / "propertyInspector" / "index.html").read_text(encoding="utf-8"))]
    readme = ROOT / "README.md"
    if readme.exists():
        texts.append(("README.md", readme.read_text(encoding="utf-8")))
    return texts


def test_the_service_is_written_d_party_where_people_read_it():
    for where, text in _user_facing_texts():
        assert not WRONG_NAMES.search(text), where
    assert "d-party" in json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))["Name"]
