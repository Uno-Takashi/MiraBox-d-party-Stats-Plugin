"""A small MiraBox Stream Dock plugin runtime: WebSocket connection, event dispatch, action base class, logging.

Derived from the MiraboxSpace StreamDock-Plugin-SDK (Python template, MIT licence; the notice is in
THIRD_PARTY_NOTICES.md), by way of the Stream Dock skill's template. Changes: actions come from an explicit
factory (PyInstaller sees every module), the action learns its controller ("Keypad" / "Knob") from willAppear,
every handler is wrapped so one failure cannot close the connection, sends are serialised, plugin-wide events
(systemDidWakeUp, upstream) reach a callback, and `stopped` is set however the connection ends.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from typing import Any

import websocket

log = logging.getLogger("d-party-stats")
LOG_DIR_ENV = "PLUGIN_LOG_DIR"

# Events whose handler receives the payload, by method name on the action.
INPUT_EVENTS = {
    "keyDown": "on_key_down",
    "keyUp": "on_key_up",
    "dialDown": "on_dial_down",
    "dialUp": "on_dial_up",
    "dialRotate": "on_dial_rotate",
    "touchTap": "on_touch_tap",
    "sendToPlugin": "on_send_to_plugin",
}


def app_dir() -> str:
    """The folder of the executable when packaged, else the repository root (where main.py is)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    root = os.path.abspath(__file__)
    for _ in range(5):  # streamdock, adapters, dparty_stats, src: the repository root
        root = os.path.dirname(root)
    return root


def setup_logging(level: int = logging.INFO) -> None:
    """Log to logs/plugin.log next to the executable (or in PLUGIN_LOG_DIR), and to stderr when there is one."""
    log.setLevel(level)
    if log.handlers:
        return
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    if sys.stderr is not None:  # a windowed (console=False) executable has no stderr
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        log.addHandler(console)
    try:
        folder = os.environ.get(LOG_DIR_ENV) or os.path.join(app_dir(), "logs")
        os.makedirs(folder, exist_ok=True)
        file = RotatingFileHandler(
            os.path.join(folder, "plugin.log"), maxBytes=1_000_000, backupCount=2, encoding="utf-8"
        )
        file.setFormatter(formatter)
        log.addHandler(file)
    except OSError as e:
        log.warning("no log file: %s", type(e).__name__)  # the message would hold the folder's path


class Logger:
    """The Log port on top of the module's logger."""

    def info(self, message: str) -> None:
        log.info(message)

    def warning(self, message: str) -> None:
        log.warning(message)

    def error(self, message: str) -> None:
        log.error(message)


class Action:
    """One placed instance of an action (one key or knob). Stream Dock identifies it by `context`.

    Subclasses override the on_* handlers they need. The runtime sets `controller`, `width` and `height` right
    after construction and then calls `on_appeared()`.
    """

    def __init__(self, action: str, context: str, settings: dict, plugin: Plugin):
        self.action = action
        self.context = context
        self.settings = dict(settings or {})
        self.plugin = plugin
        self.controller: str | None = None
        self.width: int | None = None
        self.height: int | None = None
        self._last_image: str | None = None
        self._image_lock = threading.Lock()

    # --- lifecycle (override as needed) ---
    def on_appeared(self) -> None: ...
    def on_will_disappear(self) -> None: ...

    def on_delete(self) -> None:
        self.on_will_disappear()

    def on_did_receive_settings(self, settings: dict) -> None:
        self.settings = dict(settings or {})

    # --- input (override as needed) ---
    def on_key_down(self, payload: dict) -> None: ...
    def on_key_up(self, payload: dict) -> None: ...
    def on_dial_down(self, payload: dict) -> None: ...
    def on_dial_up(self, payload: dict) -> None: ...
    def on_dial_rotate(self, payload: dict) -> None: ...

    def on_touch_tap(self, payload: dict) -> None:
        self.on_dial_up(payload)  # the N4 Pro screen above a knob (upstream): same as pressing the knob

    def on_send_to_plugin(self, payload: dict) -> None: ...

    # --- output ---
    @property
    def is_knob(self) -> bool:
        return self.controller == "Knob"

    def set_image(self, data_url: str) -> bool:
        """Send a picture (a PNG data URL). Skips a picture identical to the last one; returns whether it sent."""
        with self._image_lock:
            if data_url == self._last_image:
                return False
            self._last_image = data_url
        self.plugin.send({"event": "setImage", "context": self.context, "payload": {"target": 0, "image": data_url}})
        return True

    def set_title(self, title: str) -> None:
        self.plugin.send({"event": "setTitle", "context": self.context, "payload": {"title": title, "target": 0}})

    def set_settings(self, settings: dict) -> None:
        self.settings = dict(settings)
        self.plugin.send({"event": "setSettings", "context": self.context, "payload": self.settings})

    def show_alert(self) -> None:
        self.plugin.send({"event": "showAlert", "context": self.context})


ActionFactory = Callable[[str, str, dict, "Plugin"], Action | None]


class Plugin:
    """The connection to Stream Dock and the routing of its events to one Action per context."""

    def __init__(
        self,
        port: int,
        plugin_uuid: str,
        register_event: str,
        create_action: ActionFactory,
        on_wake: Callable[[], None] | None = None,
    ):
        self.plugin_uuid = plugin_uuid
        self.register_event = register_event
        self.actions: dict[str, Action] = {}
        self.stopped = threading.Event()
        self._create_action = create_action
        self._on_wake = on_wake
        self._send_lock = threading.Lock()
        self.ws = websocket.WebSocketApp(
            f"ws://127.0.0.1:{port}",
            on_open=self._on_open,
            on_message=lambda ws, message: self.handle(message),
            on_error=lambda ws, error: self._on_error(error),
            on_close=lambda ws, code, reason: self.stopped.set(),
        )

    def start(self) -> None:
        """Connect on a daemon thread; `stopped` is set when the connection ends, however it ends."""
        threading.Thread(target=self._run, daemon=True, name="stream-dock").start()

    def _run(self) -> None:
        try:
            self.ws.run_forever()
        finally:
            self.stopped.set()

    @staticmethod
    def _on_error(error: object) -> None:
        # websocket-client reports Stream Dock's normal close (code 1000) here too: that is not an error
        if getattr(error, "status_code", None) == 1000 or "closed normally" in str(error):
            log.info("Stream Dock closed the connection")
        else:
            log.error("WebSocket error: %s", type(error).__name__)

    def _on_open(self, ws: Any) -> None:
        log.info("connected to Stream Dock")
        self.send({"event": self.register_event, "uuid": self.plugin_uuid})

    def send(self, message: dict) -> None:
        """Send one message; safe from any thread."""
        text = json.dumps(message)
        with self._send_lock:
            try:
                self.ws.send(text)
            except Exception as e:  # closed or not yet open: drop it, the next redraw sends again
                log.warning("cannot send %s: %s", message.get("event"), type(e).__name__)

    def handle(self, text: str) -> None:
        """Dispatch one message from Stream Dock. Never raises."""
        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except ValueError:
            log.error("a message from Stream Dock is not a JSON object")
            return
        event = data.get("event")
        context = data.get("context")
        payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
        action = self.actions.get(context)
        try:
            if event == "willAppear":
                if action is None:
                    self._appear(data, context, payload)
            elif event == "willDisappear" and action:
                del self.actions[context]
                action.on_will_disappear()
            elif event == "deleteAction" and action:
                self.actions.pop(context, None)
                action.on_delete()
            elif event == "didReceiveSettings" and action:
                action.on_did_receive_settings(payload.get("settings") or {})
            elif event in INPUT_EVENTS and action:
                getattr(action, INPUT_EVENTS[event])(payload)
            elif event == "systemDidWakeUp" and self._on_wake:
                self._on_wake()
        except Exception as e:
            log.error("%s on %s failed: %r", event, context, e)

    def _appear(self, data: dict, context: str, payload: dict) -> None:
        action = self._create_action(data.get("action", ""), context, payload.get("settings") or {}, self)
        if action is None:
            log.error("unknown action %r", data.get("action"))
            return
        action.controller = payload.get("controller")
        action.width = payload.get("width")
        action.height = payload.get("height")
        self.actions[context] = action
        action.on_appeared()
