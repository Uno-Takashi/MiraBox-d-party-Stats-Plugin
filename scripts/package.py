"""Package the plugin zip into dist/.

    uv run python scripts/package.py plugin [--win dist/d-party-stats.exe] [--mac dist/d-party-stats] \\
        [--require-all] --licenses dist/THIRD_PARTY_LICENSES-windows-x86_64.txt [--licenses ...-macos-arm64.txt]
    add --check-tag vX.Y.Z to fail unless the tag matches the project version

-> com.unotakashi.d-party-stats.sdPlugin.zip: the plugin folder (manifest, property inspector, images) with the
   Windows exe (CodePathWin) and/or the macOS binary (CodePathMac, mode 0755), LICENSE, THIRD_PARTY_NOTICES.md and
   THIRD_PARTY_LICENSES.txt (the full licence texts of what the binaries bundle, written by scripts/licenses.py after
   each build; the zip joins the files of the binaries it carries), ready to unpack into MiraBox Stream Dock's
   plugins folder. Logs, any *.env file and binaries left in the folder by a local test are never packed.
   --require-all (releases) fails unless both binaries and the licence texts of both builds are given.

The project version must agree in pyproject.toml, the manifest and src/dparty_stats/_version.py.
"""

from __future__ import annotations

import argparse
import json
import re
import stat
import sys
import tomllib
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "com.unotakashi.d-party-stats.sdPlugin"
WIN_EXE = "d-party-stats.exe"
MAC_BIN = "d-party-stats"
VERSION_FILE = Path("src") / "dparty_stats" / "_version.py"
LICENSE_FILES = ("LICENSE", "THIRD_PARTY_NOTICES.md")
LICENSES_NAME = "THIRD_PARTY_LICENSES.txt"
# Never packed from the plugin folder: what a local run leaves there (logs, any .env file, a binary
# copied in to try it; the zip gets the binaries given on the command line) and what the operating system drops
# into folders.
SKIPPED_DIRS = frozenset({"logs", "__pycache__"})
SYSTEM_FILES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})


def versions(root: Path = ROOT) -> dict[str, str]:
    """The version each file states; raises SystemExit when one of them is missing."""
    files = {
        "pyproject.toml": root / "pyproject.toml",
        "manifest.json": root / PLUGIN / "manifest.json",
        "_version.py": root / VERSION_FILE,
    }
    for name, path in files.items():
        if not path.is_file():
            raise SystemExit(f"{path} not found: {name} carries the version")
    project = tomllib.loads(files["pyproject.toml"].read_text(encoding="utf-8"))["project"]["version"]
    manifest = json.loads(files["manifest.json"].read_text(encoding="utf-8")).get("Version", "?")
    match = re.search(
        r'^(?:__version__|VERSION)\s*=\s*"([^"]+)"', files["_version.py"].read_text(encoding="utf-8"), re.M
    )
    return {"pyproject.toml": project, "manifest.json": manifest, "_version.py": match.group(1) if match else "?"}


def check_version(tag: str | None, root: Path = ROOT) -> str:
    """The project version; raises SystemExit when the files disagree or the tag does not match."""
    found = versions(root)
    if len(set(found.values())) != 1:
        raise SystemExit(f"version mismatch: {found}")
    version = found["pyproject.toml"]
    if tag and tag.removeprefix("v") != version:
        raise SystemExit(f"tag {tag} does not match version {version}")
    return version


def joined_licenses(files: list[Path]) -> bytes:
    """The THIRD_PARTY_LICENSES.txt of an archive: the files scripts/licenses.py wrote for its binaries, joined."""
    if not files:
        raise SystemExit("give --licenses: the full licence texts of the bundled software (scripts/licenses.py)")
    for f in files:
        if not f.is_file():
            raise SystemExit(f"{f} not found: run scripts/licenses.py after the build")
    return b"\n\n".join(f.read_bytes().rstrip() for f in files) + b"\n"


def packed(relative: PurePosixPath) -> bool:
    """Whether a file of the plugin folder goes into the zip."""
    if SKIPPED_DIRS.intersection(relative.parts[:-1]):
        return False
    name = relative.name
    if name.lower().endswith(".env") or name.lower().startswith(".env"):
        return False  # environment files never leave the machine they were made on
    if name in SYSTEM_FILES:
        return False
    return not (len(relative.parts) == 1 and name in (WIN_EXE, MAC_BIN))


def plugin_files(root: Path = ROOT) -> list[tuple[Path, str]]:
    """(file, name in the zip) of the plugin folder, sorted, without what `packed` refuses."""
    folder = root / PLUGIN
    if not (folder / "manifest.json").is_file():
        raise SystemExit(f"{folder / 'manifest.json'} not found")
    found = []
    for path in sorted(folder.rglob("*")):
        relative = PurePosixPath(path.relative_to(folder).as_posix())
        if path.is_file() and packed(relative):
            found.append((path, f"{PLUGIN}/{relative}"))
    return found


def add(z: zipfile.ZipFile, name: str, data: bytes, mode: int) -> None:
    info = zipfile.ZipInfo(name)
    info.external_attr = (stat.S_IFREG | mode) << 16  # writestr with a bare name would make it 0600
    info.create_system = 3  # Unix: unzip tools on macOS honour the mode only then (also when built on Windows)
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, data)


def package_plugin(
    win: Path | None, mac: Path | None, out: Path, require_all: bool, licenses: list[Path], root: Path = ROOT
) -> Path:
    binaries = {WIN_EXE: win, MAC_BIN: mac}
    for path in binaries.values():
        if path is not None and not path.is_file():
            raise SystemExit(f"{path} not found: build it first (uv run pyinstaller --noconfirm main.spec)")
    if require_all and not all(binaries.values()):
        raise SystemExit("a release needs both the Windows exe (--win) and the macOS binary (--mac)")
    if not any(binaries.values()):
        raise SystemExit("give --win and/or --mac")
    texts = joined_licenses(licenses)
    if require_all:
        for system in ("windows", "macos"):
            if f" binary for {system}-".encode() not in texts:  # the first line scripts/licenses.py writes
                raise SystemExit(f"a release zip needs the licence texts of the {system} build too (--licenses)")
    files = plugin_files(root)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path, name in files:
            add(z, name, path.read_bytes(), 0o644)
        for name in LICENSE_FILES:  # the binaries bundle third-party code: its licences travel with them
            add(z, f"{PLUGIN}/{name}", (root / name).read_bytes(), 0o644)
        add(z, f"{PLUGIN}/{LICENSES_NAME}", texts, 0o644)
        for name, path in binaries.items():
            if path is not None:
                add(z, f"{PLUGIN}/{name}", path.read_bytes(), 0o755)  # the macOS binary stays executable
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)
    plugin = sub.add_parser("plugin", help="the MiraBox Stream Dock plugin zip")
    plugin.add_argument("--win", type=Path, help=f"the Windows {WIN_EXE}")
    plugin.add_argument("--mac", type=Path, help=f"the macOS {MAC_BIN}")
    plugin.add_argument("--require-all", action="store_true", help="fail unless both binaries are given")
    plugin.add_argument("--out", type=Path, default=ROOT / "dist" / f"{PLUGIN}.zip")
    plugin.add_argument("--check-tag", help="a release tag such as v0.1.0")
    plugin.add_argument(
        "--licenses", type=Path, action="append", default=[], help="a file scripts/licenses.py wrote (repeatable)"
    )
    args = ap.parse_args(argv)
    version = check_version(args.check_tag, ROOT)
    out = package_plugin(args.win, args.mac, args.out, args.require_all, args.licenses, ROOT)
    print(f"wrote {out} ({out.stat().st_size // 1024} KiB), version {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
