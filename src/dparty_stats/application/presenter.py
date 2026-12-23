"""Readings and settings into view models: plain dictionaries the renderer draws (data-model.md View models).

Figures arrive formatted as candidates from longest to shortest; ASCII text only.
"""

from __future__ import annotations

from collections.abc import Callable

from ..domain import controls
from ..domain.backoff import INTERVAL
from ..domain.controls import Settings
from ..domain.stats import PERIODS, Count, Resource, Series
from ..domain.text import age, figure
from .scheduler import View

ViewOf = Callable[[Resource], View]
STALE_AFTER = 2 * INTERVAL  # a reading older than this is drawn stale (a control back after a long hide, say)


def _count(view: View) -> tuple[str, ...]:
    return figure(view.reading.value if isinstance(view.reading, Count) else None)


def _common(settings: Settings, needed: list[View]) -> dict:
    old = [v.age is not None and v.age > STALE_AFTER for v in needed]
    state = controls.state((v.reading is not None, v.failed or late) for v, late in zip(needed, old, strict=True))
    note = ""
    if state == "offline":
        note = "OFFLINE"
    elif state == "stale":
        note = age(max(v.age for v in needed if v.age is not None))
    return {"state": state, "note": note, "theme": settings.theme}


def present(action: str, controller: str | None, settings: Settings, view_of: ViewOf) -> dict:
    knob = controller == "Knob"
    needed = controls.resources(action, controller, settings)
    views = {r.key: view_of(r) for r in needed}
    common = _common(settings, list(views.values()))
    if action == "live":
        empty = View(None, False, None)
        users, rooms = (_count(views.get(key, empty)) for key in ("user-alive", "room-alive"))
        if knob:
            return {"kind": "live-knob", "users": users, "rooms": rooms, **common}
        return {"kind": "live-key", "show": settings.show, "users": users, "rooms": rooms, **common}
    if action == "totals":
        label = "1 DAY" if settings.days == 1 else f"{settings.days} DAYS"
        if knob:
            users, rooms, reactions = (_count(views[r.key]) for r in needed)
            return {
                "kind": "totals-knob",
                "period_label": label,
                "period_index": PERIODS.index(settings.days),
                "users": users,
                "rooms": rooms,
                "reactions": reactions,
                **common,
            }
        value = _count(views[needed[0].key])
        return {"kind": "totals-key", "period_label": label, "metric_label": settings.metric, "value": value, **common}
    if action == "trend":
        reading = views[needed[0].key].reading
        series = reading if isinstance(reading, Series) else None
        bars = None if series is None else tuple(round(b, 4) for b in controls.bars(series.window(settings.window)))
        return {
            "kind": "trend-knob" if knob else "trend-key",
            "series_label": settings.series.upper(),
            "window_label": f"{settings.window} DAYS",
            "window_short": f"{settings.window}D",
            "today": figure(series.today if series else None),
            "bars": bars,
            **common,
        }
    raise ValueError(f"unknown action {action!r}")
