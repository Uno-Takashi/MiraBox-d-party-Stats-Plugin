"""Per-action rules (data-model.md Settings, Control, States): which resources a control needs, how a knob turn
changes its settings, which page a press opens and which state its picture shows."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from . import stats
from .stats import PERIODS, WINDOWS, Resource

ACTIONS = ("live", "totals", "trend")
SHOW = ("both", "users", "rooms")
METRICS = ("users", "rooms", "reactions")
SERIES = ("entries", "rooms")
THEMES = ("mono", "red")
STATS_PAGE = "https://d-party.net/stats"

_DIGITS = re.compile(r"[0-9]{1,4}")


@dataclass(frozen=True)
class Settings:
    show: str = "both"  # live keys
    metric: str = "users"  # totals keys
    days: int = 365  # totals
    series: str = "entries"  # trend
    window: int = 7  # trend
    theme: str = "mono"


DEFAULTS = Settings()


def _choice(raw: Mapping, key: str, allowed: tuple[str, ...]) -> str:
    value = raw.get(key)
    return value if isinstance(value, str) and value in allowed else getattr(DEFAULTS, key)


def _number(raw: Mapping, key: str, allowed: tuple[int, ...]) -> int:
    value = raw.get(key)
    if isinstance(value, str) and _DIGITS.fullmatch(value):
        value = int(value)
    return value if type(value) is int and value in allowed else getattr(DEFAULTS, key)


def read_settings(raw: Mapping) -> Settings:
    """Settings from Stream Dock (the property inspector saves strings); anything invalid becomes the default."""
    return Settings(
        show=_choice(raw, "show", SHOW),
        metric=_choice(raw, "metric", METRICS),
        days=_number(raw, "days", PERIODS),
        series=_choice(raw, "series", SERIES),
        window=_number(raw, "window", WINDOWS),
        theme=_choice(raw, "theme", THEMES),
    )


def settings_to_save(raw: Mapping, settings: Settings) -> dict:
    """The settings object to save after a knob turn: the raw object with `days` and `window` brought up to date, as
    the strings the property inspector writes."""
    saved = dict(raw)
    for key in ("days", "window"):
        if key in saved or getattr(settings, key) != getattr(DEFAULTS, key):
            saved[key] = str(getattr(settings, key))
    return saved


def resources(action: str, controller: str | None, settings: Settings) -> list[Resource]:
    knob = controller == "Knob"
    if action == "live":
        if knob or settings.show == "both":
            return [stats.USER_ALIVE, stats.ROOM_ALIVE]
        return [stats.USER_ALIVE if settings.show == "users" else stats.ROOM_ALIVE]
    if action == "totals":
        by_metric = {
            "users": stats.user_all(settings.days),
            "rooms": stats.room_all(settings.days),
            "reactions": stats.reaction_all(settings.days),
        }
        return list(by_metric.values()) if knob else [by_metric[settings.metric]]
    if action == "trend":
        return [stats.ENTRIES_PER_DAY if settings.series == "entries" else stats.ROOMS_PER_DAY]
    return []


def turn(action: str, settings: Settings, ticks: int) -> Settings:
    """The settings after a knob turn (positive ticks: clockwise); knobs stop at their ends."""
    if action == "totals" and ticks:
        index = min(max(PERIODS.index(settings.days) + ticks, 0), len(PERIODS) - 1)
        return replace(settings, days=PERIODS[index])
    if action == "trend" and ticks:
        return replace(settings, window=WINDOWS[-1] if ticks > 0 else WINDOWS[0])
    return settings


def page(action: str, settings: Settings) -> str:
    if action == "totals":
        return f"{STATS_PAGE}?days={settings.days}"
    if action == "trend":
        return f"{STATS_PAGE}?days={settings.window}"
    return STATS_PAGE


def state(parts: Iterable[tuple[bool, bool]]) -> str:
    """The control's state from (has a reading, last attempt failed) of each resource it needs."""
    parts = list(parts)
    if any(not has and failed for has, failed in parts):
        return "offline"
    if not parts or any(not has for has, _ in parts):
        return "loading"
    if any(failed for _, failed in parts):
        return "stale"
    return "ok"


def bars(counts: tuple[int, ...]) -> tuple[float, ...]:
    """Bar heights from 0 to 1, relative to the largest count."""
    top = max(counts, default=0)
    return tuple(count / top if top else 0.0 for count in counts)
