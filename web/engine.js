// Runs programs in a worker. Keeps one ready while the student edits, so that programs start at once.
import { INTERRUPT, SOUND_RATE, createChannel, readOutput, sendEvent } from "./channel.js";

const END_TIME = 10000;  // Milliseconds that a stopped program has to save its files. Most end at once.

class Engine {
  constructor() {
    this.spare = null; this.running = null; this.sampleRate = 44100;
    // The step-by-step view must find sets in the same order as the program did.
    this.hashSeed = crypto.getRandomValues(new Uint32Array(1))[0];
  }

  prepare() {
    if (this.spare) return this.spare;
    const channel = createChannel(this.sampleRate);
    const worker = new Worker("./worker.js", { type: "module" });
    const made = { worker, channel, decoder: new TextDecoder(), failed: null, onmessage: null };
    worker.onmessage = ({ data }) => data?.type && (made.onmessage ? made.onmessage(data) : data.type === "failure" && (made.failed = data));
    worker.onerror = (event) => { event.preventDefault(); const data = { type: "failure", text: event.message }; made.onmessage ? made.onmessage(data) : (made.failed = data); };
    const { width, height } = globalThis.screen;
    worker.postMessage({ type: "load", buffers: channel.buffers, hashSeed: this.hashSeed, size: { width: Math.max(width, height), height: Math.min(width, height) } });
    return (this.spare = made);
  }

  // handlers: output(text) and message(data). Returns the run, for the other functions.
  run(request, handlers) {
    const run = Object.assign(this.prepare(), { over: false });
    this.spare = null;
    run.channel.control[SOUND_RATE] = this.sampleRate;
    let next = 0;
    const drain = () => {
      const start = performance.now(), bytes = readOutput(run.channel), text = run.decoder.decode(bytes, { stream: true });
      if (text) handlers.output(text);
      // With endless output, the page keeps most of its time to attend to the student.
      next = start + 5 * (performance.now() - start);
    };
    const timer = setInterval(() => { if (performance.now() >= next) drain(); }, 25);
    run.onmessage = (data) => {
      if (run.over && ["end", "failure"].includes(data.type)) return this.close(run);
      if (run.over && data.type !== "file") return;
      drain();  // Text written before the message comes before it.
      if (data.type === "end" || data.type === "failure") this.finish(run);
      handlers.message(data);
    };
    run.timer = timer;
    if (run.failed) queueMicrotask(() => run.onmessage(run.failed));
    else run.worker.postMessage({ type: "run", request });
    return run;
  }

  send(run, event) { return !run.over && sendEvent(run.channel, event); }

  interrupt(run) { if (!run.over) { run.channel.control[INTERRUPT] = 2; this.send(run, { type: "wake" }); } }  // SIGINT

  finish(run) {
    if (run.over) return;
    run.over = true;
    this.close(run);
  }

  close(run) {
    clearInterval(run.timer);
    clearTimeout(run.limit);
    run.worker.terminate();
    this.prepare();
  }

  // Asks the program to stop, waits a moment for the files that it saved, and ends the worker.
  stop(run) {
    if (run.over) return;
    run.over = true;
    run.channel.control[INTERRUPT] = 15;  // SIGTERM
    sendEvent(run.channel, { type: "wake" });
    run.limit = setTimeout(() => this.close(run), END_TIME);
  }
}

globalThis.engine = new Engine();
globalThis.engineReady?.();
