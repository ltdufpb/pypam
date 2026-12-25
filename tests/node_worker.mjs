// Runs programs with the Python of the browser, in Node, as the page does: a worker and shared memory.
// Usage: node node_worker.mjs < request.json. The answer is a JSON in the last line.
import fs from "node:fs";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";
import { createChannel, INTERRUPT, openChannel, readOutput, sendEvent } from "../web/channel.js";
import "../web/line.js";

const site = new URL("../site/", import.meta.url);

if (isMainThread) {
  const request = JSON.parse(fs.readFileSync(0, "utf8")), channel = createChannel(44100), decoder = new TextDecoder();
  const answer = { output: "", files: {}, messages: [], pictures: [], code: null };
  const worker = new Worker(new URL(import.meta.url), { workerData: { buffers: channel.buffers, request } });
  const line = new globalThis.Line({
    echo: (text) => { answer.output += text; },
    send: (text, end) => sendEvent(channel, { type: "stdin", text, end }),
    interrupt: () => { channel.control[INTERRUPT] = 2; sendEvent(channel, { type: "wake" }); },
  });
  const steps = [...(request.steps || [])];
  let ready = request.steps?.length ? false : true;
  const drain = () => {
    answer.output += decoder.decode(readOutput(channel), { stream: true });
    // Each step waits for a text, or a message, and then types or sends events.
    while (steps.length) {
      const { after, message, type, events, stop } = steps[0];
      if (after && !answer.output.includes(after)) break;
      if (message && !answer.messages.some((one) => one.type === message)) break;
      steps.shift();
      if (type) line.type(type);
      for (const event of events || []) sendEvent(channel, event);
      if (stop) { channel.control[INTERRUPT] = 15; sendEvent(channel, { type: "wake" }); }
    }
  };
  const timer = setInterval(drain, 5);
  const finish = (code) => {
    drain(); clearInterval(timer);
    answer.code = code;
    worker.terminate().then(() => process.stdout.write(`\n${JSON.stringify(answer)}\n`, () => process.exit(0)));
  };
  worker.on("message", (message) => {
    drain();
    if (message.type === "file") answer.files[message.name] = Buffer.from(message.data).toString("base64");
    else if (message.type === "picture") answer.pictures.push({ kind: message.kind, data: Buffer.from(message.data).toString("base64") });
    else if (message.type === "end") finish(message.code);
    else if (!message.buffers) answer.messages.push(message);
    else answer.messages.push({ ...message, buffers: undefined });
  });
  worker.on("error", (error) => { answer.output += `\n[worker] ${error.stack || error}`; finish("failure"); });
  setTimeout(() => { answer.output += "\n[too slow]"; finish("timeout"); }, (request.seconds || 40) * 1000);
} else {
  const { buffers, request } = workerData;
  const { Python } = await import("../web/python.js");
  const { loadPyodide } = await import(new URL("pyodide/pyodide.mjs", site));
  const read = (name) => fs.readFileSync(new URL(name, site));
  const post = (message) => parentPort.postMessage(message);
  const python = await Python.load({
    channel: openChannel(buffers), post, loadPyodide, files: new URL("pyodide/", site).pathname,
    sources: JSON.parse(read("python.json")), fastBlit: request.slow ? null : new WebAssembly.Module(read("blit.wasm")),
  });
  const files = Object.entries(request.files || {}).map(([name, data]) => ({ name, data: new Uint8Array(Buffer.from(data, "base64")) }));
  python.putFiles([...files, { name: request.name, data: new TextEncoder().encode(request.code) }]);
  const names = python.packagesFor(request.name);
  await python.loadPackages(names, (missing, problems) => post({ type: "missing", names: missing, problems }));
  post({ type: "end", code: python.run({ name: request.name, seed: request.seed ?? 1, ...request.more }) });
}
