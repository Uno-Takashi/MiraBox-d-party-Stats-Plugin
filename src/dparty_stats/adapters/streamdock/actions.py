"""The plugin's actions (live, totals, trend) on keys and knobs (contracts/streamdock.md).

One class serves all three: the last segment of the action UUID picks the rules in domain/controls.py. A control
subscribes to the resources it needs while it is visible; the scheduler tells it after each read, and it redraws
only when its view model changed.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from ...application.ports import Browser, Log
from ...application.presenter import present
from ...application.scheduler import Scheduler
from ...domain import controls
from ..render.pictures import picture as render_picture
from .runtime import Action, Plugin


@dataclass
class Services:
    scheduler: Scheduler
    browser: Browser
    log: Log
    picture: Callable[[Mapping], str] = render_picture

    def refresh(self, actions: Iterable[StatsAction]) -> None:
        """Redraw every control (the age of stale figures moves on); unchanged pictures are not sent."""
        for action in actions:
            try:
                action.redraw()
            except Exception as e:  # one broken control must not stop the others
                self.log.error(f"refresh of {action.context} failed: {e!r}")


class StatsAction(Action):
    def __init__(self, action: str, context: str, settings: dict, plugin: Plugin, services: Services):
        super().__init__(action, context, settings, plugin)
        self.kind = action.rsplit(".", 1)[-1]
        self.services = services
        self._visible = False
        self._model: dict | None = None
        self._draw_lock = threading.Lock()

    # --- lifecycle ---
    def on_appeared(self) -> None:
        self._visible = True
        self.set_title("")
        self._subscribe()
        self.redraw()

    def on_will_disappear(self) -> None:
        with self._draw_lock:  # a redraw already running on another thread finishes before the control is hidden
            self._visible = False
        self.services.scheduler.unsubscribe(self.context)

    def on_did_receive_settings(self, settings: dict) -> None:
        super().on_did_receive_settings(settings)
        self._subscribe()
        self.redraw()

    # --- input ---
    def on_key_up(self, payload: dict) -> None:
        self._open()

    def on_dial_up(self, payload: dict) -> None:
        self._open()

    def on_dial_rotate(self, payload: dict) -> None:
        ticks = payload.get("ticks")
        if type(ticks) is not int:
            return
        current = controls.read_settings(self.settings)
        turned = controls.turn(self.kind, current, ticks)
        if turned == current:
            return
        self.set_settings(controls.settings_to_save(self.settings, turned))
        self._subscribe()
        self.redraw()

    # --- drawing ---
    def redraw(self) -> None:
        """Draw the current state; skips the picture when the view model has not changed."""
        with self._draw_lock:
            if not self._visible:
                return
            settings = controls.read_settings(self.settings)
            model = present(self.kind, self.controller, settings, self.services.scheduler.view)
            if model == self._model:
                return
            self._model = model
            self.set_image(self.services.picture(model))

    def _subscribe(self) -> None:
        needed = controls.resources(self.kind, self.controller, controls.read_settings(self.settings))
        self.services.scheduler.subscribe(self.context, needed, self.redraw)

    def _open(self) -> None:
        if not self.services.browser.open(controls.page(self.kind, controls.read_settings(self.settings))):
            self.show_alert()


def action_factory(services: Services) -> Callable[[str, str, dict, Plugin], StatsAction | None]:
    def create(action: str, context: str, settings: dict, plugin: Plugin) -> StatsAction | None:
        if action.rsplit(".", 1)[-1] not in controls.ACTIONS:
            return None
        return StatsAction(action, context, settings, plugin, services)

    return create
