"""The request gate: the only allow-list of requests to d-party (constitution I, contracts/d-party.md).

Every request is checked here before it leaves the process: method GET, the chosen base (https://d-party.net, or a
loopback http base for tests), one of seven statistics paths, and no query but `days` (1 to 365, plain digits) on
the paths that take it. A refusal names the method and a path pattern only, never the rest of the address.
"""

from __future__ import annotations

import re

REAL_BASE = "https://d-party.net"
BASE_ENV = "DPARTY_STATS_BASE_URL"

_PREFIX = "/api/v1/statistics/"
# path -> whether it takes `days`
ALLOWED_PATHS: dict[str, bool] = {
    _PREFIX + "user-alive-count": False,
    _PREFIX + "room-alive-count": False,
    _PREFIX + "user-all-count": True,
    _PREFIX + "room-all-count": True,
    _PREFIX + "reaction-all-count": True,
    _PREFIX + "active-user-per-day": True,
    _PREFIX + "active-room-per-day": True,
}
MIN_DAYS, MAX_DAYS = 1, 365

_LOOPBACK = re.compile(r"http://(?:127\.0\.0\.1|localhost|\[::1\]):(?P<port>[0-9]{1,5})/?")
_DAYS = re.compile(r"days=(?P<days>[1-9][0-9]{0,2})")


class RequestRefused(Exception):
    """A request that is not on the allow-list. The message is safe to log."""


def allow_list() -> list[tuple[str, str, str]]:
    """(method, path, query) rows, as contracts/d-party.md lists them."""
    return [
        ("GET", path, f"days = {MIN_DAYS} to {MAX_DAYS}" if days else "none") for path, days in ALLOWED_PATHS.items()
    ]


def is_loopback_base(base: str) -> bool:
    match = _LOOPBACK.fullmatch(base)
    return bool(match) and 1 <= int(match.group("port")) <= 65535


def choose_base(configured: str | None) -> tuple[str, str | None]:
    """The API base and a warning to log: a configured loopback base for tests, else the real one."""
    if not configured:
        return REAL_BASE, None
    if is_loopback_base(configured):
        return configured.rstrip("/"), None
    return REAL_BASE, f"{BASE_ENV} ignored: only a loopback http base (127.0.0.1, [::1], localhost) is allowed"


class Gate:
    def __init__(self, base: str):
        if base != REAL_BASE and not is_loopback_base(base):
            raise ValueError("the gate takes the real base or a loopback base only")
        self.base = base.rstrip("/")

    def check(self, method: str, url: str) -> None:
        """Raise RequestRefused unless `method url` is on the allow-list."""
        path, query = self._split(url)
        allowed_path = path in ALLOWED_PATHS
        pattern = path if allowed_path else "<not allowed>"
        if method != "GET" or not allowed_path:
            raise RequestRefused(f"refused {method} {pattern}")
        if query is None:
            return
        days = _DAYS.fullmatch(query)
        if not ALLOWED_PATHS[path] or not days or not MIN_DAYS <= int(days.group("days")) <= MAX_DAYS:
            raise RequestRefused(f"refused {method} {path}?<bad query>")

    def _split(self, url: str) -> tuple[str, str | None]:
        """(path, query or None) of a URL on this gate's base; '<not allowed>' as the path otherwise."""
        if not url.startswith(self.base + "/") or "#" in url:
            return "<not allowed>", None
        rest = url[len(self.base) :]
        path, mark, query = rest.partition("?")
        return path, (query if mark else None)
