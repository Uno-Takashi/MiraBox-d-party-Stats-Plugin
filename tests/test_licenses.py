"""scripts/licenses.py against fixture tables of contents: no PyInstaller build and none of the plugin's dependencies.

Each test lays out a fake build machine in a temporary folder (a Python installation, site-packages with fake
distributions, the project with its build folder) and writes PyInstaller's tables of contents in the literal format
PyInstaller writes, naming files there. The tests keep working when the plugin's dependencies change; add one when
you change a rule (OWN, VENDORED_COVERED, EXTRA_TEXTS).
"""

from __future__ import annotations

import importlib.util
import json
import pprint
import re
import sys
from dataclasses import replace
from importlib import metadata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("licenses", ROOT / "scripts" / "licenses.py")
licenses = importlib.util.module_from_spec(spec)
sys.modules["licenses"] = licenses  # dataclasses look their module up
spec.loader.exec_module(licenses)

DATA = Path(__file__).parent / "data"
MIT = "MIT License\n\nCopyright (c) Example\n\nPermission is hereby granted, free of charge, ...\n"
GPL = "GNU GENERAL PUBLIC LICENSE\nVersion 2, June 1991\n\n(with the bootloader exception)\n"
PSF = "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2\n"
SO = ".cpython-312-x86_64-linux-gnu.so"
BOOTLOADER = "PyInstaller bootloader and run-time"


def entry(name: str, path: Path | str, kind: str) -> tuple[str, str, str]:
    return (name, str(path), kind)


def write_tocs(build: Path, pyz=(), pkg=()) -> Path:
    """PYZ-00.toc and PKG-00.toc as PyInstaller writes them (a pretty-printed literal), naming the given entries."""
    build.mkdir(parents=True, exist_ok=True)
    (build / "PYZ-00.toc").write_text(pprint.pformat((str(build / "PYZ-00.pyz"), list(pyz))), encoding="utf-8")
    options = dict.fromkeys(("BINARY", "DATA", "EXECUTABLE", "EXTENSION", "PYMODULE", "PYSOURCE", "SPLASH"), True)
    options |= {"PYZ": False, "SYMLINK": False}
    toc = [("pyi-contents-directory _internal", "", "OPTION"), ("PYZ-00.pyz", str(build / "PYZ-00.pyz"), "PYZ")]
    pkg_toc = (str(build / "Light.pkg"), options, toc + list(pkg), "Light", False, False, False, [], None, None, None)
    (build / "PKG-00.toc").write_text(pprint.pformat(pkg_toc), encoding="utf-8")
    return build


class World:
    """A fake build machine: a Python installation, the project, and site-packages in the project's .venv."""

    def __init__(self, tmp: Path, windows: bool = False, builtins=()):
        self.windows = windows
        self.builtins = tuple(builtins)
        self.base = tmp / "python"
        self.stdlib = self.base / "Lib" if windows else self.base / "lib" / "python3.12"
        self.project = tmp / "project"
        self.site = self.project / ".venv" / "site-packages"
        self.build = self.project / "build" / "main"
        self.stdlib.mkdir(parents=True)
        (self.base if windows else self.stdlib).joinpath("LICENSE.txt").write_text(PSF, encoding="utf-8")
        self.project.mkdir(exist_ok=True)
        (self.project / "pyproject.toml").write_text('[project]\nname = "light"\nversion = "1.2.3"\n', encoding="utf-8")
        for module in ("main.py", "streamdock.py"):
            (self.project / module).write_text("", encoding="utf-8")
        self.install(
            "pyinstaller",
            "6.22.3",
            [
                "PyInstaller/__init__.py",
                "PyInstaller/loader/pyiboot01_bootstrap.py",
                "PyInstaller/hooks/rthooks/pyi_rth_inspect.py",
            ],
            {"COPYING.txt": GPL},
            ["License-Expression: GPL-2.0"],
        )
        self.install(
            "pillow",
            "13.0.0",
            ["PIL/__init__.py", "PIL/Image.py", f"PIL/_imaging{SO}", "pillow.libs/libjpeg-1a2b3c.so.62.4.0"],
            {"LICENSE": "The Python Imaging Library (PIL) is MIT-CMU"},
        )
        self.install(
            "websocket-client",
            "1.9.2",
            ["websocket/__init__.py", "websocket/_core.py"],
            {"LICENSE": "Apache License\nVersion 2.0, January 2004\n"},
            ["License-Expression: Apache-2.0"],
        )

    def install(self, name, version, files=(), licence_files=None, meta=(), dist_info=None, tag="py3-none-any"):
        """A distribution as a wheel installs it: its files, a *.dist-info folder and a RECORD listing everything."""
        info = f"{re.sub(r'[-.]+', '_', name)}-{version}.dist-info"
        licence_files = {"LICENSE": MIT} if licence_files is None else licence_files
        written = {f: "" for f in files}
        lines = ["Metadata-Version: 2.4", f"Name: {name}", f"Version: {version}", *meta]
        written[f"{info}/METADATA"] = "\n".join(lines + [f"License-File: {n}" for n in licence_files]) + "\n"
        written[f"{info}/WHEEL"] = f"Wheel-Version: 1.0\nTag: {tag}\n"
        written |= {f"{info}/licenses/{n}": text for n, text in licence_files.items()}
        written |= {f"{info}/{n}": text for n, text in (dist_info or {}).items()}
        for relative, text in written.items():
            (self.site / relative).parent.mkdir(parents=True, exist_ok=True)
            (self.site / relative).write_text(text, encoding="utf-8")
        record = [f"{relative},," for relative in written] + [f"{info}/RECORD,,"]
        (self.site / info / "RECORD").write_text("\n".join(record) + "\n", encoding="utf-8")

    def env(self, **changes) -> licenses.Environment:
        found = licenses.Environment(
            tuple(metadata.distributions(path=[str(self.site)])),
            str(self.base),
            str(self.stdlib),
            self.builtins,
            self.windows,
            "3.12.16",
            readline_libedit=True,
        )
        return replace(found, **changes)

    def collect(self, build: Path | None = None, **changes) -> dict[str, licenses.Component]:
        return {c.name: c for c in licenses.collect([build or self.build], self.env(**changes), root=self.project)}

    def plugin_build(self, pyz=(), pkg=()) -> Path:
        """What a build of the template bundles: standard modules, the project, two distributions, PyInstaller."""
        site, build = self.site, self.build
        return write_tocs(
            build,
            pyz=[
                entry("json", self.stdlib / "json" / "__init__.py", "PYMODULE"),
                entry("PIL", site / "PIL" / "__init__.py", "PYMODULE"),
                entry("PIL.Image", site / "PIL" / "Image.py", "PYMODULE"),
                entry("websocket", site / "websocket" / "__init__.py", "PYMODULE"),
                entry("websocket._core", site / "websocket" / "_core.py", "PYMODULE"),
                entry("streamdock", self.project / "streamdock.py", "PYMODULE"),
                *pyz,
            ],
            pkg=[
                entry("struct", build / "localpycs" / "struct.pyc", "PYMODULE"),
                entry("pyiboot01_bootstrap", site / "PyInstaller" / "loader" / "pyiboot01_bootstrap.py", "PYSOURCE"),
                entry("pyi_rth_inspect", site / "PyInstaller" / "hooks" / "rthooks" / "pyi_rth_inspect.py", "PYSOURCE"),
                entry("main", self.project / "main.py", "PYSOURCE"),
                entry(f"PIL/_imaging{SO}", site / "PIL" / f"_imaging{SO}", "EXTENSION"),
                entry(
                    "pillow.libs/libjpeg-1a2b3c.so.62.4.0", site / "pillow.libs" / "libjpeg-1a2b3c.so.62.4.0", "BINARY"
                ),
                entry(f"lib-dynload/_lzma{SO}", self.stdlib / "lib-dynload" / f"_lzma{SO}", "EXTENSION"),
                entry("libpython3.12.so.1.0", self.base / "lib" / "libpython3.12.so.1.0", "BINARY"),
                entry("base_library.zip", build / "base_library.zip", "DATA"),
                *pkg,
            ],
        )


def problems(world: World, build: Path | None = None, **changes) -> list[str]:
    with pytest.raises(licenses.MissingLicence) as info:
        world.collect(build, **changes)
    return str(info.value).splitlines()


@pytest.fixture
def world(tmp_path) -> World:
    return World(tmp_path)


# --- a plugin build ------------------------------------------------------------------------------------------------


def test_a_plugin_build_lists_python_the_bootloader_and_each_distribution_with_its_texts(world):
    world.plugin_build()
    found = world.collect()
    assert list(found) == ["Python", "XZ Utils (liblzma)", BOOTLOADER, "pillow", "websocket-client"]
    python = found["Python"]
    assert python.version == "3.12.16" and python.texts[0] == ("LICENSE.txt of the Python installation", PSF)
    assert "OpenSSL" in python.texts[1][1]  # CPython's licences for the software it incorporates
    assert found["XZ Utils (liblzma)"].bundled == {"linked into Python (_lzma)"}
    pillow = found["pillow"]
    assert pillow.version == "13.0.0" and "MIT-CMU" in pillow.texts[0][1]
    assert pillow.bundled == {"PIL", "PIL.Image", f"PIL/_imaging{SO}", "pillow.libs/libjpeg-1a2b3c.so.62.4.0"}
    assert pillow.source == "https://pypi.org/project/pillow/13.0.0/ (wheel py3-none-any)"
    ws = found["websocket-client"]
    assert ws.licence == "Apache-2.0" and ws.bundled == {"websocket", "websocket._core"}
    bootloader = found[BOOTLOADER]
    assert bootloader.version == "6.22.3" and bootloader.texts == [("COPYING.txt", GPL)]
    assert bootloader.bundled == {"the executable's bootloader", "pyiboot01_bootstrap", "pyi_rth_inspect"}


def test_main_writes_the_file_and_names_the_project(world, tmp_path, monkeypatch, capsys):
    world.plugin_build()
    monkeypatch.setattr(licenses, "ROOT", world.project)
    monkeypatch.setattr(licenses.Environment, "current", classmethod(lambda cls: world.env()))
    (world.project / "README.md").write_text("# Light Plugin for MiraBox Stream Dock\n\ntext\n", encoding="utf-8")
    out = tmp_path / "dist" / "THIRD_PARTY_LICENSES-linux-x86_64.txt"
    assert licenses.main(["--build", str(world.build), "--platform", "linux-x86_64", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("Third-party licences of the Light Plugin for MiraBox Stream Dock 1.2.3 binary for linux")
    assert "  - pillow 13.0.0 (see the texts below)" in text and "Apache License" in text and GPL.strip() in text
    assert "wrote" in capsys.readouterr().out


def test_main_names_every_problem_and_writes_nothing(world, tmp_path, monkeypatch, capsys):
    stray = tmp_path / "elsewhere"
    world.plugin_build(
        pkg=[entry("libone.so", stray / "libone.so", "BINARY"), entry("two.dat", stray / "two.dat", "DATA")]
    )
    monkeypatch.setattr(licenses, "ROOT", world.project)
    monkeypatch.setattr(licenses.Environment, "current", classmethod(lambda cls: world.env()))
    out = tmp_path / "out.txt"
    assert licenses.main(["--build", str(world.build), "--platform", "x", "--out", str(out)]) == 1
    err = capsys.readouterr().err.splitlines()
    assert len(err) == 2 and all(line.startswith("licences: ") for line in err)
    assert "a native library that no installed distribution owns" in err[0] and "a file that" in err[1]
    assert not out.exists()


def test_main_has_help(capsys):
    with pytest.raises(SystemExit) as info:
        licenses.main(["--help"])
    assert info.value.code == 0 and "--platform" in capsys.readouterr().out


# --- tables of contents --------------------------------------------------------------------------------------------


def test_a_build_without_tables_of_contents_fails(world, tmp_path):
    assert "not found: build the binary with PyInstaller first" in problems(world, tmp_path / "nothing")[0]
    (tmp_path / "broken").mkdir()
    for toc in licenses.TOCS:
        (tmp_path / "broken" / toc).write_text("('unterminated", encoding="utf-8")
    assert "is not a PyInstaller table of contents" in problems(world, tmp_path / "broken")[0]


def test_an_entry_of_an_unknown_kind_fails(world):
    world.plugin_build(pkg=[entry("eggs.zip", world.site / "eggs.zip", "ZIPFILE"), ("link", "target", "SYMLINK")])
    assert problems(world) == [
        f"eggs.zip ({world.site / 'eggs.zip'}): an entry of kind ZIPFILE, which this script does not know"
    ]


def test_a_namespace_package_bundles_no_file(world):
    """PyInstaller lists a namespace package (no __init__.py) as a module whose source is "-"."""
    world.install("jaraco.context", "6.0.1", ["jaraco/context/__init__.py"])
    world.plugin_build(
        pyz=[
            ("jaraco", "-", "PYMODULE"),
            entry("jaraco.context", world.site / "jaraco/context/__init__.py", "PYMODULE"),
        ]
    )
    assert world.collect()["jaraco.context"].bundled == {"jaraco.context"}


def test_several_build_folders_are_read_together(world):
    world.plugin_build()
    cli = write_tocs(
        world.project / "build" / "cli", pyz=[entry("websocket", world.site / "websocket/__init__.py", "PYMODULE")]
    )
    found = {c.name for c in licenses.collect([world.build, cli], world.env(), root=world.project)}
    assert {"pillow", "websocket-client"} <= found


# --- distributions -------------------------------------------------------------------------------------------------


def test_a_distribution_without_a_licence_file_fails_unless_extra_texts_names_one(world, monkeypatch):
    world.install("bare-lib", "0.1", ["bare_lib.py"], licence_files={})
    world.plugin_build(pyz=[entry("bare_lib", world.site / "bare_lib.py", "PYMODULE")])
    assert problems(world) == [
        (
            "the bundled distribution bare-lib 0.1 has no licence file: put its upstream text in packaging/licenses "
            "and name it in EXTRA_TEXTS, or leave the distribution out of the build"
        )
    ]
    monkeypatch.setattr(licenses, "EXTRA_TEXTS", {"bare-lib": ("xz.txt",)})
    assert world.collect()["bare-lib"].texts[0][0] == "xz.txt"


def test_licence_files_without_license_file_metadata(world):
    world.install("old-lib", "1.0", ["old_lib.py"], licence_files={}, dist_info={"COPYING": "the old text"})
    world.plugin_build(pyz=[entry("old_lib", world.site / "old_lib.py", "PYMODULE")])
    assert world.collect()["old-lib"].texts == [("COPYING", "the old text")]


def test_a_license_file_at_the_top_of_the_metadata_folder(world):
    world.install(
        "flat-lib",
        "1.0",
        ["flat_lib.py"],
        licence_files={},
        meta=["License-File: LICENSE.txt"],
        dist_info={"LICENSE.txt": "flat text"},
    )
    world.plugin_build(pyz=[entry("flat_lib", world.site / "flat_lib.py", "PYMODULE")])
    assert world.collect()["flat-lib"].texts == [("LICENSE.txt", "flat text")]


def test_a_native_library_a_wheel_vendors_needs_a_covering_licence(world, monkeypatch):
    world.install("fastlib", "2.0", ["fastlib/__init__.py", "fastlib.libs/libfoo-1a2b.so.1"])
    world.plugin_build(
        pkg=[entry("fastlib.libs/libfoo-1a2b.so.1", world.site / "fastlib.libs/libfoo-1a2b.so.1", "BINARY")]
    )
    assert "a native library the fastlib wheel vendors" in problems(world)[0]
    monkeypatch.setattr(licenses, "VENDORED_COVERED", frozenset({"pillow", "fastlib"}))
    assert "fastlib.libs/libfoo-1a2b.so.1" in world.collect()["fastlib"].bundled


def test_a_module_a_package_wrote_into_its_own_folder_belongs_to_it(world):
    """A module written at run time is not in the RECORD, but its folder is the package's."""
    world.plugin_build(pyz=[entry("PIL.generated", world.site / "PIL" / "generated.py", "PYMODULE")])
    assert "PIL.generated" in world.collect()["pillow"].bundled


def test_the_package_folder_rule_is_only_for_python_modules_of_one_distribution(world):
    world.plugin_build(pkg=[entry("websocket/libcopy.so.3", world.site / "websocket" / "libcopy.so.3", "BINARY")])
    assert "a native library that no installed distribution owns" in problems(world)[0]
    world.install("jaraco.context", "6.0.1", ["jaraco/context/__init__.py"])
    world.install("jaraco.functools", "4.1.0", ["jaraco/functools/__init__.py"])
    world.plugin_build(pyz=[entry("jaraco.generated", world.site / "jaraco" / "generated.py", "PYMODULE")])
    assert "jaraco.generated" in problems(world)[0]


def test_the_licence_summary():
    class Meta(dict):
        def get_all(self, name):
            return self.get(name + "s")

    class Fake:
        metadata = Meta(Classifiers=["License :: OSI Approved :: MIT License", "Programming Language :: Python"])

    assert licenses.licence_summary(Fake()) == "MIT License"
    Fake.metadata = Meta(License="BSD-3-Clause\nlong text that follows")
    assert licenses.licence_summary(Fake()) == "BSD-3-Clause"
    Fake.metadata = Meta(License="word " * 40)
    assert licenses.licence_summary(Fake()).endswith("...") and len(licenses.licence_summary(Fake())) <= 120
    Fake.metadata = Meta()
    assert licenses.licence_summary(Fake()) == "see the texts below"


# --- the project, and files from nowhere ---------------------------------------------------------------------------


def test_the_projects_own_files_are_skipped_but_not_its_venv_or_other_folders(world, monkeypatch):
    font = world.project / "assets" / "font.ttf"
    venv_lib = world.project / ".venv" / "lib" / "unowned.so"
    world.plugin_build(pkg=[entry("assets/font.ttf", font, "DATA"), entry("unowned.so", venv_lib, "BINARY")])
    found = problems(world)
    assert len(found) == 2 and "assets/font.ttf" in found[0] and "unowned.so" in found[1]
    monkeypatch.setattr(licenses, "OWN", ("src", "assets"))
    assert "unowned.so" in problems(world)[0] and len(problems(world)) == 1
    world.plugin_build(pyz=[entry("light.core", world.project / "src" / "light" / "core.py", "PYMODULE")])
    assert BOOTLOADER in world.collect()


def test_pyinstaller_and_pythons_licence_must_be_there(world):
    world.plugin_build()
    no_pyinstaller = tuple(d for d in world.env().distributions if licenses.key(d) != "pyinstaller")
    assert "PyInstaller is not installed here" in problems(world, distributions=no_pyinstaller)[-1]
    (world.stdlib / "LICENSE.txt").unlink()
    assert "the build interpreter has no LICENSE.txt" in problems(world)[0]


# --- the Python installation ---------------------------------------------------------------------------------------


def test_files_of_the_python_installation(world):
    env, stdlib, base = world.env(), world.stdlib, world.base

    def part(file, kind, path=""):
        return licenses.python_part(file, kind, licenses.norm(path) if path else "", env)

    assert part("json", "PYMODULE", stdlib / "json" / "__init__.py") == (None, None)
    assert part("x.txt", "DATA", stdlib / "email" / "x.txt") == (None, None)
    assert "data file" in part("tk.tcl", "DATA", stdlib / "tkinter" / "tk.tcl")[0]
    assert "data file" in part("x.dat", "DATA", base / "share" / "x.dat")[0]
    assert part("Info.plist", "DATA", base / "Resources" / "Info.plist") == (None, None)
    assert part("info.plist", "DATA", str(base / "Resources" / "Info.plist").lower()) == (
        None,
        None,
    )  # Windows folds case
    assert "_crypt extension links code" in part("_crypt.so", "EXTENSION")[0]
    assert "not a standard extension module" in part("mystery.so", "EXTENSION")[0]
    assert part(f"_bisect{SO}", "EXTENSION") == (None, "_bisect")
    assert part("libpython3.12.so.1.0", "BINARY") == (None, None)
    assert part("libsqlite3.so.0", "BINARY") == (None, "_sqlite3")
    assert "library of the Python installation" in part("libtcl9.0.so", "BINARY")[0]
    gnu = replace(env, readline_libedit=False)
    assert "GNU readline" in licenses.python_part("readline.so", "EXTENSION", "", gnu)[0]
    assert part("readline.so", "EXTENSION") == (None, "readline")


def test_standard_modules_that_link_code_without_a_text_here_are_refused(world):
    names = ("_tkinter", "_dbm", "_gdbm", "_crypt", "nis", "_testcapi", "_ctypes_test", "xxlimited_35")
    dynload = world.stdlib / "lib-dynload"
    world.plugin_build(pkg=[entry(f"{m}{SO}", dynload / f"{m}{SO}", "EXTENSION") for m in names])
    assert len(problems(world)) == len(names)


def test_libraries_linked_into_python_follow_what_is_built_in_or_bundled(world, monkeypatch):
    found = licenses.python_components(world.env(builtins=("_sha2", "_uuid")), {"_bz2", "readline"})
    names = {c.name: c for c in found}
    assert set(names) == {"Python", "bzip2", "HACL*", "libuuid (util-linux)", "libedit"}
    assert names["HACL*"].bundled == {"linked into Python (_sha2)"}
    windows = {c.name for c in licenses.python_components(world.env(windows=True), {"_uuid"})}
    assert windows == {"Python"}  # Windows' _uuid uses the system's RPC library

    def broken():
        raise ImportError("no such module")

    monkeypatch.setattr(
        licenses,
        "LINKED",
        (
            licenses.Linked("Broken", ("_broken",), "MIT", ("hacl.txt",), "https://example.org", broken),
            licenses.Linked(
                "Named", ("_named",), "MIT", ("hacl.txt",), "https://example.org", lambda: "EditLine wrapper"
            ),
        ),
    )
    versions = {c.name: c.version for c in licenses.python_components(world.env(), {"_broken", "_named"})}
    assert versions["Broken"] == "as built into Python 3.12.16"
    assert versions["Named"] == "as built into Python 3.12.16 (EditLine wrapper)"


# --- Windows and macOS builds --------------------------------------------------------------------------------------

# sys.builtin_module_names of uv's CPython 3.12.16 for Windows (x86_64)
WINDOWS_BUILTINS = [
    "_abc",
    "_ast",
    "_bisect",
    "_blake2",
    "_codecs",
    "_codecs_cn",
    "_codecs_hk",
    "_codecs_iso2022",
    "_codecs_jp",
    "_codecs_kr",
    "_codecs_tw",
    "_collections",
    "_contextvars",
    "_csv",
    "_datetime",
    "_functools",
    "_heapq",
    "_imp",
    "_io",
    "_json",
    "_locale",
    "_lsprof",
    "_md5",
    "_multibytecodec",
    "_opcode",
    "_operator",
    "_pickle",
    "_random",
    "_sha1",
    "_sha2",
    "_sha3",
    "_signal",
    "_sre",
    "_stat",
    "_statistics",
    "_string",
    "_struct",
    "_symtable",
    "_thread",
    "_tokenize",
    "_tracemalloc",
    "_typing",
    "_warnings",
    "_weakref",
    "_winapi",
    "_xxinterpchannels",
    "_xxsubinterpreters",
    "array",
    "atexit",
    "audioop",
    "binascii",
    "builtins",
    "cmath",
    "errno",
    "faulthandler",
    "gc",
    "itertools",
    "marshal",
    "math",
    "mmap",
    "msvcrt",
    "nt",
    "sys",
    "time",
    "winreg",
    "xxsubtype",
    "zlib",
]
PYTHON_PARTS = {"Python", "HACL*", "XZ Utils (liblzma)", "bzip2", BOOTLOADER}


def fake_pe(path: Path, major=14, minor=44, build=35211, revision=0) -> Path:
    """A file holding a VS_FIXEDFILEINFO, as a DLL carries its file version."""
    info = (0xFEEF04BD).to_bytes(4, "little") + (0x10000).to_bytes(4, "little")
    info += ((major << 16) | minor).to_bytes(4, "little") + ((build << 16) | revision).to_bytes(4, "little")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"MZ" + b"\0" * 100 + info + b"\0" * 40)
    return path


def recorded_build(world: World, listing: str) -> Path:
    """A build whose Python files are a real build's list, laid onto the fake Python installation."""
    pkg = []
    for line in (DATA / listing).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            kind, relative = line.split("\t")
            pkg.append(entry(relative.rsplit("/", 1)[-1], world.base / relative, kind))
    return write_tocs(world.build, pyz=[entry("json", world.stdlib / "json" / "__init__.py", "PYMODULE")], pkg=pkg)


def test_a_real_windows_build_with_uvs_cpython(tmp_path):
    world = World(tmp_path, windows=True, builtins=WINDOWS_BUILTINS)
    fake_pe(world.base / "vcruntime140.dll")
    recorded_build(world, "python-files-windows-cpython-3.12.16.txt")
    found = world.collect()
    assert set(found) == PYTHON_PARTS | {"Microsoft Visual C++ run-time"}
    assert found["HACL*"].bundled == {"linked into Python (_md5, _sha1, _sha2, _sha3)"}  # built in on Windows
    vc = found["Microsoft Visual C++ run-time"]
    assert vc.version == "14.44.35211.0" and vc.bundled == {"vcruntime140.dll"}
    assert "Microsoft Distributable Code" in vc.texts[0][1]
    assert found["Python"].texts[0][1] == PSF  # LICENSE.txt at the root of a Windows installation


def test_a_real_macos_build_with_uvs_cpython(tmp_path):
    world = World(tmp_path, builtins=("_abc", "posix", "sys"))
    recorded_build(world, "python-files-macos-cpython-3.12.16.txt")
    assert set(world.collect()) == PYTHON_PARTS


def test_a_windows_build_reports_every_file_without_a_text(tmp_path):
    world = World(tmp_path, windows=True, builtins=WINDOWS_BUILTINS)
    world.install("pillow", "13.0.0", ["PIL/__init__.py", "PIL/_imaging.cp312-win_amd64.pyd"], {"LICENSE": "MIT-CMU"})
    jdk = tmp_path / "jdk" / "bin"
    write_tocs(
        world.build,
        pyz=[entry("json", world.stdlib / "json" / "__init__.py", "PYMODULE")],
        pkg=[
            entry(
                "PIL\\_imaging.cp312-win_amd64.pyd", world.site / "PIL" / "_imaging.cp312-win_amd64.pyd", "EXTENSION"
            ),
            entry("api-ms-win-core-console-l1-1-0.dll", jdk / "api-ms-win-core-console-l1-1-0.dll", "BINARY"),
            entry("ucrtbase.dll", jdk / "ucrtbase.dll", "BINARY"),
            entry("_tkinter.pyd", world.base / "DLLs" / "_tkinter.pyd", "EXTENSION"),
            entry("tk86t.dll", world.base / "DLLs" / "tk86t.dll", "BINARY"),
            entry("msvcp140.dll", tmp_path / "System32" / "msvcp140.dll", "BINARY"),
        ],
    )
    found = problems(world)
    assert len(found) == 5
    assert sum("Universal C run-time" in line for line in found) == 2
    assert any("_tkinter extension" in line for line in found) and any("tk86t.dll" in line for line in found)
    assert any(line.startswith("msvcp140.dll") for line in found)


def test_the_vc_run_time_from_anywhere_gets_its_terms_and_version(world, tmp_path):
    dll = fake_pe(tmp_path / "System32" / "VCRUNTIME140.dll", 14, 38, 33135)
    (tmp_path / "System32" / "vcruntime140_1.dll").write_bytes(b"not a PE file")
    world.plugin_build(
        pkg=[
            entry("VCRUNTIME140.dll", dll, "BINARY"),
            entry("VCRUNTIME140_1.dll", tmp_path / "System32" / "vcruntime140_1.dll", "BINARY"),
        ]
    )
    vc = world.collect()["Microsoft Visual C++ run-time"]
    assert vc.version == "14.38.33135.0" and vc.bundled == {"VCRUNTIME140.dll", "VCRUNTIME140_1.dll"}
    assert licenses.pe_version(tmp_path / "System32" / "vcruntime140_1.dll") == ""
    assert licenses.pe_version(tmp_path / "missing.dll") == ""


# --- output and the texts here -------------------------------------------------------------------------------------


def test_render_lists_everything_and_gives_a_repeated_text_once():
    a = licenses.Component(
        "Thing", "1.0", "MIT", "https://example.org", [("LICENSE", "same")], {f"m{i}" for i in range(9)}
    )
    b = licenses.Component("Other", "2.0", "MIT", "https://example.org", [("COPYING", "same\n")])
    text = licenses.render([a, b], "macos-arm64", "Light Plugin", "1.2.3")
    assert text.startswith("Third-party licences of the Light Plugin 1.2.3 binary for macos-arm64\n")
    assert "  - Thing 1.0 (MIT)\n  - Other 2.0 (MIT)" in text
    assert "Bundled: m0, m1, m2, m3, m4, m5, m6, m7 and 1 more" in text
    assert "(the same text as given for Thing (LICENSE) above)" in text and text.count("same") == 2


def test_the_project_name_comes_from_the_readme_title_or_pyproject(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "light"\nversion = "1.2.3"\n', encoding="utf-8")
    assert licenses.project_info(tmp_path) == ("light", "1.2.3")
    (tmp_path / "README.md").write_text("# Light Plugin\n\ntext\n", encoding="utf-8")
    assert licenses.project_info(tmp_path) == ("Light Plugin", "1.2.3")
    (tmp_path / "README.md").write_text("no title\n", encoding="utf-8")
    assert licenses.project_info(tmp_path)[0] == "light"
    assert licenses.project_info()[1] == licenses.project_info(ROOT)[1]


def test_every_text_in_packaging_licenses_is_used_and_says_where_it_is_from():
    named = {t for item in licenses.LINKED for t in item.texts} | {"cpython-incorporated.txt", "msvc-runtime.txt"}
    named |= {t for texts in licenses.EXTRA_TEXTS.values() for t in texts}
    assert named == {p.name for p in licenses.TEXTS.iterdir()}  # nothing missing, nothing unused
    for name in named:
        assert licenses.text_of(name).startswith("From "), name
    with pytest.raises(licenses.MissingLicence, match="packaging/licenses/nope.txt is missing"):
        licenses.text_of("nope.txt")


# --- the environment these tests run in ----------------------------------------------------------------------------


def test_the_real_build_environment(tmp_path):
    """With PyInstaller installed (the dev group), a build of a standard module and main.py lists Python and the
    bootloader from this very environment."""
    pytest.importorskip("PyInstaller")
    env = licenses.Environment.current()
    try:
        licenses.python_licence(env)
    except licenses.MissingLicence:
        pytest.skip("this interpreter ships no LICENSE.txt (a system Python); build with uv's Python")
    build = write_tocs(
        tmp_path / "build",
        pyz=[entry("json", json.__file__, "PYMODULE")],
        pkg=[entry("main", ROOT / "main.py", "PYSOURCE")],
    )
    found = {c.name for c in licenses.collect([build], env)}
    assert {"Python", BOOTLOADER} <= found
