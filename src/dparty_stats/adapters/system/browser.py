"""Opening the stats page: the system browser, or (tests) a file that records the address."""

from __future__ import annotations

import webbrowser

OPEN_LOG_ENV = "DPARTY_STATS_OPEN_LOG"


class SystemBrowser:
    def open(self, url: str) -> bool:
        try:
            return bool(webbrowser.open(url))
        except Exception:  # no browser, no display: the caller flashes an alert
            return False


class FileBrowser:
    """Appends each address to a file instead of starting a browser (the end-to-end test and the smoke test)."""

    def __init__(self, path: str):
        self.path = path

    def open(self, url: str) -> bool:
        with open(self.path, "a", encoding="utf-8") as file:
            file.write(url + "\n")
        return True
