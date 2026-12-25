// The worker where one program runs. The page creates another for the next one, so each run starts clean.
import { openChannel } from "./channel.js";
import { Python } from "./python.js";

const files = new URL("./pyodide/", import.meta.url).href;
const send = self.postMessage.bind(self);
let loading = null;

async function load({ buffers, size, hashSeed }) {
  const [{ loadPyodide }, sources, fastBlit] = await Promise.all([
    import("./pyodide/pyodide.mjs"),
    fetch("./python.json").then((response) => response.json()),
    // Browsers without SIMD refuse this file, and pygame then uses its own functions.
    fetch("./blit.wasm").then((response) => response.arrayBuffer()).then((bytes) => WebAssembly.compile(bytes)).catch(() => null),
  ]);
  const python = await Python.load({ channel: openChannel(buffers), post: send, loadPyodide, files, sources, fastBlit, size, hashSeed });
  hideStorage();
  send({ type: "ready" });
  return python;
}

// A program received from someone else must not reach the other files kept in this browser.
function hideStorage() {
  for (const name of ["indexedDB", "BroadcastChannel", "WebSocket", "EventSource", "WebTransport", "Worker", "SharedWorker", "caches", "CacheStorage"]) {
    for (let owner = self; owner; owner = Object.getPrototypeOf(owner)) delete owner[name];
  }
  for (const name of ["storage", "serviceWorker", "locks"]) Object.defineProperty(navigator, name, { value: undefined });
}

// Packages stay on the device after they are used for the first time. The program itself does not see this storage:
// it could change the files of PyPAM.
const storage = self.caches, download = self.fetch.bind(self);
const PACKAGES = "pypam2-packages";
self.fetch = async (address, options) => (await storage.match(String(address.url || address), { cacheName: PACKAGES })) || download(address, options);

async function keepPackages(python, names) {
  const { packages } = python.pyodide.lockfile, needed = new Set(), queue = [...names];
  while (queue.length) {
    const name = queue.pop();
    if (needed.has(name) || !packages[name]) continue;
    needed.add(name);
    queue.push(...packages[name].depends.map((one) => one.toLowerCase().replace(/[-_.]+/g, "-")));
  }
  const kept = await storage.open(PACKAGES), missing = [];
  for (const name of needed) if (!await kept.match(files + packages[name].file_name)) missing.push(packages[name]);
  if (!missing.length) return;
  let left = missing.reduce((sum, one) => sum + one.size, 0);
  send({ type: "download", names, size: left });
  await Promise.all(missing.map(async (one) => {
    // Without the right contents, such as when a Wi-Fi network answers with its login page, this fails.
    const integrity = `sha256-${btoa(String.fromCharCode(...one.sha256.match(/../g).map((byte) => parseInt(byte, 16))))}`;
    await kept.put(files + one.file_name, await download(files + one.file_name, { integrity }));
    send({ type: "download", names, size: left -= one.size });
  }));
}

async function run(request) {
  const python = await loading;
  python.putFiles(request.files);
  const names = python.packagesFor(request.name);
  await keepPackages(python, names).catch(() => {});  // Without space, or without internet: the loading below tells.
  const ready = await python.loadPackages(names, (missing) => send({ type: "missing", names: missing }));
  send({ type: "started", packages: names });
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
