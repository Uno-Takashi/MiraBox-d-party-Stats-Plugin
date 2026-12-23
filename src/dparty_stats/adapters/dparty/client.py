"""The d-party client: HTTPS GETs through the request gate (contracts/d-party.md).

The standard library's urllib with an opener that has no cookie handler and refuses every redirect (a redirect
could leave the host the gate approved); TLS roots from certifi; a deadline for the whole request; at most
MAX_BODY bytes read. Failures become FetchFailed with a reason that is safe to log.
"""

from __future__ import annotations

import http.client
import socket
import ssl
import time
import urllib.error
import urllib.request

import certifi

from ..._version import VERSION
from ...application.ports import Fetched, FetchFailed
from ...domain.gate import Gate, RequestRefused
from ...domain.stats import Resource, UnexpectedAnswer, parse

USER_AGENT = f"d-party-stats-streamdock/{VERSION} (+https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin)"
TIMEOUT = 10.0
MAX_BODY = 256 * 1024
_CHUNK = 16 * 1024


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102 - urllib's hook
        return None  # urllib then raises HTTPError with the 3xx code


class _Timeout(Exception):
    pass


class DPartyClient:
    def __init__(self, base: str, timeout: float = TIMEOUT):
        self._gate = Gate(base)  # raises ValueError for any base but the real one or a loopback one
        self.base = self._gate.base
        self._timeout = timeout
        context = ssl.create_default_context(cafile=certifi.where())
        self._opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=context))

    def fetch(self, resource: Resource, etag: str | None, last_modified: str | None) -> Fetched:
        url = self.base + resource.target
        try:
            self._gate.check("GET", url)
        except RequestRefused as e:
            raise FetchFailed(str(e)) from None
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        request = urllib.request.Request(url, headers=headers, method="GET")
        deadline = time.monotonic() + self._timeout
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                body = self._read(response, deadline)
                status = response.status
                answer_etag, answer_modified = response.headers.get("ETag"), response.headers.get("Last-Modified")
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return Fetched(None, etag, last_modified)
            retry_after = e.headers.get("Retry-After") if e.code in (429, 503) else None
            raise FetchFailed(f"HTTP {e.code}", retry_after) from None
        except _Timeout:
            raise FetchFailed("timeout") from None
        except TimeoutError:
            raise FetchFailed("timeout") from None
        except urllib.error.URLError as e:
            reason = e.reason
            if isinstance(reason, TimeoutError | socket.timeout):
                raise FetchFailed("timeout") from None
            if isinstance(reason, ssl.SSLError):
                raise FetchFailed("TLS error") from None
            raise FetchFailed(f"connection error ({type(reason).__name__})") from None
        except (http.client.HTTPException, OSError) as e:
            raise FetchFailed(f"connection error ({type(e).__name__})") from None
        if status != 200:
            raise FetchFailed(f"HTTP {status}")
        try:
            reading = parse(resource, body)
        except UnexpectedAnswer as e:
            raise FetchFailed(f"unexpected answer: {e}") from None
        return Fetched(reading, answer_etag, answer_modified)

    @staticmethod
    def _read(response, deadline: float) -> bytes:
        chunks, size = [], 0
        while True:
            if time.monotonic() > deadline:
                raise _Timeout()
            chunk = response.read1(_CHUNK) if hasattr(response, "read1") else response.read(_CHUNK)
            if not chunk:
                return b"".join(chunks)
            size += len(chunk)
            if size > MAX_BODY:
                raise FetchFailed("answer too large")
            chunks.append(chunk)
