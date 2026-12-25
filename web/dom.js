// A small imitation of the page, for the SDL library that pygame uses.
//
// SDL in a browser expects document, screen, a canvas and an AudioContext. Python runs in a worker, which has
// none of them, and a student's loop never lets the browser deliver events. Here they exist inside the worker:
// events arrive from the channel when the program asks for them, and frames and sound leave through it.
// SDL does everything else, so keys, mouse, timers, music and mixing work as they do on a computer.

import { FrameWriter, INTERRUPT, SOUND_RATE, WRITTEN, receiveEvents, soundQueued, writeSound } from "./channel.js";
import { insertCall, startFastBlit } from "./fast_blit.js";

class Target {
  constructor(properties) { this.listeners = {}; this.style = {}; Object.assign(this, properties); }
  addEventListener(type, listener) { (this.listeners[type] ||= []).push(listener); }
  removeEventListener(type, listener) {
    this.listeners[type] = (this.listeners[type] || []).filter((one) => one !== listener);
  }
  dispatch(type, event) {
    for (const listener of [...(this.listeners[type] || [])]) {
      listener({ type, timeStamp: performance.now(), target: this, preventDefault() {}, stopPropagation() {}, ...event });
    }
  }
}

// fastBlit: the compiled blit.wasm, or null in browsers that do not support it.
export function installDom(channel, post, { size = { width: 1280, height: 720 }, fastBlit = null } = {}) {
  const { control } = channel;
  let frames = null, forWindows = true, pumping = false, soundNodes = [], waitedFrames = 0;
  const extra = [];  // Events for other parts: text typed in the terminal, clicks in turtle windows.

  // ---------------------------------------------------------------- The window

  const context = {
    createImageData(width, height) {
      forWindows = false;
      frames = new FrameWriter(channel, width, height);
      post({ type: "screen", width, height, buffers: frames.buffers });
      return { width, height, get data() { return frames.data; } };
    },
    putImageData() { forWindows = false; frames.publish(); post.frame?.(); },
  };
  const page = new Target({ innerWidth: size.width, innerHeight: size.height, devicePixelRatio: 1, scrollX: 0, scrollY: 0 });
  const canvas = new Target({
    id: "canvas", onwheel: null, width: 640, height: 480, clientWidth: 640, clientHeight: 480,
    getContext: (kind) => (kind === "2d" ? context : null),
    getBoundingClientRect() { return { left: 0, top: 0, x: 0, y: 0, width: this.width, height: this.height }; },
    requestPointerLock() { post({ type: "lock", locked: true }); },
    requestFullscreen() { setFullscreen(true); return Promise.resolve(); },
  });
  canvas.style = new Proxy({}, {
    set(style, name, value) {
      if (name === "cursor" && style.cursor !== value) post({ type: "cursor", cursor: value });
      style[name] = value;
      return true;
    },
  });
  const document = new Target({
    body: new Target({ requestPointerLock() {} }), documentElement: new Target(), hidden: false, visibilityState: "visible", fullscreenEnabled: true,
    pointerLockElement: null, fullscreenElement: null, hasFocus: () => true,
    querySelector: (selector) => (selector === "#canvas" ? canvas : null),
    getElementById: (id) => (id === "canvas" ? canvas : null),
    exitPointerLock() { post({ type: "lock", locked: false }); },
    exitFullscreen() { setFullscreen(false); return Promise.resolve(); },
    // Used only for the picture of a cursor.
    createElement: () => {
      const real = new OffscreenCanvas(1, 1);
      return { set width(v) { real.width = v; }, set height(v) { real.height = v; }, style: {},
               getContext: (kind) => real.getContext(kind), toDataURL: () => "" };
    },
  });
  canvas.ownerDocument = document;
  let title = "";
  Object.defineProperty(document, "title", { get: () => title, set(value) { title = value; post({ type: "title", title }); } });
  function setFullscreen(on) {
    document.fullscreenElement = on ? canvas : null;
    post({ type: "fullscreen", on });
    document.dispatch("fullscreenchange", {});
  }
  const screen = { ...size, availWidth: size.width, availHeight: size.height };
  Object.assign(page, { document, screen });
  Object.assign(globalThis, { window: page, document, screen });
  const activation = { isActive: true, hasBeenActive: true };
  let gamepads = [];
  try {
    Object.defineProperty(navigator, "userActivation", { value: activation, configurable: true });
    Object.defineProperty(navigator, "getGamepads", { value: () => gamepads, configurable: true });
  } catch {}

  function changeGamepads(pads) {
    const before = gamepads;
    gamepads = [];
    for (const pad of pads) gamepads[pad.index] = { ...pad, timestamp: performance.now(), buttons: pad.buttons.map((value) => ({ pressed: value > 0.5, value })) };
    gamepads.forEach((gamepad, index) => { if (!before[index]) page.dispatch("gamepadconnected", { gamepad }); });
    before.forEach((gamepad, index) => { if (!gamepads[index]) page.dispatch("gamepaddisconnected", { gamepad }); });
  }

  // ---------------------------------------------------------------- Sound

  class SoundBuffer {
    constructor(channels, length) {
      this.numberOfChannels = channels; this.length = length;
      this.data = Array.from({ length: channels }, () => new Float32Array(length));
    }
    getChannelData(index) { return this.data[index]; }
  }
  globalThis.AudioContext = class {
    constructor() { this.state = "running"; this.destination = {}; post({ type: "sound" }); }
    get sampleRate() { return control[SOUND_RATE]; }
    createBuffer(channels, length) { return new SoundBuffer(channels, length); }
    createScriptProcessor(length, inputs, channels) {
      const node = { buffer: new SoundBuffer(channels, length), onaudioprocess: null,
                     connect() { soundNodes.push(node); }, disconnect() { soundNodes = soundNodes.filter((one) => one !== node); } };
      return node;
    }
    resume() { return Promise.resolve(); }
    close() { return Promise.resolve(); }
  };

  // The queue must last until the next time the program comes here, so it grows if the program is slow.
  let lastSound = 0, gap = 20;
  function pumpSound() {
    if (!soundNodes.length) return;
    const now = performance.now();
    gap = Math.max(gap * 0.98, Math.min(250, now - lastSound));
    lastSound = now;
    const wanted = Math.min(channel.sound.length / 2 - 8192, control[SOUND_RATE] * (0.03 + 1.6 * gap / 1000));
    for (const { buffer, onaudioprocess } of soundNodes) {
      while (onaudioprocess && soundQueued(channel) < wanted) {
        onaudioprocess({ outputBuffer: buffer });
        writeSound(channel, buffer.data[0], buffer.data[buffer.numberOfChannels - 1]);
      }
    }
  }

  // ---------------------------------------------------------------- Timers
  // The browser's timers never fire while a program runs, so due ones are called here.

  const timers = new Map(), realSet = globalThis.setTimeout.bind(globalThis), realClear = globalThis.clearTimeout.bind(globalThis);
  let nextTimer = 1;
  function addTimer(callback, delay, every) {
    const id = nextTimer++;
    const timer = { callback, due: performance.now() + (delay || 0), every };
    const arm = () => { timer.real = realSet(() => fire(id), Math.max(0, timer.due - performance.now())); };
    timer.arm = arm;
    timers.set(id, timer); arm();
    return id;
  }
  function fire(id) {
    const timer = timers.get(id);
    if (!timer) return;
    realClear(timer.real);
    if (timer.every === undefined) timers.delete(id);
    else { timer.due = Math.max(timer.due + timer.every, performance.now()); timer.arm(); }
    timer.callback();
  }
  globalThis.setTimeout = (callback, delay, ...values) => addTimer(() => callback(...values), delay);
  globalThis.setInterval = (callback, delay, ...values) => addTimer(() => callback(...values), delay, Math.max(1, delay || 0));
  globalThis.clearTimeout = globalThis.clearInterval = (id) => {
    const timer = timers.get(id?.id ?? id);
    if (timer) { realClear(timer.real); timers.delete(id?.id ?? id); }
  };
  function pumpTimers() {
    const now = performance.now();
    for (const [id, timer] of [...timers]) if (timer.sdl !== false && timer.due <= now) fire(id);
  }
  const nextDue = () => Math.min(...[...timers.values()].map((timer) => timer.due), Infinity);

  // ---------------------------------------------------------------- Events

  function deliver(event) {
    const { type, ...rest } = event;
    if (type === "wake") return;
    if (forWindows || type === "close") return extra.push(event);  // For tkinter and turtle, not for SDL.
    if (type === "keydown" || type === "keyup" || type === "keypress") { document.dispatch(type, rest); page.dispatch(type, rest); }
    else if (type === "lockchange") { document.pointerLockElement = rest.locked ? canvas : null; document.dispatch("pointerlockchange", {}); }
    else if (type === "mouseup") { page.dispatch(type, rest); document.dispatch(type, rest); canvas.dispatch(type, rest); }
    else if (/^(mouse|wheel|touch)/.test(type)) canvas.dispatch(type, withTouches(rest));
    else if (type === "gamepads") changeGamepads(rest.pads);
    else if (type === "focus" || type === "blur") page.dispatch(type, rest);
    else if (type === "visibilitychange") { document.hidden = rest.hidden; document.visibilityState = rest.hidden ? "hidden" : "visible"; document.dispatch(type, {}); }
    else if (type === "resize") { Object.assign(page, { innerWidth: rest.width, innerHeight: rest.height }); page.dispatch(type, {}); }
    else extra.push(event);
  }
  function withTouches(event) {
    if (!event.touches) return event;
    const same = (list) => list.map((touch) => ({ ...touch, target: canvas }));
    return { ...event, touches: same(event.touches), changedTouches: same(event.changedTouches), targetTouches: same(event.touches) };
  }

  // Called whenever the program looks at its events, shows a frame or sleeps. Returns how many events arrived.
  function pump() {
    if (pumping) return 0;
    pumping = true;
    try {
      const events = receiveEvents(channel);
      events.forEach(deliver); pumpTimers(); pumpSound();
      return events.length;
    } finally { pumping = false; }
  }

  // Sleeps, but keeps the sound playing and wakes up for events, timers and Ctrl+C.
  // With untilEvent, returns as soon as anything arrives.
  function sleep(milliseconds, untilEvent = false) {
    const end = performance.now() + milliseconds;
    for (;;) {
      // Read before looking for events: if another one arrives after that, the wait below ends at once.
      const written = Atomics.load(control, WRITTEN);
      const arrived = pump(), now = performance.now();
      if (now >= end || Atomics.load(control, INTERRUPT)) return;
      if (untilEvent && (arrived || (forWindows && extra.length))) return;
      const pause = Math.min(end, nextDue(), soundNodes.length ? now + 15 : Infinity) - now;
      if (pause > 0.2) Atomics.wait(control, WRITTEN, written, pause);
      if (untilEvent && nextDue() <= performance.now()) { pump(); return; }
    }
  }

  // ---------------------------------------------------------------- Loading pygame

  // SDL waits by looking at the clock again and again. Here it sleeps. And its drawing is made faster.
  const pygame = { fast: null };
  const SDL_IMPORT = "emscripten_has_asyncify";
  const contains = (file, text) => {
    const bytes = new TextEncoder().encode(text), limit = Math.min(file.length, 2 ** 20);
    for (let at = file.indexOf(bytes[0]); at >= 0 && at < limit; at = file.indexOf(bytes[0], at + 1)) {
      if (bytes.every((byte, i) => file[at + i] === byte)) return true;
    }
    return false;
  };
  const connect = (imports) => {
    const replaced = { [SDL_IMPORT]: () => 1, emscripten_sleep: (time) => sleep(time) };
    return { ...imports, env: new Proxy(imports.env, { get: (env, name) => replaced[name] ?? env[name], has: (env, name) => name in replaced || name in env }) };
  };
  function prepare(source, imports) {
    if (!fastBlit || pygame.fast) return source;
    const { memory, __indirect_function_table: table } = imports.env;
    const slot = table.grow(1), changed = insertCall(source, slot);
    if (!changed) return source;
    pygame.fast = startFastBlit(fastBlit, { memory, table });
    table.set(slot, pygame.fast.exports.pygame_blit);
    return changed;
  }
  const { instantiate, Module, Instance } = WebAssembly;
  const asBytes = (source) => (ArrayBuffer.isView(source) ? new Uint8Array(source.buffer, source.byteOffset, source.byteLength) : new Uint8Array(source));
  const isSdl = (source, imports) => !(source instanceof Module) && imports?.env && contains(asBytes(source), SDL_IMPORT);
  WebAssembly.instantiate = async (source, imports) =>
    (isSdl(source, imports) ? instantiate(prepare(asBytes(source), imports), connect(imports)) : instantiate(source, imports));
  // Pyodide may also load the file in two steps.
  WebAssembly.Module = new Proxy(Module, { construct(kind, [source]) { const made = new kind(source); if (contains(asBytes(source), SDL_IMPORT)) sources.set(made, source); return made; } });
  const sources = new WeakMap();
  WebAssembly.Instance = new Proxy(Instance, {
    construct(kind, [module, imports]) {
      if (!sources.has(module)) return new kind(module, imports);
      return new kind(new Module(prepare(asBytes(sources.get(module)), imports)), connect(imports));
    },
  });

  // ---------------------------------------------------------------- Text sizes, for tkinter

  let pen = null;
  const measured = new Map();
  function measure(text, font) {
    const key = `${font}\n${text}`;
    if (!measured.has(key)) {
      if (measured.size > 5000) measured.clear();
      try { pen ??= new OffscreenCanvas(1, 1).getContext("2d"); } catch { pen = false; }
      if (pen) { pen.font = font; measured.set(key, pen.measureText(text).width); }
      else measured.set(key, text.length * parseFloat(font.match(/([\d.]+)px/)[1]) * 0.55);
    }
    return measured.get(key);
  }

  return { canvas, measure, pygame, hasOthers: () => extra.length > 0, useWindows() { forWindows = true; }, pump, sleep, takeEvents: () => extra.splice(0) };
}
