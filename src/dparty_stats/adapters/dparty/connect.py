"""Connecting to a host with several addresses without stalling on a dead one (RFC 8305, "Happy Eyeballs").

The standard library's socket.create_connection tries the addresses one after the other, each with the full
timeout. On a computer whose IPv6 route is broken, d-party.net's AAAA addresses then hang until the timeout and the
read fails, although IPv4 works (seen on Windows 11 on 2026-12-24: IPv6 connects timed out, IPv4 took 0.03 s).
Here the address families alternate, a new attempt starts every DELAY seconds (or as soon as one fails), and the
first connection made wins; the others are closed.
"""

from __future__ import annotations

import errno
import select as select_module
import socket
import time
from collections.abc import Callable, Sequence

DELAY = 0.25  # RFC 8305's recommended connection attempt delay
_IN_PROGRESS = {errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EAGAIN, 10035}  # 10035: Windows' WSAEWOULDBLOCK


def interleave(infos: Sequence[tuple]) -> list[tuple]:
    """The addresses with the families alternating, starting with the family of the first (RFC 8305, 4)."""
    first, other = [], []
    for item in infos:
        (first if item[0] == infos[0][0] else other).append(item)
    mixed = []
    for i in range(max(len(first), len(other))):
        mixed += first[i : i + 1] + other[i : i + 1]
    return mixed


def create_connection(
    address: tuple[str, int],
    timeout: object = socket._GLOBAL_DEFAULT_TIMEOUT,
    source_address: tuple[str, int] | None = None,
    *,
    getaddrinfo: Callable = socket.getaddrinfo,
    socket_factory: Callable = socket.socket,
    select: Callable = select_module.select,
    clock: Callable[[], float] = time.monotonic,
    check: Callable[[], None] | None = None,
) -> socket.socket:
    """A drop-in for socket.create_connection that races the host's addresses. `check` may raise to give up."""
    host, port = address
    limit = timeout if isinstance(timeout, int | float) else None
    deadline = None if limit is None else clock() + limit
    waiting = interleave(getaddrinfo(host, port, type=socket.SOCK_STREAM))
    attempts: list = []
    last_error: OSError | None = None
    next_start = clock()
    winner = None
    try:
        while True:
            if check:
                check()
            now = clock()
            if deadline is not None and now >= deadline:
                raise TimeoutError("connect timed out")
            if waiting and (now >= next_start or not attempts):
                family, type_, proto, _, target = waiting.pop(0)
                sock = None
                try:  # an address that cannot even be tried (no IPv6 here, say) moves on, as the standard one does
                    sock = socket_factory(family, type_, proto)
                    if source_address:
                        sock.bind(source_address)
                    sock.setblocking(False)
                    code = sock.connect_ex(target)
                except OSError as e:
                    last_error = e
                    if sock is not None:
                        sock.close()
                    continue
                if code == 0:
                    winner = sock
                    break
                if code in _IN_PROGRESS:
                    attempts.append(sock)
                    next_start = now + DELAY
                else:
                    last_error = OSError(code, errno.errorcode.get(code, "connect failed"))
                    sock.close()
                continue
            if not attempts:
                raise last_error or OSError(errno.EHOSTUNREACH, f"no address to connect to for {host}")
            wait = (deadline - now) if deadline is not None else 3600.0
            if waiting:
                wait = min(wait, max(0.0, next_start - now))
            _, writable, failed = select([], attempts, attempts, wait)
            for sock in dict.fromkeys([*writable, *failed]):
                code = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if code == 0 and sock in writable:
                    winner = sock
                    break
                attempts.remove(sock)
                last_error = OSError(code, errno.errorcode.get(code, "connect failed"))
                sock.close()
            if winner is not None:
                attempts.remove(winner)
                break
    finally:
        for sock in attempts:
            sock.close()
    winner.setblocking(True)
    winner.settimeout(None if deadline is None else max(0.001, deadline - clock()))
    return winner
