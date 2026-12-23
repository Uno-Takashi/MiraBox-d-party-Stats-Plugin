# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build of the plugin executable: uv run pyinstaller --noconfirm main.spec
# -> dist/d-party-stats.exe on Windows, dist/d-party-stats on macOS. The name must match CodePathWin / CodePathMac in
# com.unotakashi.d-party-stats.sdPlugin/manifest.json. PyInstaller does not cross-build: run this on each system,
# then scripts/licenses.py writes the licence texts of what it bundled. Pillow's font module is imported lazily,
# hence the hidden import (pyinstaller-hooks-contrib collects certifi's cacert.pem). tests/test_packaging.py runs
# this file with a stand-in PyInstaller and checks what it asks for.

import re
import sys


def is_ucrt(dest):
    """A forwarder of the Universal C run-time, which ships with Windows 10 and later."""
    name = dest.replace("\\", "/").rsplit("/", 1)[-1]
    return re.fullmatch(r"(api-ms-win-.*|ucrtbase)\.dll", name, re.IGNORECASE) is not None


a = Analysis(
    ["main.py"],
    pathex=["src"],
    binaries=[],
    datas=[],
    hiddenimports=["PIL.ImageFont"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # setuptools reaches a build only through version-guarded imports that never run on Python 3.12 (in one plugin,
    # keyring's importlib_metadata and jaraco.context's backports.tarfile resolved to setuptools' vendored copies):
    # leave it out unless the plugin uses it at run time.
    excludes=["tkinter", "setuptools", "pkg_resources", "_distutils_hack"],
    noarchive=False,
    optimize=0,
)
if sys.platform == "win32":
    # PyInstaller may pick up the Universal C run-time from a folder on PATH (a JDK, for example); Windows 10 and
    # later ship it, and scripts/licenses.py fails when it is bundled.
    a.binaries = [b for b in a.binaries if not is_ucrt(b[0])]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="d-party-stats",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    # No console window on Windows (logs go to logs/plugin.log next to the executable). On macOS Stream Dock
    # starts the binary itself, so a console build is expected to open no Terminal window (not observed on a Mac).
    console=sys.platform != "win32",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
