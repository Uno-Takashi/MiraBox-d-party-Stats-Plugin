"""Scan the tracked files of this public repository for personal data before a push (constitution, principle III).

Finds paths from a developer's machine (home folders on Linux and macOS, Windows user folders, WSL mounts of them)
and e-mail addresses other than no-reply ones. Extra words to look for (a name, a private address) can be given
without committing them: `--words-file <file>` (one word per line) or the environment variable SCAN_PUBLIC_WORDS
(comma-separated). Exit code 0 when nothing is found, 1 otherwise.

    uv run --frozen python scripts/scan_public.py [--words-file FILE]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Placeholder user names ("someone", "<user>"), the Dev Container's "vscode" and CI runners' accounts are not personal.
_NOT_PERSONAL = r"(?!(?:runner|runneradmin|vscode|someone|user|you|Shared|Public)\b|<)"
PATTERNS = {
    "home folder": re.compile(r"/home/" + _NOT_PERSONAL + r"[A-Za-z0-9_.-]+/"),
    "macOS user folder": re.compile(r"/Users/" + _NOT_PERSONAL + r"[A-Za-z0-9_.-]+/"),
    "Windows user folder": re.compile(r"[A-Za-z]:\\+Users\\+" + _NOT_PERSONAL + r"[^\\\s\"'<>]+", re.IGNORECASE),
    "e-mail address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
}
ALLOWED_EMAILS = re.compile(
    r"(^noreply@|^no-reply@|@users\.noreply\.github\.com$|@example\.(?:com|org|net)$)", re.IGNORECASE
)
# Licence texts of bundled software carry their authors' addresses; they are not ours to scan for e-mail.
LICENCE_FILES = re.compile(r"^(THIRD_PARTY_NOTICES\.md|packaging/licenses/.*)$")
BINARY_SUFFIXES = {".png", ".ico", ".icns", ".zip", ".exe", ".pyc"}


def tracked_files(root: Path = ROOT) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return [name for name in out.decode("utf-8").split("\0") if name]


def scan_text(name: str, text: str, words: Iterable[str] = ()) -> list[str]:
    """Findings in one file as "name:line: kind: match"."""
    findings = []
    lowered_words = [w.lower() for w in words if w]
    for number, line in enumerate(text.splitlines(), 1):
        for kind, pattern in PATTERNS.items():
            for match in pattern.finditer(line):
                found = match.group(0)
                if kind == "e-mail address" and (ALLOWED_EMAILS.search(found) or LICENCE_FILES.match(name)):
                    continue
                findings.append(f"{name}:{number}: {kind}: {found}")
        lowered = line.lower()
        findings += [f"{name}:{number}: listed word" for w in lowered_words if w in lowered]
    return findings


def load_words(words_file: str | None, environ: dict[str, str] | None = None) -> list[str]:
    environ = dict(os.environ) if environ is None else environ
    words = [w.strip() for w in environ.get("SCAN_PUBLIC_WORDS", "").split(",") if w.strip()]
    if words_file:
        words += [w.strip() for w in Path(words_file).read_text(encoding="utf-8").splitlines() if w.strip()]
    return words


def scan(root: Path = ROOT, words: Iterable[str] = ()) -> list[str]:
    words = list(words)
    findings = []
    for name in tracked_files(root):
        path = root / name
        if path.suffix.lower() in BINARY_SUFFIXES or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        findings += scan_text(name, text, words)
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan tracked files for personal data before a push.")
    parser.add_argument("--words-file", help="a file of extra words to look for, one per line (not committed)")
    args = parser.parse_args(argv)
    findings = scan(ROOT, load_words(args.words_file))
    for finding in findings:
        print(finding)
    print(f"{len(findings)} finding(s)" if findings else "OK: nothing personal found")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
