"""The d-party client: HTTPS GETs through the request gate (contracts/d-party.md).

The standard library's urllib with an opener that has no cookie handler and refuses every redirect (a redirect
could leave the host the gate approved); TLS roots from certifi; at most MAX_BODY bytes read. The host's addresses are
raced (connect.py), so a dead IPv6 route does not stall a read. A loopback test base
never goes through a proxy; the real base uses the system's proxy settings like a browser would.

The timeout covers the whole request: the request runs on a helper thread and the caller waits at most TIMEOUT
seconds. A request that is still running then is abandoned: its sockets, registered as soon as they exist (the TLS
socket before its handshake), are shut down and it sends nothing more, so a late DNS answer or connect cannot put a
second request in flight (at most a TCP connect already under way completes, and is closed at once). Failures become
FetchFailed with a reason that is safe to log.
"""

from __future__ import annotations

import http.client
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request

import certifi

from ..._version import VERSION
from ...application.ports import Fetched, FetchFailed
from ...domain.gate import REAL_BASE, Gate, RequestRefused
from ...domain.stats import Resource, UnexpectedAnswer, parse
from .connect import create_connection

USER_AGENT = f"d-party-stats-streamdock/{VERSION} (+https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin)"
TIMEOUT = 10.0
MAX_BODY = 256 * 1024
_CHUNK = 16 * 1024


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102 - urllib's hook
        return None  # urllib then raises HTTPError with the 3xx code


class _Abandoned(Exception):
    pass


class _Timeout(Exception):
    pass


class _Guard:
    """The sockets of one request, and whether the caller gave up on it."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sockets: list[socket.socket] = []
        self.abandoned = False

    def opened(self, sock: socket.socket) -> None:
        with self._lock:
            self._sockets.append(sock)
            if not self.abandoned:
                return
        self._shut(sock)
        raise _Abandoned()

    def check(self) -> None:
        if self.abandoned:
            raise _Abandoned()

    def abandon(self) -> None:
        with self._lock:
            self.abandoned = True
            sockets = list(self._sockets)
        for sock in sockets:
            self._shut(sock)

    @staticmethod
    def _shut(sock: socket.socket) -> None:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def _guarded(base: type, guard: _Guard) -> type:
    """An http.client connection class that races the host's addresses (connect.py), registers each socket with
    `guard` as soon as it exists (the TCP socket before any proxy tunnel, the TLS socket before its handshake), and
    sends nothing once abandoned."""

    class Guarded(base):
        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, **kwargs)

            def connect_and_register(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None):
                sock = create_connection(address, timeout, source_address, check=guard.check)
                guard.opened(sock)  # shut at once if the request was abandoned meanwhile
                return sock

            self._create_connection = connect_and_register

        def connect(self) -> None:
            guard.check()
            if not isinstance(self, http.client.HTTPSConnection):
                super().connect()
                return
            http.client.HTTPConnection.connect(self)  # TCP (and a proxy tunnel), registered above
            server_hostname = self._tunnel_host or self.host
            tls = self._context.wrap_socket(self.sock, server_hostname=server_hostname, do_handshake_on_connect=False)
            self.sock = tls
            guard.opened(tls)  # abandoning now cuts the handshake short
            tls.do_handshake()

        def send(self, data) -> None:
            guard.check()
            super().send(data)

    return Guarded


class _HTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, guard: _Guard):
        super().__init__()
        self._guard = guard

    def http_open(self, req):
        return self.do_open(_guarded(http.client.HTTPConnection, self._guard), req)


class _HTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, guard: _Guard, context: ssl.SSLContext):
        super().__init__(context=context)
        self._guard = guard

    def https_open(self, req):
        return self.do_open(_guarded(http.client.HTTPSConnection, self._guard), req, context=self._context)


class DPartyClient:
    def __init__(self, base: str, timeout: float = TIMEOUT):
        self._gate = Gate(base)  # raises ValueError for any base but the real one or a loopback one
        self.base = self._gate.base
        self._timeout = timeout
        self._context = ssl.create_default_context(cafile=certifi.where())

    def _opener(self, guard: _Guard) -> urllib.request.OpenerDirector:
        handlers: list = [_NoRedirect, _HTTPHandler(guard), _HTTPSHandler(guard, self._context)]
        if self.base != REAL_BASE:
            handlers.append(urllib.request.ProxyHandler({}))  # a loopback test server is never reached via a proxy
        return urllib.request.build_opener(*handlers)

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
        guard = _Guard()
        outcome: list = []
        deadline = time.monotonic() + self._timeout
        worker = threading.Thread(
            target=self._run, args=(resource, request, guard, deadline, etag, last_modified, outcome),
            name="d-party-request", daemon=True,
        )  # fmt: skip
        worker.start()
        worker.join(self._timeout)
        if worker.is_alive() or not outcome:
            guard.abandon()
            raise FetchFailed("timeout")
        result = outcome[0]
        if isinstance(result, FetchFailed):
            raise result
        return result

    def _run(self, resource, request, guard, deadline, etag, last_modified, outcome: list) -> None:
        try:
            outcome.append(self._request(resource, request, guard, deadline, etag, last_modified))
        except FetchFailed as e:
            outcome.append(e)
        except _Abandoned:
            pass  # the caller already reported a timeout
        except Exception as e:  # never let a helper thread die with an unreported error
            outcome.append(FetchFailed(f"connection error ({type(e).__name__})"))

    def _request(self, resource, request, guard, deadline, etag, last_modified) -> Fetched:
        try:
            with self._opener(guard).open(request, timeout=self._timeout) as response:
                body = self._read(response, deadline)
                status = response.status
                answer_etag, answer_modified = response.headers.get("ETag"), response.headers.get("Last-Modified")
        except _Abandoned:
            raise
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return Fetched(None, etag, last_modified)
            retry_after = e.headers.get("Retry-After") if e.code in (429, 503) else None
            raise FetchFailed(f"HTTP {e.code}", retry_after) from None
        except (_Timeout, TimeoutError):
            raise FetchFailed("timeout") from None
        except urllib.error.URLError as e:
            reason = e.reason
            if isinstance(reason, _Abandoned):
                raise reason from None
            if isinstance(reason, TimeoutError):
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
