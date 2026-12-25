// The worker where one program runs. The page creates another for the next one, so each run starts clean.
import { openChannel } from "./channel.js";
import { Python } from "./python.js";

const files = new URL("./pyodide/", import.meta.url).href;
const send = self.postMessage.bind(self);
let loading = null;

async function load({ buffers, size }) {
  const [{ loadPyodide }, sources, fastBlit] = await Promise.all([
    import("./pyodide/pyodide.mjs"),
    fetch("./python.json").then((response) => response.json()),
    // Browsers without SIMD refuse this file, and pygame then uses its own functions.
    fetch("./blit.wasm").then((response) => response.arrayBuffer()).then((bytes) => WebAssembly.compile(bytes)).catch(() => null),
  ]);
  const python = await Python.load({ channel: openChannel(buffers), post: send, loadPyodide, files, sources, fastBlit, size });
  hideStorage();
  send({ type: "ready" });
  return python;
}

// A program received from someone else must not reach the other files kept in this browser.
function hideStorage() {
  for (const name of ["indexedDB", "BroadcastChannel", "WebSocket", "EventSource", "WebTransport", "Worker"]) {
    for (let owner = self; owner; owner = Object.getPrototypeOf(owner)) delete owner[name];
  }
  for (const name of ["storage", "serviceWorker", "locks"]) Object.defineProperty(navigator, name, { value: undefined });
}

// Tells which packages will be downloaded. The service worker keeps them after the first time.
async function announce(python, names) {
  const { packages } = python.pyodide.lockfile, needed = new Set(), queue = [...names];
  while (queue.length) {
    const name = queue.pop();
    if (needed.has(name) || !packages[name]) continue;
    needed.add(name);
    queue.push(...packages[name].depends.map((one) => one.toLowerCase().replace(/[-_.]+/g, "-")));
  }
  let size = 0;
  for (const name of needed) if (!await caches.match(files + packages[name].file_name)) size += packages[name].size;
  if (size) send({ type: "download", names, size });
}

async function run(request) {
  const python = await loading;
  python.putFiles(request.files);
  const names = python.packagesFor(request.name);
  await announce(python, names).catch(() => {});
  const ready = await python.loadPackages(names, (missing) => send({ type: "missing", names: missing }));
  send({ type: "started" });
  if (!ready) return send({ type: "end", code: 1 });
  const { files: _, ...rest } = request;
  send({ type: "end", code: python.run(rest) });
}

self.onmessage = async ({ data }) => {
  try {
    if (data.type === "load") await (loading = load(data));
    else if (data.type === "run") await run(data.request);
  } catch (error) {
    console.error(error);
    send({ type: "failure", text: String(error?.message || error) });
  }
};
