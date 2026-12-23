"""Write THIRD_PARTY_LICENSES-<platform>.txt: the full licence texts of everything a PyInstaller build bundles.

    uv run --frozen python scripts/licenses.py --platform windows-x86_64 --build build/main \\
        --out dist/THIRD_PARTY_LICENSES-windows-x86_64.txt

Run it after PyInstaller, on the system the binary is for, with the environment that built it (`uv run --frozen`):
the versions and licence files come from that environment. What the binary contains comes from PyInstaller's tables
of contents (`PYZ-00.toc` and `PKG-00.toc` in the build folder, `build/<name of the .spec file>`), and every entry is
traced to where it came from:

- an installed distribution (by its RECORD; a Python module also by the package folder it sits in, when exactly one
  distribution claims that folder): the licence files in its metadata (`License-File`, else the licence-like files
  in its `*.dist-info`, else the texts EXTRA_TEXTS names). A native library a wheel vendors (auditwheel / delvewheel
  `*.libs`, delocate `.dylibs`) counts only for the distributions in VENDORED_COVERED, whose licence file covers it;
- the Python installation: Python's LICENSE.txt, CPython's licences for the software it incorporates
  (packaging/licenses/cpython-incorporated.txt: OpenSSL, expat, libffi, zlib, libmpdec and more), and the libraries
  Python builds link in that CPython does not list (LINKED: bzip2, XZ, SQLite, HACL*, libuuid, ncurses, libedit). A
  standard module that links code no text here covers (Tcl/Tk, GNU readline, gdbm) fails;
- the Visual C++ run-time on Windows (`vcruntime140*.dll`): the terms in packaging/licenses/msvc-runtime.txt, with
  the file version read from the DLL. The Universal C run-time (`api-ms-win-*.dll`, `ucrtbase.dll`) ships with
  Windows 10 and later and fails here: main.spec leaves it out;
- this project (the Python files directly in its root, and the OWN folders) and PyInstaller's build products:
  skipped, since the project's own LICENSE covers them.

The PyInstaller bootloader is always listed (the installed PyInstaller's COPYING.txt). A namespace package (listed
with the source `-`) bundles no file and is skipped. When anything bundled has no licence text the script names
every such entry, writes nothing and exits 1: that is the moment to check the new component's licence, add its text,
or exclude it in main.spec. packaging/licenses holds only the texts the build environment does not ship (uv's
Python builds carry none for the libraries linked into them); tests/test_licenses.py checks that each one is used.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib
import os
import platform
import re
import sys
import sysconfig
import tomllib
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXTS = ROOT / "packaging" / "licenses"

# --- adapt to the project ----------------------------------------------------------------------------------------

# The project's own code and data, relative to the project root, besides the Python files directly in the root
# (main.py and the template's modules). Add a folder of the project's own files that main.spec bundles; never a
# third-party file (give that its own text).
OWN: tuple[str, ...] = ("src",)
# Distributions whose licence file also covers the native libraries their wheels vendor (Pillow's lists FreeType,
# libjpeg-turbo, libpng, zlib and the others with their texts). Check the licence file before adding one.
VENDORED_COVERED: frozenset[str] = frozenset({"pillow"})
# Distributions whose installed metadata has no licence file: normalised name -> texts in packaging/licenses (copy
# the upstream text there and start it with "From <project> <version>, <file>:").
EXTRA_TEXTS: dict[str, tuple[str, ...]] = {}

# --- the rest needs no change ------------------------------------------------------------------------------------

TOCS = ("PYZ-00.toc", "PKG-00.toc")
KINDS = frozenset({"PYMODULE", "PYSOURCE", "EXTENSION", "BINARY", "DATA"})  # entries that are bundled files
NOT_FILES = frozenset({"OPTION", "PYZ", "SYMLINK", "DEPENDENCY"})  # entries that bundle no file of their own
LICENCE_FILE = re.compile(r"^(licen[cs]e|copying|notice|authors)", re.IGNORECASE)
RULE = "=" * 100


class MissingLicence(Exception):
    """Something bundled has no licence text (one problem per line)."""


@dataclass
class Component:
    name: str
    version: str
    licence: str
    source: str
    texts: list[tuple[str, str]] = field(default_factory=list)  # (title, full text)
    bundled: set[str] = field(default_factory=set)  # what of it is in the binary


@dataclass(frozen=True, order=True)
class Entry:
    """One file of a table of contents: its name in the binary, where PyInstaller took it from, and its kind."""

    name: str
    source: str
    kind: str


@dataclass(frozen=True)
class Environment:
    """What the build drew from: the build interpreter's installation and the installed distributions."""

    distributions: tuple[metadata.Distribution, ...]
    base_prefix: str
    stdlib: str
    builtins: tuple[str, ...]
    windows: bool
    python_version: str
    readline_libedit: bool = False

    @classmethod
    def current(cls) -> Environment:
        return cls(
            tuple(metadata.distributions()),
            sys.base_prefix,
            sysconfig.get_paths()["stdlib"],
            tuple(sys.builtin_module_names),
            sys.platform == "win32",
            platform.python_version(),
            readline_is_libedit(),
        )


def norm(path: str | Path) -> str:
    return os.path.normcase(os.path.realpath(path))


def within(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def key(dist: metadata.Distribution) -> str:
    """A distribution's normalised name (PEP 503): Pillow -> pillow, jaraco.context -> jaraco-context."""
    return re.sub(r"[-_.]+", "-", dist.metadata["Name"] or "").lower()


def text_of(name: str) -> str:
    path = TEXTS / name
    if not path.is_file():
        raise MissingLicence(f"packaging/licenses/{name} is missing")
    return path.read_text(encoding="utf-8")


# --- what was bundled --------------------------------------------------------------------------------------------


def toc_entries(build_dirs: Iterable[Path]) -> list[Entry]:
    """Every bundled file the PyInstaller tables of contents in `build_dirs` name."""
    found: set[Entry] = set()
    unknown: list[str] = []
    for build in build_dirs:
        for toc in TOCS:
            path = Path(build) / toc
            if not path.is_file():
                raise MissingLicence(f"{path} not found: build the binary with PyInstaller first")
            try:
                stack = [ast.literal_eval(path.read_text(encoding="utf-8"))]
            except (ValueError, SyntaxError) as e:
                raise MissingLicence(f"{path} is not a PyInstaller table of contents ({type(e).__name__})") from e
            while stack:
                item = stack.pop()
                if not isinstance(item, (list, tuple)):
                    continue
                if len(item) == 3 and all(isinstance(x, str) for x in item) and re.fullmatch(r"[A-Z_]+", item[2]):
                    if item[2] in KINDS and item[1]:
                        found.add(Entry(*item))
                    elif item[2] not in KINDS | NOT_FILES:
                        unknown.append(
                            f"{item[0]} ({item[1]}): an entry of kind {item[2]}, which this script does not know"
                        )
                else:
                    stack.extend(item)
    if unknown:
        raise MissingLicence("\n".join(sorted(set(unknown))))
    return sorted(found)


def owners(env: Environment) -> tuple[dict[str, metadata.Distribution], dict[str, dict[str, metadata.Distribution]]]:
    """Every file of every installed distribution by its normalised path, and the package folders each one claims
    (site-packages/<package>) with the distributions that claim them."""
    files: dict[str, metadata.Distribution] = {}
    dirs: dict[str, dict[str, metadata.Distribution]] = {}
    for dist in env.distributions:
        tops = set()
        for f in dist.files or []:
            files[norm(dist.locate_file(f))] = dist
            parts = Path(str(f)).parts
            if len(parts) > 1 and parts[0] != ".." and not parts[0].endswith((".dist-info", ".data")):
                tops.add(parts[0])
        for top in tops:
            dirs.setdefault(norm(dist.locate_file(top)), {})[key(dist)] = dist
    return files, dirs


def owner_of(
    path: str,
    kind: str,
    files: dict[str, metadata.Distribution],
    dirs: dict[str, dict[str, metadata.Distribution]],
) -> metadata.Distribution | None:
    """The distribution a bundled file belongs to: by RECORD; else, for a Python module only, by the package folder it
    is in when exactly one distribution claims that folder (a module a package writes into its own folder at run time
    is not in its RECORD). A native library outside every RECORD never belongs to a distribution."""
    if path in files:
        return files[path]
    if kind not in ("PYMODULE", "PYSOURCE"):
        return None
    parent = os.path.dirname(path)
    while parent and parent != os.path.dirname(parent):
        if parent in dirs:
            claimants = list(dirs[parent].values())
            return claimants[0] if len(claimants) == 1 else None
        parent = os.path.dirname(parent)
    return None


def is_vendored(path: str) -> bool:
    """A native library a wheel carries next to its package (auditwheel / delvewheel `*.libs`, delocate `.dylibs`)."""
    folder = os.path.basename(os.path.dirname(path))
    return folder.endswith(".libs") or folder == ".dylibs"


def is_own(path: str, kind: str, root: Path, build_dirs: Iterable[Path]) -> bool:
    """A file of this project (a Python file directly in its root, or anything in OWN), or a PyInstaller product."""
    if kind in ("PYMODULE", "PYSOURCE") and os.path.dirname(path) == norm(root):
        return True
    return any(within(path, norm(root / o)) for o in OWN) or any(within(path, norm(b)) for b in build_dirs)


# --- distributions -----------------------------------------------------------------------------------------------


def licence_texts(dist: metadata.Distribution) -> list[tuple[str, str]]:
    """The licence files of an installed distribution: License-File, else the licence-like files of its metadata,
    else the texts EXTRA_TEXTS names for it."""
    texts = []
    for name in dist.metadata.get_all("License-File") or []:
        for candidate in (f"licenses/{name}", name):
            text = dist.read_text(candidate)
            if text:
                texts.append((name, text))
                break
    if not texts:
        for f in dist.files or []:
            parts = Path(str(f)).parts
            if len(parts) > 1 and parts[0].endswith(".dist-info") and LICENCE_FILE.match(parts[-1]):
                text = dist.read_text("/".join(parts[1:]))
                if text:
                    texts.append((parts[-1], text))
    if not texts:
        texts = [(name, text_of(name)) for name in EXTRA_TEXTS.get(key(dist), ())]
    return texts


def licence_summary(dist: metadata.Distribution) -> str:
    md = dist.metadata
    summary = md.get("License-Expression") or next(iter((md.get("License") or "").strip().splitlines()), "")
    classifiers = [c.split(" :: ")[-1] for c in md.get_all("Classifier") or [] if c.startswith("License ::")]
    summary = summary or ", ".join(classifiers) or "see the texts below"
    return summary if len(summary) <= 120 else summary[:117].rsplit(" ", 1)[0] + "..."


def distribution_component(dist: metadata.Distribution) -> Component:
    name = dist.metadata["Name"]
    texts = licence_texts(dist)
    if not texts:
        raise MissingLicence(
            f"the bundled distribution {name} {dist.version} has no licence file: put its upstream text in "
            "packaging/licenses and name it in EXTRA_TEXTS, or leave the distribution out of the build"
        )
    wheel = [line.split(": ", 1)[1] for line in (dist.read_text("WHEEL") or "").splitlines() if line.startswith("Tag:")]
    source = f"https://pypi.org/project/{name}/{dist.version}/" + (f" (wheel {', '.join(wheel)})" if wheel else "")
    return Component(name, dist.version, licence_summary(dist), source, texts)


# --- Python ------------------------------------------------------------------------------------------------------


def python_licence(env: Environment) -> tuple[str, str]:
    for path in (Path(env.stdlib) / "LICENSE.txt", Path(env.base_prefix) / "LICENSE.txt"):
        if path.is_file():
            return "LICENSE.txt of the Python installation", path.read_text(encoding="utf-8")
    raise MissingLicence(f"the build interpreter has no LICENSE.txt (looked in {env.stdlib} and {env.base_prefix})")


def _attr(module: str, name: str) -> Callable[[], str]:
    def read() -> str:
        value = getattr(importlib.import_module(module), name)
        return ".".join(str(v) for v in value[:3]) if isinstance(value, tuple) else str(value)

    return read


def incorporated_versions() -> list[str]:
    """The versions of the libraries CPython incorporates, as this interpreter reports them."""
    found = []
    for label, module, attr in (
        ("OpenSSL", "ssl", "OPENSSL_VERSION"),
        ("zlib", "zlib", "ZLIB_RUNTIME_VERSION"),
        ("expat", "pyexpat", "EXPAT_VERSION"),
        ("libmpdec", "_decimal", "__libmpdec_version__"),
    ):
        try:
            found.append(f"{label}: {_attr(module, attr)()}")
        except (ImportError, AttributeError):
            continue
    return found


@dataclass(frozen=True)
class Linked:
    """A library a Python build links in that CPython's own licence list does not cover."""

    name: str
    modules: tuple[str, ...]  # present when one of these modules is built in or bundled as an extension
    licence: str
    texts: tuple[str, ...]
    source: str
    version: Callable[[], str] | None = None
    posix_only: bool = False  # on Windows the module uses a system library instead


LINKED = (
    Linked("bzip2", ("_bz2",), "bzip2-1.0.6", ("bzip2.txt",), "https://sourceware.org/bzip2/"),
    Linked("XZ Utils (liblzma)", ("_lzma",), "0BSD", ("xz.txt",), "https://tukaani.org/xz/"),
    Linked(
        "SQLite",
        ("_sqlite3",),
        "blessing (public domain)",
        ("sqlite.txt",),
        "https://sqlite.org/",
        _attr("sqlite3", "sqlite_version"),
    ),
    Linked(
        "HACL*", ("_md5", "_sha1", "_sha2", "_sha3"), "MIT", ("hacl.txt",), "https://github.com/hacl-star/hacl-star"
    ),
    Linked(
        "libuuid (util-linux)",
        ("_uuid",),
        "BSD-3-Clause",
        ("libuuid.txt",),
        "https://github.com/util-linux/util-linux",
        posix_only=True,
    ),
    Linked(
        "ncurses",
        ("_curses", "_curses_panel"),
        "X11-style (MIT)",
        ("ncurses.txt",),
        "https://invisible-island.net/ncurses/",
        _attr("_curses", "ncurses_version"),
    ),
    Linked(
        "libedit",
        ("readline",),
        "BSD-3-Clause",
        ("libedit.txt",),
        "https://thrysoee.dk/editline/",
        _attr("readline", "_READLINE_LIBRARY_VERSION"),
    ),
)


def python_components(env: Environment, extensions: set[str]) -> list[Component]:
    version = env.python_version
    python = Component(
        "Python",
        version,
        "PSF-2.0 (and the licences of the software it incorporates)",
        f"https://www.python.org/downloads/release/python-{version.replace('.', '')}/",
        [python_licence(env), ("Software incorporated in CPython", text_of("cpython-incorporated.txt"))],
        {f"incorporated, as built: {v}" for v in incorporated_versions()},
    )
    components = [python]
    for item in LINKED:
        present = [m for m in item.modules if m in env.builtins or m in extensions]
        if not present or (item.posix_only and env.windows):
            continue
        try:
            found = item.version() if item.version else ""
        except (ImportError, AttributeError):
            found = ""
        built = f"as built into Python {version}"
        if found and not re.search(r"\d", found):  # "EditLine wrapper": a name, not a version
            found = f"{built} ({found})"
        components.append(
            Component(
                item.name,
                found or built,
                item.licence,
                item.source,
                [(t, text_of(t)) for t in item.texts],
                {f"linked into Python ({', '.join(present)})"},
            )
        )
    return components


def readline_is_libedit() -> bool:
    """Whether this interpreter's readline module is built on libedit (BSD), not GNU readline (GPL)."""
    try:
        return "editline" in importlib.import_module("readline")._READLINE_LIBRARY_VERSION.lower()
    except (ImportError, AttributeError):
        return False


# Standard extension modules that link code none of the texts here covers, or that are not part of a release build.
DENIED_EXTENSIONS = frozenset(
    {"_tkinter", "_dbm", "_gdbm", "_crypt", "nis", "_ctypes_test", "_xxtestfuzz", "xxsubtype", "xxlimited"}
)
# Libraries of the Python installation, by file name, and the LINKED module whose text they need ("" for the
# interpreter itself and CPython's incorporated software: OpenSSL, libffi, expat, zlib, libmpdec).
_SO = r"(\.\d+)*\.(dylib|so(\.[\d.]+)?)"
PYTHON_LIBRARIES = tuple(
    (re.compile(pattern), module)
    for pattern, module in (
        (r"python3\d*\.dll", ""),
        (r"Python", ""),  # the python.org framework build's library (Python.framework/Versions/3.x/Python)
        (r"libpython3(\.\d+)?\.(so(\.[\d.]+)?|dylib)", ""),
        (r"(?i:lib(crypto|ssl)-3[\w-]*\.dll)", ""),
        (r"lib(crypto|ssl)\.(3\.dylib|so\.3)", ""),
        (r"(?i:libffi-\d+\.dll)|libffi" + _SO, ""),
        (r"libexpat" + _SO, ""),
        (r"libz" + _SO, ""),
        (r"libmpdec" + _SO, ""),
        (r"(?i:sqlite3\.dll)|libsqlite3" + _SO, "_sqlite3"),
        (r"liblzma" + _SO, "_lzma"),
        (r"libbz2" + _SO, "_bz2"),
        (r"lib(ncurses|panel|form|menu)w?" + _SO, "_curses"),
        (r"libedit" + _SO, "readline"),
        (r"libuuid" + _SO, "_uuid"),
    )
)
# The framework build's bundle description (case-insensitive: Windows folds the case of paths).
INFO_PLIST = re.compile(r"(^|[\\/])Resources[\\/]Info\.plist$", re.IGNORECASE)


def python_part(file: str, kind: str, path: str, env: Environment) -> tuple[str | None, str | None]:
    """(why a file of the Python installation is not covered by the texts here, or None; the LINKED module it needs)."""
    if kind in ("PYMODULE", "PYSOURCE"):
        return None, None
    stdlib = norm(env.stdlib)
    if kind == "DATA":
        if within(path, stdlib) and not re.search(r"(^|[\\/])(tcl|tk|tkinter|idlelib)", path[len(stdlib) :]):
            return None, None
        if INFO_PLIST.search(path):
            return None, None
        return "a data file of the Python installation that no text here covers (exclude it from the build)", None
    if kind == "EXTENSION":
        module = file.split(".")[0]
        if module in DENIED_EXTENSIONS or module.startswith(("_test", "xxlimited")):
            return (
                f"Python's {module} extension links code no licence text here covers (exclude it from the build)",
                None,
            )
        if module not in sys.stdlib_module_names:
            return f"{module} is not a standard extension module of Python (exclude it from the build)", None
        if module == "readline" and not env.readline_libedit:
            return "Python's readline extension is built on GNU readline (GPL): exclude it from the build", None
        return None, module
    for pattern, module in PYTHON_LIBRARIES:
        if pattern.fullmatch(file):
            return None, module or None
    return "a library of the Python installation that no text here covers (exclude it from the build)", None


# --- the Visual C++ run-time -------------------------------------------------------------------------------------

VC_RUNTIME = re.compile(r"vcruntime140(_\d+)?\.dll", re.IGNORECASE)
# The Universal C run-time ships with Windows 10 and later: main.spec leaves its forwarders out of the binary.
UCRT = re.compile(r"(api-ms-win-.*|ucrtbase)\.dll", re.IGNORECASE)


def pe_version(path: Path) -> str:
    """The file version of a Windows PE file (its VS_FIXEDFILEINFO), or ""."""
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    at = data.find(b"\xbd\x04\xef\xfe")
    if at < 0 or len(data) < at + 16:
        return ""
    ms, ls = int.from_bytes(data[at + 8 : at + 12], "little"), int.from_bytes(data[at + 12 : at + 16], "little")
    return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"


def vc_runtime_component(path: Path) -> Component:
    return Component(
        "Microsoft Visual C++ run-time",
        pe_version(path) or "not recorded in the library",
        "Microsoft Distributable Code (Visual C++ Redistributable)",
        "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist",
        [("msvc-runtime.txt", text_of("msvc-runtime.txt"))],
    )


# --- putting it together -----------------------------------------------------------------------------------------


def collect(build_dirs: Iterable[Path], env: Environment | None = None, root: Path | None = None) -> list[Component]:
    """Every component the builds bundle. Raises MissingLicence naming everything that has no licence text."""
    build_dirs = list(build_dirs)
    env = Environment.current() if env is None else env
    root = ROOT if root is None else root
    files, dirs = owners(env)
    base = norm(env.base_prefix)
    by_dist: dict[str, Component] = {}
    vc_runtime: Component | None = None
    extensions: set[str] = set()
    missing: list[str] = []
    for entry in toc_entries(build_dirs):
        if entry.kind == "PYMODULE" and entry.source == "-":
            continue  # a namespace package (no __init__.py): no file is bundled; its modules are traced one by one
        path = norm(entry.source)
        file = entry.name.replace("\\", "/").rsplit("/", 1)[-1]
        dist = owner_of(path, entry.kind, files, dirs)
        if UCRT.fullmatch(file):
            missing.append(
                f"{entry.source}: the Universal C run-time ships with Windows 10 and later; leave it out of the build "
                "(main.spec drops api-ms-win-*.dll and ucrtbase.dll)"
            )
        elif dist is not None and is_vendored(path) and key(dist) not in VENDORED_COVERED:
            missing.append(
                f"{entry.source}: a native library the {dist.metadata['Name']} wheel vendors; add {key(dist)} to "
                "VENDORED_COVERED once you have checked that its licence file covers the library, or exclude it"
            )
        elif dist is not None:
            try:
                if key(dist) not in by_dist:
                    by_dist[key(dist)] = distribution_component(dist)
                by_dist[key(dist)].bundled.add(entry.name)
            except MissingLicence as e:
                missing.append(str(e))
        elif VC_RUNTIME.fullmatch(file):
            vc_runtime = vc_runtime or vc_runtime_component(Path(entry.source))
            vc_runtime.bundled.add(entry.name)
        elif within(path, base):
            problem, module = python_part(file, entry.kind, path, env)
            if problem:
                missing.append(f"{entry.source}: {problem}")
            elif module:
                extensions.add(module)
        elif not is_own(path, entry.kind, root, build_dirs):
            what = "a native library" if entry.kind in ("BINARY", "EXTENSION") else "a file"
            missing.append(
                f"{entry.name} ({entry.source}): {what} that no installed distribution owns and that no text here "
                "covers (exclude it, or add its text and a rule to scripts/licenses.py)"
            )
    pyinstaller = next((d for d in env.distributions if key(d) == "pyinstaller"), None)
    if pyinstaller is None:
        missing.append("PyInstaller is not installed here: run this script in the environment that built the binary")
    if missing:
        raise MissingLicence("\n".join(dict.fromkeys(missing)))
    bootloader = distribution_component(pyinstaller)
    bootloader.name = "PyInstaller bootloader and run-time"
    run_time = by_dist.pop("pyinstaller", None)
    bootloader.bundled = {"the executable's bootloader"} | (run_time.bundled if run_time else set())
    return (
        python_components(env, extensions)
        + [bootloader]
        + [by_dist[k] for k in sorted(by_dist)]
        + ([vc_runtime] if vc_runtime else [])
    )


def render(components: list[Component], platform_name: str, project: str, version: str) -> str:
    lines = [
        f"Third-party licences of the {project} {version} binary for {platform_name}",
        "",
        "This binary was built with PyInstaller and contains the following software, unmodified. For each: its name,",
        "exact version, licence, where it comes from, what of it is bundled, and the full licence texts. This",
        "project's own licence is LICENSE; THIRD_PARTY_NOTICES.md explains the list. You may rebuild the binary with",
        "other versions of these components from this project's sources (docs/development.md).",
        "",
        "Contents:",
    ]
    lines += [f"  - {c.name} {c.version} ({c.licence})" for c in components]
    seen: dict[str, str] = {}
    for c in components:
        lines += ["", RULE, f"{c.name} {c.version}", f"Licence: {c.licence}", f"Source: {c.source}"]
        if c.bundled:
            shown = sorted(c.bundled)
            lines.append("Bundled: " + ", ".join(shown[:8]) + (f" and {len(shown) - 8} more" if len(shown) > 8 else ""))
        for title, text in c.texts:
            digest = hashlib.sha256(text.strip().encode()).hexdigest()
            lines += ["", f"--- {title} ---", ""]
            if digest in seen:
                lines.append(f"(the same text as given for {seen[digest]} above)")
            else:
                seen[digest] = f"{c.name} ({title})"
                lines.append(text.rstrip())
    return "\n".join(lines) + "\n"


def project_info(root: Path | None = None) -> tuple[str, str]:
    """The project's name (the README's title, else the name in pyproject.toml) and version (pyproject.toml)."""
    root = ROOT if root is None else root
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    readme = root / "README.md"
    first = (readme.read_text(encoding="utf-8").splitlines() or [""])[0] if readme.is_file() else ""
    title = first.removeprefix("# ").strip() if first.startswith("# ") else ""
    return title or project["name"], project["version"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        epilog="Exits 1, writing nothing, when anything bundled has no licence text.",
    )
    ap.add_argument(
        "--build", type=Path, action="append", required=True, help="a PyInstaller build folder (repeatable)"
    )
    ap.add_argument("--platform", required=True, help="the binary's system, for the title: windows-x86_64, macos-arm64")
    ap.add_argument("--out", type=Path, required=True, help="the file to write")
    args = ap.parse_args(argv)
    try:
        components = collect(args.build)
    except MissingLicence as e:
        for line in str(e).splitlines():
            print(f"licences: {line}", file=sys.stderr)
        return 1
    name, version = project_info()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(components, args.platform, name, version), encoding="utf-8")
    print(f"wrote {args.out}: {len(components)} components")
    return 0


if __name__ == "__main__":
    sys.exit(main())
