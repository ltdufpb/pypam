// The live screen: windows of pygame, turtle, tkinter and matplotlib, with keyboard, mouse, touch and sound.
import { FrameReader, SOUND_READ, SOUND_WRITTEN } from "./channel.js";
import { Drawing } from "./drawing.js";

const byId = (id) => document.getElementById(id);
const panel = byId("screen"), canvas = byId("screen-canvas"), pad = byId("pad"), hint = byId("screen-hint");
const touchScreen = matchMedia("(pointer: coarse)").matches;

let run = null, source = null, game = null, size = { width: 1, height: 1 }, wantLock = false, gameKeys = [], windowKeys = [], asking = false;
// A phone on its side: the window fills the page, between the two halves of the keys.
const sideways = matchMedia("(orientation: landscape) and (max-height: 520px) and (pointer: coarse)");
const send = (event) => run && globalThis.engine.send(run, event);

// ------------------------------------------------------------------ What is shown

export function openScreen(newRun) { closeScreen(); run = newRun; gameKeys = []; windowKeys = []; asking = false; readGamepads(newRun, "[]"); }

// The last picture of the window stays on the page after the program ends.
export function endScreen() {
  run = null; wantLock = false;
  hint.hidden = true; pad.replaceChildren();
  canvas.style.cursor = "";
  if (document.pointerLockElement === canvas) document.exitPointerLock();
  stopSound();
  arrange();
}

export function closeScreen() {
  endScreen();
  source = game = null; panel.hidden = true;
  setFull(false);
}

// While a window is in use, the student.css hides the rest of the page of a phone on its side, except to answer an input().
export function setAsking(value) { asking = value; arrange(); }
function arrange() { byId("terminal-view").classList.toggle("playing", !!run && !panel.hidden && !asking); }

function open(newSize) {
  size = newSize;
  if (panel.hidden) {
    panel.hidden = false;
    arrange();
    byId("screen-keyboard").hidden = !touchScreen;
    canvas.focus({ preventScroll: true });
    send({ type: "focus" });
    requestAnimationFrame(show);
  }
  fit();
}

function fit() {
  if (panel.hidden) return;
  const area = byId("screen-area"), most = source instanceof Drawing ? 1.6 : Infinity;
  // Lower keys, when their height is what makes the window small.
  pad.classList.remove("pad-low");
  pad.classList.toggle("pad-low", area.clientHeight / size.height < Math.min(area.clientWidth / size.width, most));
  const limit = Math.min(area.clientWidth / size.width, area.clientHeight / size.height, most);
  canvas.style.width = `${Math.max(1, Math.floor(size.width * limit))}px`;
  canvas.style.height = `${Math.max(1, Math.floor(size.height * limit))}px`;
  if (source instanceof Drawing) source.resize(canvas, size, limit);
}
new ResizeObserver(() => requestAnimationFrame(fit)).observe(byId("screen-area"));

function show() {
  if (panel.hidden || !source) return;
  if (source instanceof FrameReader) {
    const image = source.take();
    if (image) canvas.getContext("2d").putImageData(image, 0, 0);
  } else source.draw(canvas);
  requestAnimationFrame(show);
}

// Messages from the program. Returns whether it was one for the screen.
export function screenMessage(message) {
  switch (message.type) {
    case "screen":
      source = game = new FrameReader(run.channel, message.buffers, message.width, message.height);
      canvas.width = message.width; canvas.height = message.height;
      open(message);
      return true;
    case "window":
      if (!(source instanceof Drawing)) { source = new Drawing(); showPad(); }
      source.change(message);
      open({ width: message.width, height: message.height });
      return true;
    case "close": closeWindow(); return true;
    case "keyboard": return true;
    case "title": byId("screen-title").textContent = message.title; return true;
    case "cursor": canvas.style.cursor = message.cursor; return true;
    case "keys":
      if (message.window) windowKeys = message.keys; else gameKeys = message.keys;
      showPad();
      return true;
    case "lock": setLock(message.locked); return true;
    case "fullscreen": setFull(message.on); return true;
    case "sound": startSound(); return true;
  }
  return false;
}

// The last window of tkinter closed. A game that was behind it appears again.
function closeWindow() {
  source = game;
  showPad();
  if (game) { canvas.width = game.image.width; canvas.height = game.image.height; return open({ width: canvas.width, height: canvas.height }); }
  panel.hidden = true; pad.replaceChildren(); setFull(false); arrange();
}

export const hasScreen = () => !panel.hidden;

function setFull(on) {
  document.body.classList.toggle("full-screen", on);
  if (on) document.documentElement.requestFullscreen?.({ navigationUI: "hide" }).catch(() => {});
  else if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  setTimeout(fit, 60);
}
byId("screen-full").onclick = () => { setFull(!document.body.classList.contains("full-screen")); canvas.focus({ preventScroll: true }); };
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) { document.body.classList.remove("full-screen"); setTimeout(fit, 60); }
});

// ------------------------------------------------------------------ Keyboard

const CODES = { Backspace: 8, Tab: 9, Enter: 13, Shift: 16, Control: 17, Alt: 18, Pause: 19, CapsLock: 20, Escape: 27, " ": 32, PageUp: 33, PageDown: 34, End: 35, Home: 36, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, Insert: 45, Delete: 46 };
const held = new Map();

function key(type, { key: name, code, keyCode, location = 0, repeat = false, ctrlKey = false, shiftKey = false, altKey = false, metaKey = false }) {
  const number = keyCode || CODES[name] || name.toUpperCase().charCodeAt(0);
  const event = { key: name, code, keyCode: number, which: number, charCode: 0, location, repeat, ctrlKey, shiftKey, altKey, metaKey };
  send({ type, ...event });
  if (type === "keydown" && [...name].length === 1 && !ctrlKey && !metaKey) {
    const char = name.codePointAt(0);
    send({ type: "keypress", ...event, charCode: char, keyCode: char, which: char });
  }
  if (type === "keydown") held.set(code, { key: name, code, keyCode: number, location });
  else held.delete(code);
}
function releaseKeys() { for (const one of [...held.values()]) key("keyup", one); }

canvas.addEventListener("keydown", (event) => {
  if (!run || (event.ctrlKey && ["r", "t", "w"].includes(event.key))) return;
  if (event.ctrlKey && event.key === "c") { event.preventDefault(); return globalThis.engine.interrupt(run); }
  if (["F5", "F11", "F12"].includes(event.key)) return;
  event.preventDefault();
  key("keydown", event);
});
canvas.addEventListener("keyup", (event) => { if (run) { event.preventDefault(); key("keyup", event); } });
canvas.addEventListener("blur", () => { releaseKeys(); send({ type: "blur" }); });
canvas.addEventListener("focus", () => send({ type: "focus" }));
document.addEventListener("visibilitychange", () => { if (document.hidden) releaseKeys(); send({ type: "visibilitychange", hidden: document.hidden }); });

// On phones, the keyboard only opens for a text field. What is typed there goes to the window.
const field = byId("screen-input"), FILL = "  ";
byId("screen-keyboard").onclick = () => { field.value = FILL; document.activeElement === field ? field.blur() : field.focus(); };
field.addEventListener("input", () => {
  const typed = field.value.length < FILL.length ? ["Backspace"] : [...field.value.slice(FILL.length)];
  field.value = FILL;
  for (const name of typed) { key("keydown", { key: name, code: name }); key("keyup", { key: name, code: name }); }
});
field.addEventListener("keydown", (event) => {
  if (!["Enter", "Tab", "Escape"].includes(event.key) && !event.key.startsWith("Arrow")) return;
  event.preventDefault();
  key("keydown", event); key("keyup", event);
});
// Android closes its keyboard without telling the field.
let visible = 0;
globalThis.visualViewport?.addEventListener("resize", () => {
  if (visualViewport.height > visible + 100 && document.activeElement === field) canvas.focus({ preventScroll: true });
  visible = visualViewport.height;
});
byId("screen-close").onclick = () => { if (run) send({ type: "close" }); else closeScreen(); };

// Game controllers have no events: the page looks at them before each frame.
function readGamepads(played, before) {
  if (run !== played || !navigator.getGamepads) return;
  const pads = [...navigator.getGamepads()].filter(Boolean).map(({ index, id, mapping, connected, axes, buttons }) => (
    { index, id, mapping, connected, axes: axes.map((value) => Math.round(value * 1000) / 1000), buttons: buttons.map(({ value }) => value) }));
  const now = JSON.stringify(pads);
  if (now !== before) send({ type: "gamepads", pads });
  requestAnimationFrame(() => readGamepads(played, now));
}

// ------------------------------------------------------------------ Mouse and touch

function place(event) {
  const box = canvas.getBoundingClientRect(), x = size.width / box.width, y = size.height / box.height;
  return {
    clientX: Math.round((event.clientX - box.left) * x), clientY: Math.round((event.clientY - box.top) * y),
    movementX: Math.round((event.movementX || 0) * x), movementY: Math.round((event.movementY || 0) * y),
    screenX: 0, screenY: 0, button: Math.max(0, event.button || 0), buttons: event.buttons || 0,
    ctrlKey: !!event.ctrlKey, shiftKey: !!event.shiftKey, altKey: !!event.altKey, metaKey: !!event.metaKey,
  };
}
canvas.addEventListener("contextmenu", (event) => event.preventDefault());
canvas.addEventListener("mousedown", (event) => {
  if (!run) return;
  event.preventDefault();
  canvas.focus({ preventScroll: true });
  if (wantLock && document.pointerLockElement !== canvas) return askLock();  // This click only captures the mouse.
  send({ type: "mousedown", ...place(event), detail: event.detail });
});
addEventListener("mouseup", (event) => { if (run && !panel.hidden) send({ type: "mouseup", ...place(event) }); });
addEventListener("mousemove", (event) => {
  if (run && !panel.hidden && (event.target === canvas || event.buttons || document.pointerLockElement === canvas)) send({ type: "mousemove", ...place(event) });
});
canvas.addEventListener("mouseenter", (event) => send({ type: "mouseenter", ...place(event) }));
canvas.addEventListener("mouseleave", (event) => send({ type: "mouseleave", ...place(event) }));
canvas.addEventListener("wheel", (event) => {
  if (!run) return;
  event.preventDefault();
  send({ type: "wheel", ...place(event), deltaX: event.deltaX, deltaY: event.deltaY, deltaZ: 0, deltaMode: event.deltaMode });
}, { passive: false });

// In windows of tkinter and turtle a finger is the mouse. Holding it still is the right button.
let finger = null;
function touchAsMouse(event) {
  const touch = event.changedTouches[0];
  if (event.type === "touchstart") {
    if (finger) return;
    finger = { id: touch.identifier, x: touch.clientX, y: touch.clientY, timer: setTimeout(() => {
      send({ type: "mouseup", ...place(touch) });
      for (const type of ["mousedown", "mouseup"]) send({ type, ...place(touch), button: 2 });
      finger.long = true;
    }, 700) };
    send({ type: "mousemove", ...place(touch) });
    send({ type: "mousedown", ...place(touch) });
    return;
  }
  const mine = [...event.changedTouches].find((one) => one.identifier === finger?.id);
  if (!mine) return;
  if (Math.hypot(mine.clientX - finger.x, mine.clientY - finger.y) > 8 || event.type !== "touchmove") clearTimeout(finger.timer);
  if (event.type === "touchmove") return void send({ type: "mousemove", ...place(mine), buttons: 1 });
  if (!finger.long) send({ type: "mouseup", ...place(mine) });
  finger = null;
}

// While a game captures the mouse, a finger moves it by dragging, and a quick touch is a click.
let drag = null;
function capturedTouch(event) {
  const touch = event.changedTouches[0];
  if (event.type === "touchstart") drag ??= { id: touch.identifier, x: touch.clientX, y: touch.clientY, moved: 0 };
  else {
    const mine = [...event.changedTouches].find((one) => one.identifier === drag?.id);
    if (!mine) return;
    if (event.type === "touchmove") {
      const movementX = mine.clientX - drag.x, movementY = mine.clientY - drag.y;
      drag.moved += Math.abs(movementX) + Math.abs(movementY);
      send({ type: "mousemove", ...place({ clientX: 0, clientY: 0, movementX: movementX * 1.5, movementY: movementY * 1.5 }) });
      Object.assign(drag, { x: mine.clientX, y: mine.clientY });
    } else { if (drag.moved < 12) click(); drag = null; }
  }
}
function click(button = 0) {
  send({ type: "mousedown", ...place({ clientX: 0, clientY: 0, button, buttons: 1 }) });
  setTimeout(() => send({ type: "mouseup", ...place({ clientX: 0, clientY: 0, button }) }), 60);
}
for (const type of ["touchstart", "touchmove", "touchend", "touchcancel"]) {
  canvas.addEventListener(type, (event) => {
    if (!run) return;
    event.preventDefault();
    if (type === "touchstart") canvas.focus({ preventScroll: true });
    if (wantLock) return capturedTouch(event);
    if (source instanceof Drawing) return touchAsMouse(event);
    const list = (touches) => [...touches].map((touch) => ({ identifier: touch.identifier, ...place(touch) }));
    send({ type, touches: list(event.touches), changedTouches: list(event.changedTouches) });
  }, { passive: false });
}

// ------------------------------------------------------------------ Captured mouse

function setLock(locked) {
  wantLock = locked;
  hint.hidden = !locked || touchScreen;
  if (locked && touchScreen) send({ type: "lockchange", locked: true });  // Phones have no mouse to capture.
  else if (locked) askLock();
  else if (document.pointerLockElement === canvas) document.exitPointerLock();
  else send({ type: "lockchange", locked: false });
}
function askLock() {
  // Only accepted after a click, so the first time it may be refused; the hint asks for the click.
  try { canvas.requestPointerLock()?.catch?.(() => {}); } catch { /* the same */ }
}
document.addEventListener("pointerlockchange", () => {
  const locked = document.pointerLockElement === canvas;
  if (!run) return;
  hint.hidden = locked || !wantLock;
  send({ type: "lockchange", locked });
  // The browser uses Esc to release the mouse and does not tell the page. A game expects to receive it.
  if (!locked && wantLock && document.hasFocus()) {
    const escape = { key: "Escape", code: "Escape" };
    key("keydown", escape);
    setTimeout(() => key("keyup", escape), 60);
  }
});

// ------------------------------------------------------------------ Buttons for phones, from the keys in the program

const NAMED = { SPACE: [" ", "Space", "Espaço"], RETURN: ["Enter", "Enter", "Enter"], ESCAPE: ["Escape", "Escape", "Esc"], TAB: ["Tab", "Tab", "Tab"],
  LSHIFT: ["Shift", "ShiftLeft", "Shift"], LCTRL: ["Control", "ControlLeft", "Ctrl"], BACKSPACE: ["Backspace", "Backspace", "⌫"],
  UP: ["ArrowUp", "ArrowUp", "↑"], LEFT: ["ArrowLeft", "ArrowLeft", "←"], DOWN: ["ArrowDown", "ArrowDown", "↓"], RIGHT: ["ArrowRight", "ArrowRight", "→"],
  PLUS: ["+", "Equal", "+"], MINUS: ["-", "Minus", "−"], EQUALS: ["=", "Equal", "="], COMMA: [",", "Comma", ","], PERIOD: [".", "Period", "."],
  DELETE: ["Delete", "Delete", "Del"], PAGEUP: ["PageUp", "PageUp", "PgUp"], PAGEDOWN: ["PageDown", "PageDown", "PgDn"], HOME: ["Home", "Home", "Home"], END: ["End", "End", "End"] };
for (const i of [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12]) NAMED[`F${i}`] = [`F${i}`, `F${i}`, `F${i}`];      // F11 is full screen, which has its button
const SAME = { RSHIFT: "LSHIFT", RCTRL: "LCTRL", KP_ENTER: "RETURN", KP_PLUS: "PLUS", KP_MINUS: "MINUS" };
const letter = (one) => [one, /\d/.test(one) ? `Digit${one}` : `Key${one.toUpperCase()}`, one.toUpperCase()];

// The buttons are a keyboard split in two, one half for each thumb, with only the keys that the program uses, in their
// usual places. The numbers, Esc and the less common ones are above.
const LEFT = ["qwert", "asdfg", "zxcvb"], RIGHT = ["yuiop", "hjkl", "nm"];
const ABOVE = ["ESCAPE", ..."1234567890", ...Object.keys(NAMED).filter((name) => /^F\d/.test(name)), "HOME", "END", "PAGEUP", "PAGEDOWN", "MINUS", "PLUS", "EQUALS", "COMMA", "PERIOD", "DELETE", "BACKSPACE"];
const some = (row) => row.some(Boolean);
const inRows = (list, width) => Array.from({ length: Math.ceil(list.length / width) }, (_, i) => list.slice(i * width, (i + 1) * width));

function showPad() {
  if (pad.childElementCount) releaseKeys();     // the button that is being pressed is about to disappear
  pad.replaceChildren();
  const used = new Map();     // "a" and "A" are one button
  for (const name of source instanceof Drawing ? windowKeys : gameKeys) {
    const place = SAME[name] || (name.length === 1 ? name.toLowerCase() : name);
    if (used.get(place) !== place) used.set(place, SAME[name] || name);
  }
  if (!touchScreen || !run || !used.size) return;
  const has = (name) => used.get(name) || false, arrows = some(["UP", "LEFT", "DOWN", "RIGHT"].map(has)), above = ABOVE.map(has).filter(Boolean);

  // Letters of the left half, one below the other as in the keyboard, without the columns that nobody uses.
  const columns = [0, 1, 2, 3, 4].filter((i) => LEFT.some((row) => has(row[i])));
  const letters = LEFT.map((row) => columns.map((i) => has(row[i])));
  const space = has("SPACE"), last = arrows || !columns.length ? space : false;     // without arrows, the other thumb is free for it
  const right = rightHalf(has, space && !last);
  const [left, top] = sideways.matches ? [tallHalf(has, letters.filter(some), above, last), []] : [wideHalf(has, letters, last), above];

  if (top.length) {
    const line = document.createElement("div"), places = top.length > 8 ? Math.ceil(top.length / 2) : top.length;
    line.className = "pad-top";
    line.style.gridTemplateColumns = `repeat(${places}, minmax(0, 64px))`;
    line.append(...top.map(keyButton));
    pad.append(line);
  }
  const halves = [half("pad-left", left), half("pad-right", right)], count = halves.reduce((sum, one) => sum + Number(one.dataset.columns), 0);
  pad.append(...halves);
  pad.style.setProperty("--keys", count);
  pad.style.setProperty("--rows", Math.max(left.length, right.length));
  pad.classList.toggle("pad-tight", count > 6);
  setTimeout(fit, 0);
}
sideways.addEventListener("change", showPad);

// The left half of an upright phone: Tab, Shift and Ctrl beside the letters, and the space bar below.
function wideHalf(has, letters, space) {
  const shift = has("LSHIFT"), side = [has("TAB"), false, shift, has("LCTRL")];
  if (shift && !some(letters[2])) [side[1], side[2]] = [shift, false];
  const rows = [...letters, []].map((row, i) => [...(some(side) ? [side[i]] : []), ...row]);
  if (space) rows[3] = [...(some(side) ? [side[3]] : []), space];
  return rows.filter(some);
}

// The left half of a phone on its side: everything above or below the letters, as narrow as its height allows.
function tallHalf(has, letters, above, space) {
  const low = [has("LSHIFT"), has("LCTRL"), space].filter(Boolean), first = [...above, has("TAB")].filter(Boolean);
  const most = Math.floor((innerHeight - 64) / 46);
  for (let width = Math.max(1, letters[0]?.length || 0); ; width++) {
    const rows = [...inRows(first, width), ...letters, ...inRows(low, width)];
    if (rows.length <= most || width >= 5) return rows;
  }
}

function rightHalf(has, space) {
  const rows = [[...RIGHT[0]].map(has).filter(Boolean), [...RIGHT[1], "RETURN"].map(has).filter(Boolean)], low = [...RIGHT[2]].map(has).filter(Boolean);
  if (rows[0].length + rows[1].length <= 3) rows.splice(0, 2, rows.flat());
  const across = has("LEFT") || has("RIGHT"), along = has("UP") || has("DOWN");
  if (across && along) rows.push([low[0], has("UP"), low[1]], [has("LEFT"), has("DOWN"), has("RIGHT")]);
  else if (across) rows.push(low, [has("LEFT"), has("RIGHT")]);
  else if (along) rows.push([...low, has("UP")], [has("DOWN")]);
  else rows.push(low, space ? ["SPACE"] : []);
  return rows.filter(some);
}

// Each row is a list of names, with nothing in the empty places. The right half is aligned to the right, and the space bar
// takes the rest of its row.
function half(name, rows) {
  const element = document.createElement("div"), alone = rows.some((row) => row.length === 1 && row[0] === "SPACE");
  const count = Math.max(0, alone && !sideways.matches ? 2 : 0, ...rows.map((row) => row.length));
  element.className = name;
  element.dataset.columns = count;
  element.style.gridTemplateColumns = `repeat(${count}, var(--key))`;
  rows.forEach((row, y) => row.forEach((key, x) => {
    if (!key) return;
    const button = keyButton(key), start = key !== "SPACE" && name === "pad-right" ? count - row.length : 0;
    button.style.gridRow = y + 1;
    button.style.gridColumn = key === "SPACE" ? `${x + 1} / -1` : x + start + 1;
    element.append(button);
  }));
  return element;
}

const keyButton = (name) => padButton(NAMED[name] || letter(name));

function padButton([name, code, label]) {
  const button = document.createElement("button");
  button.textContent = label;
  button.setAttribute("aria-label", code);
  button.className = `pad-${label.length > 1 ? "word" : "key"}`;
  const press = (type) => (event) => { event.preventDefault(); if (type === "keydown" || held.has(code)) key(type, { key: name, code }); button.classList.toggle("pressed", type === "keydown"); };
  button.addEventListener("pointerdown", (event) => { press("keydown")(event); try { button.setPointerCapture(event.pointerId); } catch {} });
  for (const type of ["pointerup", "pointercancel"]) button.addEventListener(type, press("keyup"));
  button.addEventListener("contextmenu", (event) => event.preventDefault());
  return button;
}

// ------------------------------------------------------------------ Sound

let audio = null, player = null;
// Called when the student touches EXECUTAR: browsers only allow sound after a touch.
export function prepareSound() {
  try {
    audio ??= new AudioContext({ latencyHint: "interactive" });
    globalThis.engine.sampleRate = audio.sampleRate;
    audio.resume().catch(() => {});
  } catch { audio = null; }
}
async function startSound() {
  if (!audio || player) return;
  const mine = run;
  try {
    await (audio.ready ??= audio.audioWorklet.addModule("./sound.js"));
    if (mine !== run || player) return;
    const { control, sound } = run.channel.buffers;
    player = new AudioWorkletNode(audio, "player", { outputChannelCount: [2], processorOptions: { control, sound, written: SOUND_WRITTEN, read: SOUND_READ } });
    player.connect(audio.destination);
    audio.resume().catch(() => {});
  } catch (error) { console.error("sound", error); }
}
function stopSound() {
  player?.port.postMessage("over");
  player?.disconnect();
  player = null;
  audio?.suspend();
}
canvas.addEventListener("pointerdown", () => { if (player && audio.state !== "running") audio.resume().catch(() => {}); });

Object.assign(globalThis, { liveScreen: { open: openScreen, end: endScreen, close: closeScreen, message: screenMessage, asking: setAsking, has: hasScreen, prepareSound, focus: () => canvas.focus({ preventScroll: true }) } });
