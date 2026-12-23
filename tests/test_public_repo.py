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
        f"cd /home/{NAME}",
        f"`/home/{NAME}`",
        f"open /Users/{NAME}",
        f"C:/Users/{NAME}/AppData",
        "/home/" + f"user.{NAME}/x",
        "/home/" + f"you-{NAME}/x",
        "\\\\wsl.localhost\\Ubuntu\\home\\" + NAME + "\\project",
        "\\\\wsl$\\Ubuntu\\home\\" + NAME,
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
        "/home/{NAME}/ and C:\\Users\\%USERNAME%\\ and /Users/$USER/",
        "/home/vscode/.cache and /home/runner/work",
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


def test_utf16_files_are_read_and_unreadable_files_reported(tmp_path, monkeypatch):
    assert scan_public.decode(("/home/" + NAME + "/x").encode("utf-16")) == "/home/" + NAME + "/x"
    assert scan_public.decode(b"\xef\xbb\xbfplain") == "plain"
    assert scan_public.decode(b"\xff\xfe\x00\xd8") is None  # a broken UTF-16 file
    assert scan_public.decode(b"\x81\x82\x83") is None
    (tmp_path / "list.txt").write_bytes(("tool " + "/home/" + NAME + "/bin").encode("utf-16"))
    (tmp_path / "blob.dat").write_bytes(b"\x81\x82")
    monkeypatch.setattr(scan_public, "tracked_files", lambda root: ["list.txt", "blob.dat", "gone.txt"])
    findings = scan_public.scan(tmp_path)
    assert any(f.startswith("list.txt:1: home folder") for f in findings)
    assert "blob.dat: not UTF-8 or UTF-16 text: check it by hand" in findings


def test_commits_are_checked_authors_messages_and_added_lines(monkeypatch):
    outputs = {
        "%h%x00%an": "\0".join(["abc1234", "Someone", NAME + "@mail.test", "GitHub", "noreply@github.com"]) + "\n",
        "%h%x00%B": "abc1234\0fix: see /home/" + NAME + "/notes\n\x1edef5678\0docs: fine\n\x1e",
        "%x00%h": "\n".join([
            "\0abc1234", "diff --git a/a.md b/a.md", "--- a/a.md", "+++ b/a.md", "@@ -1 +1,3 @@",
            "+C:\\Users\\" + NAME + "\\x", "-removed /home/" + NAME + "/old", "+fine line",
            "+++ a content line that starts with two plus signs", "+then /Users/" + NAME + "/x",
            "diff --git a/b.md b/b.md", "+++ b/gr\u00fc\u00dfe.md", "@@ -0,0 +1 @@", "+see /home/" + NAME + "/y",
            "\0def5678", "diff --git a/gone b/gone", "+++ /dev/null", "@@ -1 +0,0 @@", "+ignored",
            "diff --git a/THIRD_PARTY_NOTICES.md b/THIRD_PARTY_NOTICES.md", "+++ b/THIRD_PARTY_NOTICES.md",
            "@@ -0,0 +1 @@",
            "+author" + "@mail.test",
        ]),
    }  # fmt: skip

    class Done:
        def __init__(self, stdout):
            self.stdout = stdout

    def run(args, **kwargs):
        return Done(next(v for k, v in outputs.items() if any(k in a for a in args)))

    monkeypatch.setattr(scan_public.subprocess, "run", run)
    findings = scan_public.scan_commits("origin/main..HEAD", words=["someone"])
    assert findings == sorted([
        "commit abc1234: e-mail address: " + NAME + "@mail.test",
        "commit abc1234: listed word",
        "commit abc1234 message: home folder: /home/" + NAME,
        "commit abc1234 a.md: Windows user folder: C:\\Users\\" + NAME,
        "commit abc1234 a.md: macOS user folder: /Users/" + NAME,
        "commit abc1234 gr\u00fc\u00dfe.md: home folder: /home/" + NAME,
    ])  # fmt: skip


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
