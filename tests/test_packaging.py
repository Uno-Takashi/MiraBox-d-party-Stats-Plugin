"""Packaging: the version check, the plugin zip (scripts/package.py) and the PyInstaller spec (main.spec)."""

from __future__ import annotations

import importlib.util
import json
import shutil
import stat
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("package", ROOT / "scripts" / "package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


lic_spec = importlib.util.spec_from_file_location("licenses", ROOT / "scripts" / "licenses.py")
licenses_script = sys.modules.get("licenses") or importlib.util.module_from_spec(lic_spec)
if "licenses" not in sys.modules:
    sys.modules["licenses"] = licenses_script  # dataclasses look their module up
    lic_spec.loader.exec_module(licenses_script)
PLATFORMS = {"windows": "windows-x86_64", "macos": "macos-arm64"}


def licences(tmp_path, *systems):
    """Licence files with the header scripts/licenses.py really writes (so the two scripts are tested together)."""
    files = []
    for system in systems:
        platform = PLATFORMS.get(system, system)
        f = tmp_path / f"THIRD_PARTY_LICENSES-{platform}.txt"
        f.write_text(licenses_script.render([], platform, "d-party Stats Plugin", "1.2.3"), encoding="utf-8")
        files.append(f)
    return files


@pytest.fixture
def repo(tmp_path):
    """A small copy of the repository with the litter a local run leaves in the plugin folder."""
    root = tmp_path / "repo"
    for name in ("pyproject.toml", "LICENSE", "THIRD_PARTY_NOTICES.md"):
        root.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, root / name)
    (root / "src" / "dparty_stats").mkdir(parents=True)
    (root / "src" / "dparty_stats" / "_version.py").write_text(f'VERSION = "{VERSION}"\n', encoding="utf-8")
    folder = root / package.PLUGIN
    manifest = {"Version": VERSION, "CodePathWin": package.WIN_EXE, "CodePathMac": package.MAC_BIN}
    files = {
        "manifest.json": json.dumps(manifest),
        "propertyInspector/index.html": "<html></html>",
        "static/img/plugin.png": "png",
        "logs/plugin.log": "a log",
        "credentials.env": "SOMETHING=secret",
        "propertyInspector/.env.local": "secret",
        "static/img/.DS_Store": "finder",
        "static/img/Thumbs.db": "explorer",
        package.WIN_EXE: "an old copy",
        package.MAC_BIN: "an old copy",
    }
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")
    return root


@pytest.fixture
def binaries(tmp_path):
    win, mac = tmp_path / "d-party-stats.exe", tmp_path / "d-party-stats"
    win.write_bytes(b"MZ windows")
    mac.write_bytes(b"\xcf\xfa\xed\xfe macos")
    return win, mac


def test_the_versions_agree_in_this_repository():
    assert package.check_version(None) == VERSION
    assert package.check_version(f"v{VERSION}") == VERSION


def test_a_wrong_tag_and_disagreeing_files_fail(repo):
    with pytest.raises(SystemExit, match="does not match"):
        package.check_version("v9.9.9", repo)
    (repo / "src" / "dparty_stats" / "_version.py").write_text('VERSION = "0.0.1"\n', encoding="utf-8")
    with pytest.raises(SystemExit, match="mismatch"):
        package.check_version(None, repo)
    (repo / "src" / "dparty_stats" / "_version.py").unlink()
    with pytest.raises(SystemExit, match="not found"):
        package.check_version(None, repo)


def test_the_plugin_zip(tmp_path, repo, binaries):
    win, mac = binaries
    out = package.package_plugin(win, mac, tmp_path / "out.zip", True, licences(tmp_path, "windows", "macos"), repo)
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        p = package.PLUGIN
        assert {f"{p}/manifest.json", f"{p}/propertyInspector/index.html", f"{p}/static/img/plugin.png",
                f"{p}/LICENSE", f"{p}/THIRD_PARTY_NOTICES.md", f"{p}/THIRD_PARTY_LICENSES.txt",
                f"{p}/{package.WIN_EXE}", f"{p}/{package.MAC_BIN}"} == names  # fmt: skip
        assert z.read(f"{p}/{package.WIN_EXE}") == b"MZ windows"  # the given binary, not the old copy
        mode = z.getinfo(f"{p}/{package.MAC_BIN}").external_attr >> 16
        assert (
            mode == stat.S_IFREG | 0o755 and z.getinfo(f"{p}/manifest.json").external_attr >> 16 == stat.S_IFREG | 0o644
        )
        assert all(info.create_system == 3 for info in z.infolist())  # Unix modes, also when built on Windows
        texts = z.read(f"{p}/THIRD_PARTY_LICENSES.txt").decode()
        assert "binary for windows-x86_64" in texts and "binary for macos-arm64" in texts


def test_releases_need_both_binaries_and_their_licences(tmp_path, repo, binaries):
    win, mac = binaries
    with pytest.raises(SystemExit, match="both"):
        package.package_plugin(win, None, tmp_path / "o.zip", True, licences(tmp_path, "windows"), repo)
    with pytest.raises(SystemExit, match="macos build"):
        package.package_plugin(win, mac, tmp_path / "o.zip", True, licences(tmp_path, "windows"), repo)
    with pytest.raises(SystemExit, match="give --licenses"):
        package.package_plugin(win, None, tmp_path / "o.zip", False, [], repo)
    with pytest.raises(SystemExit, match="not found"):
        package.package_plugin(tmp_path / "missing.exe", None, tmp_path / "o.zip", False, licences(tmp_path, "w"), repo)
    with pytest.raises(SystemExit, match="give --win"):
        package.package_plugin(None, None, tmp_path / "o.zip", False, licences(tmp_path, "w"), repo)
    with pytest.raises(SystemExit, match="run scripts/licenses.py"):
        package.package_plugin(win, None, tmp_path / "o.zip", False, [tmp_path / "none.txt"], repo)
    one = package.package_plugin(win, None, tmp_path / "one.zip", False, licences(tmp_path, "windows"), repo)
    assert zipfile.ZipFile(one).namelist()


def test_main(tmp_path, binaries, capsys, monkeypatch):
    win, _ = binaries
    out = tmp_path / "x.zip"
    args = ["plugin", "--win", str(win), "--out", str(out), "--licenses", str(licences(tmp_path, "windows")[0])]
    assert package.main(args) == 0 and out.exists() and "version" in capsys.readouterr().out


def test_the_manifest_names_the_packaged_binaries():
    manifest = json.loads((ROOT / package.PLUGIN / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["CodePathWin"] == package.WIN_EXE and manifest["CodePathMac"] == package.MAC_BIN


def run_spec(platform: str, monkeypatch, binaries=()) -> dict:
    """Run main.spec with a stand-in PyInstaller (Analysis, PYZ, EXE) and record what it asks for."""
    calls: dict = {}

    class Analysis:
        def __init__(self, scripts, **options):
            calls["scripts"], calls["analysis"] = scripts, options
            self.binaries, self.pure, self.scripts, self.datas = list(binaries), ["pure"], ["script"], []

    def pyz(pure):
        return "pyz"

    def exe(*parts, **options):
        calls["exe"] = options
        return "exe"

    namespace = {"Analysis": Analysis, "PYZ": pyz, "EXE": exe, "SPECPATH": str(ROOT)}
    code = compile((ROOT / "main.spec").read_text(encoding="utf-8"), "main.spec", "exec")
    with monkeypatch.context() as patched:
        patched.setattr(sys, "platform", platform)
        exec(code, namespace)
    calls["binaries"] = namespace["a"].binaries
    return calls


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_the_spec(monkeypatch, platform):
    ucrt = [
        ("api-ms-win-core-file-l1-1-0.dll", "x", "BINARY"),
        ("ucrtbase.dll", "x", "BINARY"),
        ("ok.dll", "x", "BINARY"),
    ]
    calls = run_spec(platform, monkeypatch, ucrt)
    assert calls["scripts"] == ["main.py"] and calls["analysis"]["pathex"] == ["src"]
    assert calls["analysis"]["hiddenimports"] == ["PIL.ImageFont"]
    assert calls["exe"]["name"] == "d-party-stats" and calls["exe"]["console"] == (platform != "win32")
    assert calls["analysis"]["excludes"] == ["tkinter", "setuptools", "pkg_resources", "_distutils_hack"]
    names = [b[0] for b in calls["binaries"]]
    assert names == (["ok.dll"] if platform == "win32" else [b[0] for b in ucrt])


def test_every_hidden_import_exists():
    assert importlib.util.find_spec("PIL.ImageFont") is not None
