"""Racing the addresses of a host (RFC 8305, "Happy Eyeballs"): a dead IPv6 route must not stall a read.

The logic is tested with fake sockets, a fake select and a fake clock; one test connects real loopback sockets.
"""

from __future__ import annotations

import errno
import socket

import pytest

from dparty_stats.adapters.dparty.connect import DELAY, create_connection, interleave

V6, V4 = socket.AF_INET6, socket.AF_INET


def info(family, host, port=443):
    return (family, socket.SOCK_STREAM, 6, "", (host, port))


def test_families_alternate_starting_with_the_first():
    a6, b6, a4, b4 = info(V6, "a6"), info(V6, "b6"), info(V4, "a4"), info(V4, "b4")
    assert interleave([a6, b6, a4, b4]) == [a6, a4, b6, b4]
    assert interleave([a4, a6, b6]) == [a4, a6, b6]
    assert interleave([a4, b4]) == [a4, b4]


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeSocket:
    def __init__(self, world, family, type_, proto):
        self.world, self.family = world, family
        self.host = None
        self.closed = False
        self.blocking = True
        self.timeout = None
        world.sockets.append(self)

    def setblocking(self, flag):
        self.blocking = flag

    def settimeout(self, value):
        self.timeout = value

    def bind(self, address):
        self.bound = address

    def connect_ex(self, address):
        self.host = address[0]
        self.started = self.world.clock.t
        return self.world.immediate.get(self.host, errno.EINPROGRESS)

    def getsockopt(self, level, name):
        return self.world.errors.get(self.host, 0)

    def close(self):
        self.closed = True


class World:
    """Hosts in `connects_after` connect that long after their attempt starts; hosts in `errors` fail then."""

    def __init__(self, connects_after=None, errors=None, immediate=None, system="windows"):
        self.system = system  # Windows reports a failed connect in the error set only; Linux in the write set
        self.clock = Clock()
        self.connects_after = connects_after or {}
        self.errors = errors or {}
        self.immediate = immediate or {}
        self.sockets: list[FakeSocket] = []
        self.selects = 0

    def factory(self, family, type_, proto):
        return FakeSocket(self, family, type_, proto)

    def select(self, read, write, error, timeout):
        self.selects += 1
        events = []
        for s in write:
            ready_at = s.started + self.connects_after.get(s.host, float("inf"))
            events.append((ready_at, s))
        soonest = min((t for t, _ in events), default=float("inf"))
        if soonest - self.clock.t > timeout:
            self.clock.t += timeout
            return [], [], []
        self.clock.t = max(self.clock.t, soonest)
        ready = [s for t, s in events if t <= self.clock.t]
        failed = [s for s in ready if s.host in self.errors]
        if self.system == "linux":  # writable, with SO_ERROR set
            return [], ready, []
        return [], [s for s in ready if s not in failed], [s for s in failed if s in error]

    def connect(self, infos, timeout=10.0, **kwargs):
        return create_connection(
            ("d-party.net", 443), timeout, None, getaddrinfo=lambda *a, **k: infos, socket_factory=self.factory,
            select=self.select, clock=self.clock, **kwargs,
        )  # fmt: skip


def test_a_dead_ipv6_route_falls_back_to_ipv4_after_the_delay():
    world = World(connects_after={"v4": 0.03})  # v6 never connects
    sock = world.connect([info(V6, "v6"), info(V4, "v4")])
    assert sock.host == "v4" and sock.blocking and sock.timeout == pytest.approx(10.0 - DELAY - 0.03)
    assert world.clock.t == pytest.approx(DELAY + 0.03)
    assert [s.closed for s in world.sockets] == [True, False]  # the losing attempt is closed


def test_the_first_address_wins_when_it_is_fast():
    world = World(connects_after={"v6": 0.02, "v4": 0.01})
    sock = world.connect([info(V6, "v6"), info(V4, "v4")])
    assert sock.host == "v6" and len(world.sockets) == 1


@pytest.mark.parametrize("system", ["windows", "linux"])
def test_a_refused_address_moves_on_at_once(system):
    world = World(connects_after={"bad": 0.01, "good": 0.01}, errors={"bad": errno.ECONNREFUSED}, system=system)
    sock = world.connect([info(V4, "bad"), info(V4, "good")])
    assert sock.host == "good" and world.clock.t == pytest.approx(0.02)


def test_an_immediate_failure_or_success():
    world = World(connects_after={"good": 0.01}, immediate={"bad": errno.ENETUNREACH})
    assert world.connect([info(V6, "bad"), info(V4, "good")]).host == "good"
    world = World(immediate={"now": 0})
    assert world.connect([info(V4, "now")]).host == "now"


def test_nothing_connects_within_the_timeout():
    world = World()
    with pytest.raises(TimeoutError):
        world.connect([info(V6, "a"), info(V4, "b")], timeout=2.0)
    assert all(s.closed for s in world.sockets) and world.clock.t == pytest.approx(2.0)


@pytest.mark.parametrize("system", ["windows", "linux"])
def test_every_address_failing_raises_the_last_error(system):
    errors = {"a": errno.ECONNREFUSED, "b": errno.EHOSTUNREACH}
    world = World(connects_after={"a": 0.01, "b": 0.01}, errors=errors, system=system)
    with pytest.raises(OSError) as caught:
        world.connect([info(V4, "a"), info(V4, "b")])
    assert caught.value.errno == errno.EHOSTUNREACH and all(s.closed for s in world.sockets)


def test_an_address_family_that_cannot_be_opened_is_skipped():
    world = World(immediate={"v4": 0})
    real_factory = world.factory

    def no_ipv6(family, type_, proto):
        if family == V6:
            raise OSError(errno.EAFNOSUPPORT, "Address family not supported")
        return real_factory(family, type_, proto)

    world.factory = no_ipv6
    assert world.connect([info(V6, "v6"), info(V4, "v4")]).host == "v4"


def test_a_bind_failure_closes_that_socket_and_moves_on():
    world = World(immediate={"b": 0})

    class BindFails(FakeSocket):
        def bind(self, address):
            if self.family == V6:
                raise OSError(errno.EADDRNOTAVAIL, "cannot bind")

    world.factory = lambda family, type_, proto: BindFails(world, family, type_, proto)
    sock = create_connection(
        ("d-party.net", 443), 5.0, ("::", 0), getaddrinfo=lambda *a, **k: [info(V6, "a"), info(V4, "b")],
        socket_factory=world.factory, select=world.select, clock=world.clock,
    )  # fmt: skip
    assert sock.host == "b" and world.sockets[0].closed


def test_no_address_at_all():
    with pytest.raises(OSError):
        World().connect([])


def test_a_stop_request_closes_every_attempt():
    world = World()

    class Stopped(Exception):
        pass

    def check():
        if world.selects >= 2:
            raise Stopped()

    with pytest.raises(Stopped):
        world.connect([info(V6, "a"), info(V4, "b")], check=check)
    assert len(world.sockets) == 2 and all(s.closed for s in world.sockets)


def test_a_source_address_is_bound_before_connecting():
    world = World(immediate={"now": 0})
    sock = create_connection(
        ("d-party.net", 443), 5.0, ("127.0.0.1", 0), getaddrinfo=lambda *a, **k: [info(V4, "now")],
        socket_factory=world.factory, select=world.select, clock=world.clock,
    )  # fmt: skip
    assert sock.bound == ("127.0.0.1", 0)


def test_real_loopback_sockets():
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    closed_port = closed.getsockname()[1]
    closed.close()  # nothing listens here any more
    infos = [info(V4, "127.0.0.1", closed_port), info(V4, "127.0.0.1", server.getsockname()[1])]
    sock = create_connection(("localhost", 0), 5.0, None, getaddrinfo=lambda *a, **k: infos)
    try:
        assert sock.getpeername()[1] == server.getsockname()[1] and sock.gettimeout() == pytest.approx(5.0, abs=0.5)
    finally:
        sock.close()
        server.close()


def test_the_default_timeout_object_means_no_timeout():
    world = World(immediate={"now": 0})
    sock = create_connection(
        ("d-party.net", 443), socket._GLOBAL_DEFAULT_TIMEOUT, None, getaddrinfo=lambda *a, **k: [info(V4, "now")],
        socket_factory=world.factory, select=world.select, clock=world.clock,
    )  # fmt: skip
    assert sock.timeout is None
