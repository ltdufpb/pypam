// Keeps PyPAM on the device, so that it works without internet. build.py fills in the list of files.
const FILES = /*FILES*/{};  // path: what identifies its contents
const PACKAGES = /*PACKAGES*/{};  // the same, for those that worker.js downloads when a program needs them
const NAME = "pypam2-files", version = "VERSION";
const base = new URL("./", self.location.href).href;
const keyOf = (path) => `${base}${path}?v=${FILES[path]}`;

// Downloads only what changed since the last version.
self.addEventListener("install", (event) => event.waitUntil((async () => {
  const kept = await caches.open(NAME);
  await Promise.all(Object.keys(FILES).map(async (path) => {
    if (await kept.match(keyOf(path))) return;
    const response = await fetch(base + path, { cache: "no-cache" });
    if (!response.ok) throw new Error(`${path}: ${response.status}`);
    await kept.put(keyOf(path), response);
  }));
})()));

self.addEventListener("activate", (event) => event.waitUntil((async () => {
  const kept = await caches.open(NAME), current = new Set(Object.keys(FILES).map(keyOf));
  for (const request of await kept.keys()) if (!current.has(request.url)) await kept.delete(request);
  const packages = await caches.open("pypam2-packages"), used = new Set(Object.keys(PACKAGES).map((path) => base + path));
  for (const request of await packages.keys()) if (!used.has(request.url)) await packages.delete(request);
  await self.clients.claim();
})()));

self.addEventListener("fetch", (event) => {
  const { method, url } = event.request;
  if (method !== "GET" || !url.startsWith(base)) return;
  const path = url.slice(base.length).split(/[?#]/)[0] || "index.html";
  if (!(path in FILES)) return;
  event.respondWith(caches.match(keyOf(path), { cacheName: NAME }).then((found) => found || fetch(event.request)));
});

// The page asks for the new version when it opens, before any program runs.
self.addEventListener("message", ({ data, source }) => {
  if (data === "update") self.skipWaiting();
  if (data === "version") source.postMessage({ version });
});
