// Property inspector without dependencies, from the Stream Dock skill's template.
// - Every element with data-setting="name" (and optional data-default) is bound to settings.name; a change saves
//   the whole settings object with setSettings. Values are saved as the strings the selects hold; the plugin
//   checks them.
// - Elements with data-action="live" / "totals" / "trend" show only for that action, and those with
//   data-controller="Keypad" / "Knob" only for that placement.
"use strict";

let socket = null;
let inspectorUUID = null;
let actionName = null;
let controller = null;
let settings = {};

function send(message) {
  if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

function fill() {
  document.querySelectorAll("[data-setting]").forEach((element) => {
    const value = settings[element.dataset.setting];
    element.value = value === undefined || value === "" ? element.dataset.default || "" : String(value);
    if (element.value === "") element.value = element.dataset.default || ""; // a value the select does not offer
  });
  document.querySelectorAll("[data-action], [data-controller]").forEach((element) => {
    const wrongAction = element.dataset.action && actionName !== null && element.dataset.action !== actionName;
    const wrongPlace = element.dataset.controller && controller !== null && element.dataset.controller !== controller;
    element.hidden = Boolean(wrongAction || wrongPlace);
  });
}

function save(element) {
  settings = { ...settings, [element.dataset.setting]: element.value };
  send({ event: "setSettings", context: inspectorUUID, payload: settings });
}

// Stream Dock calls this when the property inspector opens (the name is kept for Elgato compatibility).
// eslint-disable-next-line no-unused-vars
function connectElgatoStreamDeckSocket(port, uuid, registerEvent, appInfo, actionInfo) {
  inspectorUUID = uuid;
  try {
    const info = JSON.parse(actionInfo);
    actionName = (info.action || "").split(".").pop() || null;
    settings = (info.payload && info.payload.settings) || {};
    controller = (info.payload && info.payload.controller) || null;
  } catch (e) {
    settings = {};
  }
  fill();
  socket = new WebSocket("ws://127.0.0.1:" + port);
  socket.onopen = () => {
    send({ event: registerEvent, uuid: uuid });
    send({ event: "getSettings", context: uuid });
  };
  socket.onmessage = (message) => {
    const data = JSON.parse(message.data);
    if (data.event === "didReceiveSettings") {
      settings = (data.payload && data.payload.settings) || {};
      fill();
    }
  };
}

document.addEventListener("change", (event) => {
  if (event.target.dataset && event.target.dataset.setting) save(event.target);
});
