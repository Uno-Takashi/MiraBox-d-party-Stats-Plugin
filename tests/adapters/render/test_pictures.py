"""Pictures from view models: sizes, states, themes, fitting (design.md, data-model.md View models)."""

from __future__ import annotations

import base64
import io
import itertools

import pytest
from PIL import Image

from dparty_stats.adapters.render import pictures
from dparty_stats.adapters.render.pictures import THEMES, fit, picture, render

RED = (251, 44, 54)
AMBER = (245, 166, 35)


def model(kind: str, state: str = "ok", theme: str = "mono", **overrides) -> dict:
    base = {"state": state, "note": {"stale": "3m ago", "offline": "OFFLINE"}.get(state, ""), "theme": theme}
    dashes = state in ("loading", "offline")
    figures = {
        "live-knob": {"users": ("10",), "rooms": ("6",)},
        "live-key": {"show": "both", "users": ("10",), "rooms": ("6",)},
        "totals-knob": {"period_label": "365 DAYS", "period_index": 3, "users": ("52,827", "52.83k", "52.8k"),
                        "rooms": ("9,214", "9.214k", "9.21k"), "reactions": ("486,301", "486.3k", "486k")},
        "totals-key": {"period_label": "365 DAYS", "metric_label": "users", "value": ("52,827", "52.83k", "52.8k")},
        "trend-knob": {"series_label": "ENTRIES", "window_label": "7 DAYS", "window_short": "7D", "today": ("64",),
                       "bars": (0.56, 0.82, 0.7, 0.51, 0.89, 1.0, 0.37)},
        "trend-key": {"series_label": "ENTRIES", "window_label": "7 DAYS", "window_short": "7D", "today": ("64",),
                      "bars": (0.56, 0.82, 0.7, 0.51, 0.89, 1.0, 0.37)},
    }[kind]  # fmt: skip
    if dashes:
        figures = {
            k: (("--",) if isinstance(v, tuple) and v and isinstance(v[0], str) else v) for k, v in figures.items()
        }
        if "bars" in figures:
            figures["bars"] = None
    return {"kind": kind, **base, **figures, **overrides}


KINDS = ["live-knob", "live-key", "totals-knob", "totals-key", "trend-knob", "trend-key"]
STATES = ["ok", "loading", "stale", "offline"]


@pytest.mark.parametrize(("kind", "state", "theme"), list(itertools.product(KINDS, STATES, THEMES)))
def test_every_picture_has_its_exact_size(kind, state, theme):
    image = render(model(kind, state, theme))
    assert image.size == ((176, 112) if kind.endswith("knob") else (144, 144))
    assert image.mode == "RGB"


def colours(image: Image.Image, box=None) -> set[tuple[int, int, int]]:
    region = image.crop(box) if box else image
    return set(region.get_flattened_data())


def near(colour, target, tolerance=40):
    return all(abs(a - b) <= tolerance for a, b in zip(colour, target, strict=True))


def has(image, target, box=None, tolerance=40):
    return any(near(c, target, tolerance) for c in colours(image, box))


def test_mono_has_no_colour_and_red_has_the_d_party_red():
    mono = render(model("live-knob", "ok", "mono"))
    assert all(max(c) - min(c) <= 8 for c in colours(mono))
    assert has(render(model("live-knob", "ok", "red")), RED, (12, 12, 32, 32))  # the live dot


def test_todays_bar_takes_the_accent():
    image = render(model("trend-knob", "ok", "red"))
    assert has(image, RED, (140, 50, 160, 101))
    assert not has(image, RED, (18, 50, 120, 101))


def test_stale_figures_are_faded_and_the_note_is_amber_in_red():
    image = render(model("live-knob", "stale", "red"))
    assert not has(image, (255, 255, 255), (20, 45, 80, 80), tolerance=60)  # the users figure is grey
    assert has(image, AMBER, (110, 12, 165, 32))


def test_the_period_dots_mark_the_current_period():
    image = render(model("totals-knob", "ok", "red", period_index=0))
    assert has(image, RED, (118, 16, 130, 28))  # the first dot
    assert not has(image, RED, (150, 16, 166, 28))


def test_a_figure_that_does_not_fit_is_shortened():
    text, size = fit(("1,234,567,890", "1.235G", "1.23G"), 34, 60, 20)
    assert text in ("1.235G", "1.23G")
    text, size = fit(("10",), 34, 120, 20)
    assert (text, size) == ("10", 34)
    text, size = fit(("1,234,567,890,123",), 34, 30, 20)
    assert size == 20  # nothing fits: the last candidate at the smallest size


@pytest.mark.parametrize("label", ["7 DAYS", "30 DAYS"])
@pytest.mark.parametrize("today", [("64",), ("1,234", "1.234k", "1.23k"), ("52,827", "52.83k", "52.8k"),
                                   ("999,999,999,999", "1T")])  # fmt: skip
def test_todays_figure_and_caption_clear_the_window_label(label, today):
    m = model("trend-knob", window_label=label, today=today)
    text, size, caption_end = pictures.trend_today(m)
    caption_start = caption_end - pictures.width("today", 12)
    assert caption_start >= 18 + pictures.width(label, 12) + pictures.LABEL_GAP - 0.01
    assert caption_end + pictures.TODAY_GAP + pictures.width(text, size) <= 160.01
    assert render(m).size == (176, 112)


def test_long_figures_still_render_inside_the_picture():
    image = render(model("totals-knob", users=("999,999,999,999", "1T"), rooms=("888,888,888", "889M")))
    assert image.size == (176, 112)


def test_single_figure_live_keys():
    for show in ("users", "rooms"):
        assert render(model("live-key", show=show)).size == (144, 144)


def test_thirty_bars_and_no_bars():
    thirty = tuple(i / 30 for i in range(1, 31))
    assert render(model("trend-knob", bars=thirty, window_short="30D", window_label="30 DAYS")).size == (176, 112)
    assert render(model("trend-key", "loading", window_short="30D")).size == (144, 144)


def test_a_data_url_is_a_png_of_the_same_picture():
    url = picture(model("live-knob"))
    assert url.startswith("data:image/png;base64,")
    image = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
    assert image.format == "PNG" and image.size == (176, 112)


def test_unknown_kinds_and_themes():
    with pytest.raises(ValueError):
        render({"kind": "other", "theme": "mono"})
    assert render(model("live-knob", theme="neon")).size == (176, 112)  # an unknown theme draws mono


def test_the_renderer_draws_ascii_only():
    with pytest.raises(ValueError):
        pictures.check_ascii("caf\u00e9")
    pictures.check_ascii("52,827 users 3m ago --")
