"""Render the README's pictures (docs/images) from the simulator, exactly as the plugin draws them.

    uv run python scripts/screenshots.py            # write docs/images/*.png
    uv run python scripts/screenshots.py --check    # exit 1 when docs/images is not what the code draws now

Everything runs in this process: the simulator (invented figures, no network) read through the real scheduler on a
fixed clock (so ages do not change from run to run), the real presenter and renderer. CI regenerates the pictures
and fails when they differ from the committed ones.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image  # noqa: E402

from dparty_stats.adapters.dparty.simulator import SimulatedDParty  # noqa: E402
from dparty_stats.adapters.render.pictures import render as draw  # noqa: E402
from dparty_stats.application.ports import Fetched, FetchFailed  # noqa: E402
from dparty_stats.application.presenter import present  # noqa: E402
from dparty_stats.application.scheduler import SETTLE, Scheduler  # noqa: E402
from dparty_stats.domain import controls  # noqa: E402

OUT = ROOT / "docs" / "images"
GAP = 8
BACKGROUND = (32, 33, 36)
THEMES = ("mono", "red")
TODAY = dt.date(2026, 12, 24)

KEYS = [("live", {}), ("live", {"show": "users"}), ("totals", {}), ("totals", {"metric": "reactions", "days": "7"}),
        ("trend", {}), ("trend", {"series": "rooms", "window": "30"})]  # fmt: skip
KNOBS = [("live", {}), ("totals", {}), ("totals", {"days": "7"}), ("trend", {}), ("trend", {"window": "30"}),
         ("trend", {"series": "rooms"})]  # fmt: skip


class FixedClock:
    def __init__(self) -> None:
        self.t = 1000.0

    def monotonic(self) -> float:
        return self.t

    def now(self) -> dt.datetime:  # moves with monotonic(): ages count the wall clock
        return dt.datetime(2026, 12, 24, 3, 0, tzinfo=dt.UTC) + dt.timedelta(seconds=self.t - 1000.0)

    def wait(self, event: threading.Event, seconds: float) -> bool:
        return event.is_set()


class NullLog:
    def info(self, message: str) -> None: ...
    def warning(self, message: str) -> None: ...
    def error(self, message: str) -> None: ...


class Source:
    """The simulator on a fixed day and minute, or failing (for the stale and offline pictures)."""

    def __init__(self) -> None:
        self.simulator = SimulatedDParty(minute=lambda: 2)
        self.failing = False

    def fetch(self, resource, etag, last_modified) -> Fetched:
        if self.failing:
            raise FetchFailed("offline")
        fetched = self.simulator.fetch(resource, etag, last_modified)
        if resource.kind == "series":  # the simulator's series end today: pin them to a fixed day
            shift = TODAY - fetched.reading.days[-1][0]
            days = tuple((day + shift, count) for day, count in fetched.reading.days)
            fetched = Fetched(type(fetched.reading)(days))
        return fetched


def picture(kind: str, settings: dict, controller: str, theme: str = "mono", state: str = "ok") -> Image.Image:
    source, clock = Source(), FixedClock()
    scheduler = Scheduler(source, clock, NullLog())
    chosen = controls.read_settings({**settings, "theme": theme})
    scheduler.subscribe("shot", controls.resources(kind, controller, chosen), lambda: None)
    clock.t += SETTLE
    if state == "offline":
        source.failing = True
    while scheduler.run_once():
        pass
    if state == "stale":
        source.failing = True
        clock.t += 180
        while scheduler.run_once():
            pass
    return draw(present(kind, controller, chosen, scheduler.view))


def sheet(images: list[Image.Image], columns: int) -> Image.Image:
    w, h = images[0].size
    rows = (len(images) + columns - 1) // columns
    out = Image.new("RGB", (columns * w + (columns + 1) * GAP, rows * h + (rows + 1) * GAP), BACKGROUND)
    for i, img in enumerate(images):
        out.paste(img, (GAP + (i % columns) * (w + GAP), GAP + (i // columns) * (h + GAP)))
    return out


def render() -> dict[str, Image.Image]:
    found: dict[str, Image.Image] = {}
    for theme in THEMES:
        found[f"keys-{theme}.png"] = sheet([picture(k, s, "Keypad", theme) for k, s in KEYS], 6)
        found[f"knobs-{theme}.png"] = sheet([picture(k, s, "Knob", theme) for k, s in KNOBS], 3)
    states = [
        picture(k, {}, "Knob", "red", state) for state in ("stale", "offline") for k in ("live", "totals", "trend")
    ]
    found["knob-states.png"] = sheet(states, 3)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with docs/images instead of writing")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    images = render()
    if args.check:
        stale = []
        with tempfile.TemporaryDirectory() as tmp:
            for name, img in images.items():
                img.save(Path(tmp) / name, optimize=False)
                current = args.out / name
                if not current.is_file() or current.read_bytes() != (Path(tmp) / name).read_bytes():
                    stale.append(name)
        if stale:
            print(f"out of date in {args.out}: {', '.join(stale)} (run scripts/screenshots.py)", file=sys.stderr)
            return 1
        print("docs/images is up to date")
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    for name, img in images.items():
        img.save(args.out / name, optimize=False)
        print(f"wrote {args.out / name} {img.size[0]}x{img.size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
