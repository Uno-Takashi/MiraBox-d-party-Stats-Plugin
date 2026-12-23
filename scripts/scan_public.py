"""Scan the tracked files of this public repository for personal data before a push (constitution, principle III).

Finds paths from a developer's machine (home folders on Linux and macOS, Windows user folders, WSL paths in both
directions) and e-mail addresses other than no-reply ones; files that are neither UTF-8 nor UTF-16 text are reported
for a check by hand. `--commits origin/main..HEAD` also checks what the commits about to be pushed would publish:
their authors and committers, their messages and every line they add. Lists of installed software are not recognised
automatically: look at new files before a push.

Extra words to look for (a name, a private address) can be given without committing them: `--words-file <file>`
(one word per line) or the environment variable SCAN_PUBLIC_WORDS (comma-separated). Exit code 0 when nothing is
found, 1 otherwise.

    uv run --frozen python scripts/scan_public.py [--words-file FILE] [--commits origin/main..HEAD]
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
NOT_PERSONAL = frozenset({"runner", "runneradmin", "vscode", "someone", "user", "you", "shared", "public", "default"})
PLACEHOLDER_STARTS = ("{", "$", "%", "*")  # {NAME}, $USER, %USERNAME%, a glob
_NAME = r"(?P<name>[^/\\\s\"'`<>()\[\],;:]+)"
_END = r"(?=[/\\\s\"'`<>()\[\],;:]|$)"
FOLDERS = {
    "home folder": re.compile(r"/home/" + _NAME + _END),
    "macOS user folder": re.compile(r"/Users/" + _NAME + _END),
    "Windows user folder": re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+" + _NAME + _END, re.IGNORECASE),
    "WSL path": re.compile(r"\\\\wsl(?:\.localhost|\$)\\[^\\\s]+\\home\\" + _NAME + _END, re.IGNORECASE),
}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
ALLOWED_EMAILS = re.compile(
    # no-reply addresses, documentation domains, and placeholder local parts such as a URL's "user@" in a test
    r"(^noreply@|^no-reply@|@users\.noreply\.github\.com$|@example\.(?:com|org|net)$|^(?:user|someone|name|you)@)",
    re.IGNORECASE,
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
        for kind, pattern in FOLDERS.items():
            for match in pattern.finditer(line):
                person = match.group("name")
                if person.lower() not in NOT_PERSONAL and not person.startswith(PLACEHOLDER_STARTS):
                    findings.append(f"{name}:{number}: {kind}: {match.group(0)}")
        for match in EMAIL.finditer(line):
            if not (ALLOWED_EMAILS.search(match.group(0)) or LICENCE_FILES.match(name)):
                findings.append(f"{name}:{number}: e-mail address: {match.group(0)}")
        lowered = line.lower()
        findings += [f"{name}:{number}: listed word" for w in lowered_words if w in lowered]
    return findings


def decode(data: bytes) -> str | None:
    """The text of a file: UTF-8, or UTF-16 with a byte-order mark (what Windows PowerShell writes); else None."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def _git(root: Path, *args: str) -> str:
    command = ["git", "-c", "core.quotePath=false", *args]  # file names as they are, not quoted octal escapes
    done = subprocess.run(command, cwd=root, capture_output=True, check=True)
    return done.stdout.decode("utf-8", errors="replace")  # git writes UTF-8 whatever the system's code page


_ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "a": "\a", "b": "\b", "f": "\f", "r": "\r", "v": "\v"}


def unquote(name: str) -> str:
    """A file name as git prints it in a diff header: as is, or C-quoted ("b/q\\"uote.md", octal escapes)."""
    if not (len(name) >= 2 and name[0] == name[-1] == '"'):
        return name
    raw, out, i = name[1:-1], bytearray(), 0
    while i < len(raw):
        if raw[i] == "\\" and i + 1 < len(raw):
            if raw[i + 1 : i + 4].isdigit() and len(raw[i + 1 : i + 4]) == 3:
                out.append(int(raw[i + 1 : i + 4], 8))
                i += 4
                continue
            out += _ESCAPES.get(raw[i + 1], raw[i + 1]).encode()
            i += 2
            continue
        out += raw[i].encode()
        i += 1
    return out.decode("utf-8", errors="replace")


def scan_commits(revisions: str, root: Path = ROOT, words: Iterable[str] = ()) -> list[str]:
    """What the commits in `revisions` (for example origin/main..HEAD) would publish: their authors and committers,
    their messages and every line they add (also lines a later commit removes again)."""
    words = list(words)
    lowered_words = [w.lower() for w in words if w]
    findings = []
    for line in _git(root, "log", "--format=%h%x00%an%x00%ae%x00%cn%x00%ce", revisions).splitlines():
        commit, *people = line.split("\0")
        for value in people:
            if EMAIL.fullmatch(value) and not ALLOWED_EMAILS.search(value):
                findings.append(f"commit {commit}: e-mail address: {value}")
            findings += [f"commit {commit}: listed word" for w in lowered_words if w in value.lower()]
    for record in _git(root, "log", "--format=%h%x00%B%x1e", revisions).split("\x1e"):
        commit, _, message = record.strip("\n").partition("\0")
        if commit:
            findings += [f"commit {commit} message:" + f.split(":", 2)[2] for f in scan_text("message", message, words)]
    commit = path = ""
    in_header = False  # between "diff --git" and the first "@@": "+++ b/<path>" names the file
    log = _git(
        root, "log", "-p", "--no-color", "--diff-merges=first-parent", "--src-prefix=a/", "--dst-prefix=b/",
        "--format=%x00%h", revisions,
    )  # fmt: skip
    for line in log.split("\n"):  # not splitlines(): a form feed or U+2028 inside an added line must stay in it
        line = line.removesuffix("\r")
        if line.startswith("\0"):
            commit, path, in_header = line[1:], "", False
        elif line.startswith("diff --git "):
            path, in_header = "", True
        elif in_header and line.startswith("+++ "):
            name = unquote(line[4:].rstrip("\t"))  # git ends a name that holds a space with a tab
            if name == "/dev/null":
                path = ""
            elif name.startswith("b/"):
                path = name[2:]
            else:
                path = "<unreadable file name>"
                findings.append(f"commit {commit}: a file name the scan cannot read ({line[4:]}): check it by hand")
        elif line.startswith("@@"):
            in_header = False
        elif not in_header and line.startswith("+") and path:
            findings += [f"commit {commit} {path}:" + f.split(":", 2)[2] for f in scan_text(path, line[1:], words)]
    return sorted(set(findings))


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
        text = decode(path.read_bytes())
        if text is None:
            findings.append(f"{name}: not UTF-8 or UTF-16 text: check it by hand")
            continue
        findings += scan_text(name, text, words)
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan tracked files for personal data before a push.")
    parser.add_argument("--words-file", help="a file of extra words to look for, one per line (not committed)")
    parser.add_argument(
        "--commits",
        metavar="REVISIONS",
        help="also check these commits' authors, messages and added lines (origin/main..HEAD)",
    )
    args = parser.parse_args(argv)
    words = load_words(args.words_file)
    findings = scan(ROOT, words)
    if args.commits:
        findings += scan_commits(args.commits, ROOT, words)
    for finding in findings:
        print(finding)
    print(f"{len(findings)} finding(s)" if findings else "OK: nothing personal found")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
