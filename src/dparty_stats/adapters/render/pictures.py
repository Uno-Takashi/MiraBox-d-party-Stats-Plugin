"""Pictures for keys (144x144) and knob segments (176x112) from plain view models (design.md, layout A).

The models are dictionaries built by the presenter; this module imports neither the domain nor the application.
Everything is drawn at twice the size with Pillow's built-in font and scaled down; text is ASCII only. A figure
arrives as candidates from longest to shortest: the first that fits is drawn.
"""

from __future__ import annotations

import base64
import io
from collections.abc import Mapping, Sequence
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

S = 2  # supersampling factor

THEMES: dict[str, dict[str, str]] = {
    "mono": {
        "bg": "#000000", "fg": "#ffffff", "cap": "#ffffff", "dim": "#3c3c3c", "bar": "#8a8a8a",
        "accent": "#ffffff", "faded": "#5a5a5a", "warn": "#ffffff", "off": "#6e6e6e",
    },
    "red": {
        "bg": "#000000", "fg": "#ffffff", "cap": "#ffffff", "dim": "#3a1416", "bar": "#8a8a8a",
        "accent": "#fb2c36", "faded": "#5a5a5a", "warn": "#f5a623", "off": "#6e6e6e",
    },
}  # fmt: skip

_ANCHORS = {"start": "ls", "middle": "ms", "end": "rs"}


def check_ascii(text: str) -> None:
    if not text.isascii():
        raise ValueError("pictures draw ASCII text only (Pillow's built-in font)")


@lru_cache(maxsize=64)
def _font(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size * S)


def width(text: str, size: float) -> float:
    return _font(size).getlength(text) / S


def fit(candidates: Sequence[str], size: float, max_width: float, min_size: float) -> tuple[str, float]:
    """The first candidate that fits `max_width` at `size`; else shrink the shortest down to `min_size`."""
    for text in candidates:
        if width(text, size) <= max_width:
            return text, size
    text = candidates[-1]
    while size > min_size and width(text, size) > max_width:
        size -= 1
    return text, max(size, min_size)


class _Canvas:
    def __init__(self, w: int, h: int, theme: Mapping[str, str]):
        self.w, self.h, self.c = w, h, theme
        self.image = Image.new("RGB", (w * S, h * S), theme["bg"])
        self.draw = ImageDraw.Draw(self.image)

    def text(self, x: float, y: float, text: str, size: float, colour: str, anchor: str = "start") -> None:
        if not text:
            return
        check_ascii(text)
        self.draw.text((x * S, y * S), text, font=_font(size), fill=colour, anchor=_ANCHORS[anchor])

    def rect(self, x: float, y: float, w: float, h: float, colour: str) -> None:
        self.draw.rectangle((x * S, y * S, (x + w) * S - 1, (y + h) * S - 1), fill=colour)

    def dot(self, cx: float, cy: float, r: float, colour: str) -> None:
        self.draw.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), fill=colour)

    def done(self) -> Image.Image:
        return self.image.resize((self.w, self.h), Image.Resampling.LANCZOS)


def _value_colour(m: Mapping, c: Mapping[str, str]) -> str:
    return c["faded"] if m["state"] in ("stale", "offline") else c["fg"]


def _note(m: Mapping, c: Mapping[str, str]) -> tuple[str, str]:
    return m.get("note", ""), (c["warn"] if m["state"] == "stale" else c["off"])


def _live_header(cv: _Canvas, m: Mapping, x: float, y: float, right: float) -> None:
    c = cv.c
    cv.dot(x, y - 5, 5, c["accent"] if m["state"] == "ok" else c["faded"])
    cv.text(x + 11, y, "LIVE", 14, c["cap"])
    note, colour = _note(m, c)
    cv.text(right, y, note, 12, colour, "end")


def _live_knob(cv: _Canvas, m: Mapping) -> None:
    c, v = cv.c, _value_colour(m, cv.c)
    _live_header(cv, m, 22, 27, 160)
    for x, key, caption in ((48, "users", "users"), (128, "rooms", "rooms")):
        text, size = fit(m[key], 34, 72, 18)
        cv.text(x, 76, text, size, v, "middle")
        cv.text(x, 98, caption, 13, c["cap"], "middle")
    cv.rect(87, 48, 2, 52, c["dim"])


def _live_key(cv: _Canvas, m: Mapping) -> None:
    c, v = cv.c, _value_colour(m, cv.c)
    _live_header(cv, m, 20, 25, 132)
    if m["show"] == "both":
        for y, key in ((72, "users"), (120, "rooms")):
            text, size = fit(m[key], 34, 72, 18)
            cv.text(18, y, text, size, v)
            cv.text(132, y, key, 13, c["cap"], "end")
    else:
        key = m["show"]
        text, size = fit(m[key], 48, 120, 20)
        cv.text(72, 92, text, size, v, "middle")
        cv.text(72, 122, key, 14, c["cap"], "middle")


def _period_header(cv: _Canvas, m: Mapping, right: float) -> None:
    c = cv.c
    cv.text(18, 27, m["period_label"], 15, c["cap"])
    note, colour = _note(m, c)
    if note:
        cv.text(right, 27, note, 12, colour, "end")
    elif "period_index" in m:
        for i in range(4):
            cv.dot(124 + i * 12, 22, 3.5, c["accent"] if i == m["period_index"] else c["dim"])


def _totals_knob(cv: _Canvas, m: Mapping) -> None:
    c, v = cv.c, _value_colour(m, cv.c)
    _period_header(cv, m, 160)
    for i, (caption, key) in enumerate((("USERS", "users"), ("ROOMS", "rooms"), ("REACTIONS", "reactions"))):
        y = 56 + i * 23
        cv.text(18, y, caption, 12, c["cap"])
        room = 160 - (18 + width(caption, 12) + 8)
        text, size = fit(m[key], 20, room, 14)
        cv.text(160, y + 1, text, size, v, "end")


def _totals_key(cv: _Canvas, m: Mapping) -> None:
    c, v = cv.c, _value_colour(m, cv.c)
    cv.text(18, 27, m["period_label"], 14, c["cap"])
    note, colour = _note(m, c)
    cv.text(132, 46, note, 12, colour, "end")
    text, size = fit(m["value"], 34, 120, 18)
    cv.text(72, 92, text, size, v, "middle")
    cv.text(72, 122, m["metric_label"], 14, c["cap"], "middle")


def _bars(cv: _Canvas, m: Mapping, x0: float, x1: float, base: float, hmax: float) -> None:
    c, bars = cv.c, m["bars"]
    count = len(bars) if bars else int(m["window_short"].rstrip("D"))
    step = (x1 - x0) / count
    if not bars:
        for i in range(count):
            cv.rect(x0 + i * step + step * 0.15, base - 2, step * 0.7, 2, c["dim"])
        return
    for i, height in enumerate(bars):
        last = i == count - 1
        colour = c["faded"] if m["state"] == "stale" else (c["accent"] if last else c["bar"])
        h = max(2.0, hmax * height)
        cv.rect(x0 + i * step + step * 0.15, base - h, max(1.5, step * 0.7), h, colour)


def _trend_knob(cv: _Canvas, m: Mapping) -> None:
    c, v = cv.c, _value_colour(m, cv.c)
    cv.text(18, 27, m["series_label"], 14, c["cap"])
    cv.text(18, 44, m["window_label"], 12, c["cap"])
    note, colour = _note(m, c)
    if note:
        cv.text(160, 27, note, 12, colour, "end")
    else:
        text, size, caption_end = trend_today(m)
        cv.text(160, 40, text, size, v, "end")
        cv.text(caption_end, 40, "today", 12, c["cap"], "end")
    _bars(cv, m, 18, 158, 100, 46)


TODAY_GAP = 8  # between today's figure and its caption
LABEL_GAP = 6  # between the window label and the caption


def trend_today(m: Mapping) -> tuple[str, float, float]:
    """Today's figure on the trend knob, fitted so that its "today" caption clears the window label on its left:
    (text, size, right edge of the caption)."""
    room = 160 - TODAY_GAP - width("today", 12) - (18 + width(m["window_label"], 12) + LABEL_GAP)
    text, size = fit(m["today"], 26, room, 12)
    return text, size, 160 - width(text, size) - TODAY_GAP


def _trend_key(cv: _Canvas, m: Mapping) -> None:
    c, v = cv.c, _value_colour(m, cv.c)
    cv.text(18, 27, m["series_label"], 14, c["cap"])
    note, colour = _note(m, c)
    cv.text(126, 27, note or m["window_short"], 12, colour if note else c["cap"], "end")
    text, size = fit(m["today"], 34, 76, 18)
    cv.text(18, 74, text, size, v)
    cv.text(126, 74, "today", 12, c["cap"], "end")
    _bars(cv, m, 18, 128, 124, 38)


_LAYOUTS = {
    "live-knob": _live_knob,
    "live-key": _live_key,
    "totals-knob": _totals_knob,
    "totals-key": _totals_key,
    "trend-knob": _trend_knob,
    "trend-key": _trend_key,
}


def render(model: Mapping) -> Image.Image:
    kind = model.get("kind")
    if kind not in _LAYOUTS:
        raise ValueError(f"no picture for {kind!r}")
    theme = THEMES.get(model.get("theme", "mono"), THEMES["mono"])
    canvas = _Canvas(176, 112, theme) if kind.endswith("knob") else _Canvas(144, 144, theme)
    _LAYOUTS[kind](canvas, model)
    return canvas.done()


def picture(model: Mapping) -> str:
    """The picture as a PNG data URL for setImage."""
    buffer = io.BytesIO()
    render(model).save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
