"""The dependency rule of the layers, checked on the source: inner layers never import outer ones.

domain  <-  application  <-  adapters  <-  composition root (dparty_stats.main)

- domain imports only a few standard modules (pure: no I/O, threads, clocks, HTTP, pictures or sockets)
- application imports the domain and the standard library (plus threading), never an adapter, urllib, PIL or
  websocket
- render takes plain view models: it imports neither the domain nor the application
- the d-party and system adapters do not import the Stream Dock or render adapters, nor PIL or websocket
- urllib and certifi only in the d-party client, webbrowser only in the browser adapter
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "dparty_stats"
DOMAIN_STDLIB = {
    "__future__",
    "collections",
    "dataclasses",
    "datetime",
    "email",
    "enum",
    "json",
    "math",
    "re",
    "typing",
}
APPLICATION_STDLIB = DOMAIN_STDLIB | {"contextlib", "threading"}
THIRD_PARTY = {
    "PIL",
    "websocket",
    "websockets",
    "certifi",
    "urllib",
    "http",
    "socket",
    "ssl",
    "webbrowser",
    "time",
    "os",
}
SOURCES = ("dparty", "system")


def module_name(path: Path) -> str:
    parts = path.relative_to(PACKAGE.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def imports(path: Path) -> set[str]:
    """Absolute names of everything a module imports (relative imports resolved)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    package = module_name(path) if path.name == "__init__.py" else module_name(path).rpartition(".")[0]
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")
                base = base[: len(base) - node.level + 1]
                name = ".".join(base + ([node.module] if node.module else []))
            else:
                name = node.module or ""
            found.add(name)
            found |= {f"{name}.{a.name}" for a in node.names}
    return found


MODULES = sorted(PACKAGE.rglob("*.py"))


def layer(name: str) -> str:
    parts = name.split(".")
    return parts[1] if len(parts) > 1 else "root"


def adapter(name: str) -> str:
    parts = name.split(".")
    return parts[2] if len(parts) > 2 and parts[1] == "adapters" else ""


def top(name: str) -> str:
    return name.split(".")[0]


def test_every_module_is_seen():
    names = {module_name(p) for p in MODULES}
    assert {"dparty_stats.domain.gate", "dparty_stats.application.scheduler", "dparty_stats.main"} <= names
    assert {"dparty_stats.adapters.dparty.client", "dparty_stats.adapters.render.pictures"} <= names


@pytest.mark.parametrize("path", MODULES, ids=lambda p: module_name(p))
def test_dependency_rule(path):
    name = module_name(path)
    used = imports(path)
    ours = {u for u in used if top(u) == "dparty_stats"}
    others = {top(u) for u in used if top(u) != "dparty_stats"}
    if layer(name) == "domain":
        assert all(layer(u) == "domain" for u in ours), ours
        assert others <= DOMAIN_STDLIB, others - DOMAIN_STDLIB
    elif layer(name) == "application":
        assert all(layer(u) in ("domain", "application") for u in ours), ours
        assert others <= APPLICATION_STDLIB, others - APPLICATION_STDLIB
    elif adapter(name) == "render":
        assert not {u for u in ours if layer(u) in ("domain", "application")}, ours
    elif adapter(name) in SOURCES:
        assert not {u for u in ours if adapter(u) in ("streamdock", "render")}, ours
        assert not others & {"PIL", "websocket", "websockets"}, others


@pytest.mark.parametrize("path", MODULES, ids=lambda p: module_name(p))
def test_inner_layers_use_no_io_library(path):
    if layer(module_name(path)) in ("domain", "application"):
        assert not {top(u) for u in imports(path)} & THIRD_PARTY


def _users(library: str) -> set[str]:
    return {module_name(p) for p in MODULES if library in {top(u) for u in imports(p)}}


def test_libraries_stay_in_their_adapters():
    assert _users("urllib") <= {"dparty_stats.adapters.dparty.client", "dparty_stats.adapters.system.browser"}
    assert _users("certifi") == {"dparty_stats.adapters.dparty.client"}
    assert _users("webbrowser") == {"dparty_stats.adapters.system.browser"}
    assert _users("PIL") <= {m for m in _users("PIL") if ".adapters.render." in m}


def test_the_checker_resolves_relative_imports():
    used = imports(PACKAGE / "application" / "scheduler.py")
    assert "dparty_stats.domain.backoff" in used and "dparty_stats.application.ports" in used
