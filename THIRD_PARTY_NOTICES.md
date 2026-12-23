# Third-party notices

The d-party Stats plugin for MiraBox Stream Dock includes or is derived from the following work. It is not
affiliated with or endorsed by MiraBox; "MiraBox" and "Stream Dock" are used only to say what it works with. This
file ships, with the plugin's own licence, inside every release zip.

## MiraboxSpace StreamDock-Plugin-SDK

The plugin runtime in `src/dparty_stats/adapters/streamdock/runtime.py` (WebSocket connection, event dispatch,
action base class, logging) is derived from the Python SDK (`SDPythonSDK`) of
<https://github.com/MiraboxSpace/StreamDock-Plugin-SDK>, commit `f4195b985c72211476f0268f48db5f2f2a16185b`, by way of
the template of the MiraBox Stream Dock skill. It was rewritten and trimmed (see the module's docstring).

```text
MIT License

Copyright (c) 2024 MiraboxSpace

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## The d-party mark

The plugin and category icons (`static/img/plugin.png`, `static/img/category.png`, from `design/final/plugin.svg` and
`design/final/category.svg`) are the d-party mark, taken from the d-party repository
(<https://github.com/d-party/d-party>, `frontend/src/components/logo-data.ts`), used with the permission of the
d-party project.

```text
MIT License

Copyright (c) 2026 d-party

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Bundled in the packaged plugin

The PyInstaller binary contains the Python runtime and these packages, unmodified. Every release zip carries this
file, the plugin's own licence and `THIRD_PARTY_LICENSES.txt`: the full licence texts of everything the binaries
bundle, with exact versions, written after each build by `scripts/licenses.py` from the build environment (the
licence files of the installed distributions, Python's `LICENSE.txt`, PyInstaller's `COPYING.txt`) and, for what that
environment does not carry, from the upstream texts in `packaging/licenses/`. Keep this table in step with what the
binaries bundle (the script fails the build when something has no text).

| Component | Licence |
|---|---|
| Python | Python Software Foundation License, with the licences of the software it incorporates |
| Libraries linked into Python (bzip2, XZ Utils, HACL\*, and others by build) | their own licences (`packaging/licenses/`) |
| Microsoft Visual C++ run-time (`VCRUNTIME140.dll`, Windows only) | Microsoft Distributable Code |
| websocket-client | Apache License 2.0 |
| certifi (the TLS root certificates) | Mozilla Public License 2.0 |
| Pillow, with the libraries its wheels bundle | MIT-CMU (HPND); each bundled library under its own licence, listed in Pillow's licence file |
| PyInstaller bootloader | GPL 2.0 with the bootloader exception (allows distributing the binary under any licence) |
