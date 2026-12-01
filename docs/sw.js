/* OpenGonio website: a copy for use without a network (a phone at the bench).
   Network first: online, a page is always the newest one. Each answer is also kept, and shown when the network fails
   or does not answer within a few seconds. No list of files to keep in step. Only plain downloads from this site.
   The control app is not served by this script. To switch it off for good, replace this file with one line:
   self.addEventListener("install", () => self.registration.unregister());
   SPDX-License-Identifier: GPL-3.0-or-later */
const CACHE = "opengonio-site-v1";
const WAIT_MS = 4000;                                     // how long a saved page waits for a slow network
const SLOW_FOR_MS = 30000;                                // after one such wait: saved copies at once, for this long
let slowUntil = 0;
const OFFLINE = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>OpenGonio: not saved yet</title><body style="font: 16px/1.5 system-ui, sans-serif; margin: 2rem; max-width: 34rem">
<h1 style="font-size: 1.25rem">No network</h1>
<p>This page is not saved on this device yet. Open it once while online; after that it also opens without a network.</p>
<p><a href="index.html">Start page</a></p></body></html>`;

function handles(request, origin) {
  if (request.method !== "GET" || request.headers.has("range")) return false;
  return new URL(request.url).origin === origin;
}

const keepable = res => res && res.ok && res.status === 200 && res.type === "basic";      // not errors, parts or foreign answers

/* deps: {fetch, cache, setTimeout}: the real ones in the browser, stand-ins in the tests. */
async function networkFirst(request, deps) {
  const saved = await deps.cache.match(request);
  const fresh = deps.fetch(request).then(res => {
    if (keepable(res)) deps.cache.put(request, res.clone()).catch(() => {});               // storage full: still answer
    return res;
  });
  if (!saved) {
    try { return await fresh; } catch (err) {
      if (request.mode === "navigate") return new Response(OFFLINE, { status: 503, headers: { "content-type": "text/html; charset=utf-8" } });
      throw err;
    }
  }
  const clock = deps.now || Date.now;
  if (clock() < slowUntil) { fresh.catch(() => {}); return saved; }                          // refreshed behind the scenes
  let answered = false;                                                                      // the timer also fires after a fast answer
  const first = fresh.then(res => { answered = true; return res; }, () => { answered = true; return saved; });
  const slow = new Promise(done => deps.setTimeout(() => { if (!answered) { slowUntil = clock() + SLOW_FOR_MS; done(saved); } }, WAIT_MS));
  return Promise.race([first, slow]);
}

/* First visit: the page loaded before this script ran. It sends the addresses it loaded; keep this site's ones. */
async function keep(urls, origin, deps) {
  for (const url of urls) {
    if (new URL(url).origin !== origin) continue;
    try { const res = await deps.fetch(url); if (keepable(res)) await deps.cache.put({ url }, res); } catch (err) { /* next one */ }
  }
}

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", event => event.waitUntil((async () => {
  for (const key of await caches.keys()) if (key.startsWith("opengonio-site-") && key !== CACHE) await caches.delete(key);
  await self.clients.claim();
})()));
self.addEventListener("fetch", event => {
  if (!handles(event.request, self.location.origin)) return;                               // the browser handles it as usual
  event.respondWith(caches.open(CACHE).then(cache => networkFirst(event.request, { fetch: r => fetch(r), cache, setTimeout: (f, ms) => setTimeout(f, ms) })));
});
self.addEventListener("message", event => {
  const d = event.data || {};
  if (d.type === "keep" && Array.isArray(d.urls))
    event.waitUntil(caches.open(CACHE).then(cache => keep(d.urls.slice(0, 400), self.location.origin, { fetch: u => fetch(u), cache: { put: (r, res) => cache.put(r.url, res) } })));
});
self.OGSW = { handles, networkFirst, keep, CACHE };                                               // for the tests
