"""The website without a network (a phone at the bench): docs/sw.js keeps what was opened once. Network first, so an
online visitor never gets an old page. Run in Node with stand-ins for the network and the cache."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
node = shutil.which("node")
pytestmark = pytest.mark.skipif(node is None, reason="Node not installed")

HARNESS = """
const listeners = {};
globalThis.self = { addEventListener: (k, f) => { listeners[k] = f; }, location: { origin: "https://example.org" } };
%s
const SW = self.OGSW;
const req = (url, o = {}) => ({ url, method: o.method || "GET", mode: o.mode || "no-cors",
                                headers: { has: h => (o.headers || []).includes(h) } });
const res = (body, o = {}) => ({ body, ok: o.ok !== false, status: o.status || 200, type: o.type || "basic", clone() { return { ...this, copy: true }; } });
function fakeCache(initial = {}) {
  const m = new Map(Object.entries(initial));
  return { m, match: async r => m.get(r.url), put: async (r, v) => { m.set(r.url, v); } };
}
const never = () => new Promise(() => {});
const down = () => Promise.reject(new Error("offline"));
(async () => { const out = await (async () => { %s })(); console.log(JSON.stringify(out)); })().catch(e => { console.error(e); process.exit(1); });
"""


def sw(body: str):
    code = HARNESS % ((DOCS / "sw.js").read_text(encoding="utf-8"), body)
    out = subprocess.run([node, "-"], input=code, capture_output=True, text=True, timeout=60, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_only_this_sites_plain_downloads_are_handled():
    o = "https://example.org"
    got = sw(f"""return [SW.handles(req("{o}/build.html"), "{o}"), SW.handles(req("{o}/api", {{method: "POST"}}), "{o}"),
                        SW.handles(req("https://cdn.example/pyodide.js"), "{o}"), SW.handles(req("{o}/a.mp4", {{headers: ["range"]}}), "{o}")];""")
    assert got == [True, False, False, False]


def test_online_the_network_answer_is_shown_and_kept():
    got = sw("""const c = fakeCache({"https://example.org/build.html": res("old")});
      const r = await SW.networkFirst(req("https://example.org/build.html"), {fetch: async () => res("new"), cache: c, setTimeout: () => {}});
      await new Promise(f => setImmediate(f));
      return [r.body, c.m.get("https://example.org/build.html").body, c.m.get("https://example.org/build.html").copy];""")
    assert got == ["new", "new", True]                          # never the old page while online; a copy is stored


def test_errors_and_foreign_answers_are_not_kept():
    got = sw("""const c = fakeCache();
      await SW.networkFirst(req("https://example.org/gone.html"), {fetch: async () => res("404", {ok: false, status: 404}), cache: c, setTimeout: () => {}});
      await SW.networkFirst(req("https://example.org/x.js"), {fetch: async () => res("?", {type: "opaque"}), cache: c, setTimeout: () => {}});
      await SW.networkFirst(req("https://example.org/part"), {fetch: async () => res("part", {status: 206}), cache: c, setTimeout: () => {}});
      await new Promise(f => setImmediate(f));
      return c.m.size;""")
    assert got == 0


def test_offline_a_page_opened_before_still_opens():
    got = sw("""const c = fakeCache({"https://example.org/build.html": res("saved")});
      const r = await SW.networkFirst(req("https://example.org/build.html", {mode: "navigate"}), {fetch: down, cache: c, setTimeout: () => {}});
      return r.body;""")
    assert got == "saved"


def test_offline_a_page_never_opened_says_so_and_a_missing_file_fails():
    got = sw("""const c = fakeCache();
      const page = await SW.networkFirst(req("https://example.org/render.html", {mode: "navigate"}), {fetch: down, cache: c, setTimeout: () => {}});
      let failed = false;
      try { await SW.networkFirst(req("https://example.org/og/render.css"), {fetch: down, cache: c, setTimeout: () => {}}); } catch (e) { failed = true; }
      return [page.status, await page.text(), page.headers.get("content-type"), failed];""")
    assert got[0] == 503 and "not saved on this device" in got[1] and "index.html" in got[1]
    assert got[2].startswith("text/html") and got[3] is True


def test_a_network_that_never_answers_does_not_hold_a_saved_page_back():
    got = sw("""const c = fakeCache({"https://example.org/build.html": res("saved")});
      let waited = null;
      const r = await SW.networkFirst(req("https://example.org/build.html", {mode: "navigate"}),
                                      {fetch: never, cache: c, setTimeout: (f, ms) => { waited = ms; f(); }});
      return [r.body, waited];""")
    assert got[0] == "saved" and 2000 <= got[1] <= 6000         # a few seconds, then the saved copy


def test_every_website_page_asks_for_the_offline_copy_and_the_control_app_does_not():
    for p in sorted(DOCS.glob("*.html")):
        t = p.read_text(encoding="utf-8")
        assert '<link rel="manifest" href="site.webmanifest" data-offline="sw.js">' in t, p.name
    app = (ROOT / "software/src/opengonio/app/static/index.html").read_text(encoding="utf-8")
    assert "data-offline" not in app                            # served over plain http on the bench network
    og = (DOCS / "og" / "og.js").read_text(encoding="utf-8")
    assert "data-offline" in og and "serviceWorker" in og and "isSecureContext" in og


def test_the_site_manifest_is_complete():
    m = json.loads((DOCS / "site.webmanifest").read_text(encoding="utf-8"))
    assert m["name"] and m["short_name"] and m["start_url"] == "./index.html" and m["scope"] == "./" and m["display"] == "standalone"
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes
    for i in m["icons"]:
        assert (DOCS / i["src"]).is_file(), i["src"]


def test_the_offline_script_cleans_up_after_itself():
    src = (DOCS / "sw.js").read_text(encoding="utf-8")
    assert "skipWaiting" in src and "clients.claim" in src and "caches.delete" in src      # a new version takes over at once
    assert "unregister" in src                                                               # the comment says how to switch it off


def test_the_first_page_ever_opened_is_kept_too():
    """On the first visit the script starts after the page has loaded, so nothing of that page went through it.
    The page then hands over the list of what it loaded; this site's files are fetched again and kept."""
    got = sw("""const c = fakeCache(); const asked = [];
      await SW.keep(["https://example.org/build.html", "https://example.org/og/og.css", "https://cdn.example/x.js", "https://example.org/gone.png"],
                    "https://example.org", {fetch: async u => { asked.push(u); return u.endsWith("gone.png") ? res("", {ok: false, status: 404}) : res("body of " + u); }, cache: c});
      return [asked, [...c.m.keys()]];""")
    assert got[0] == ["https://example.org/build.html", "https://example.org/og/og.css", "https://example.org/gone.png"]
    assert got[1] == ["https://example.org/build.html", "https://example.org/og/og.css"]
    og = (DOCS / "og" / "og.js").read_text(encoding="utf-8")
    assert 'getEntriesByType("resource")' in og and "postMessage" in og


def test_after_one_slow_answer_saved_files_are_shown_at_once_for_a_while():
    """A page is a document plus its files: if each of them waited out the slow network in turn, a saved page would
    take the wait twice. After the first wait, saved copies are used straight away for half a minute (and still
    refreshed behind the scenes); then the network gets its chance again."""
    got = sw("""const c = fakeCache({"https://example.org/build.html": res("page"), "https://example.org/og/og.css": res("css")});
      let clock = 1000, waits = 0, fetched = 0;
      const deps = {fetch: () => { fetched++; return never(); }, cache: c, setTimeout: (f, ms) => { waits++; f(); }, now: () => clock};
      const a = await SW.networkFirst(req("https://example.org/build.html", {mode: "navigate"}), deps);
      const b = await SW.networkFirst(req("https://example.org/og/og.css"), deps);
      const first = [a.body, b.body, waits, fetched];
      clock += 31000;
      await SW.networkFirst(req("https://example.org/og/og.css"), deps);
      return [first, waits];""")
    assert got[0] == ["page", "css", 1, 2]          # one wait for two files; both were still asked for
    assert got[1] == 2                              # 31 s later the network is tried first again


def test_a_fast_network_is_never_mistaken_for_a_slow_one():
    """The wait timer still fires after the network has answered. That must not switch to saved copies:
    an online visitor would get yesterday's page for half a minute."""
    got = sw("""const c = fakeCache({"https://example.org/build.html": res("old")});
      const timers = []; let n = 0;
      const deps = {fetch: async () => res("new " + (++n)), cache: c, setTimeout: (f, ms) => timers.push(f), now: () => 1000};
      const a = await SW.networkFirst(req("https://example.org/build.html", {mode: "navigate"}), deps);
      timers.forEach(f => f());                                  // 4 s later: the timer of the answered request fires
      const b = await SW.networkFirst(req("https://example.org/build.html", {mode: "navigate"}), deps);
      return [a.body, b.body];""")
    assert got == ["new 1", "new 2"]


# --- the control app's web demo (docs/app): Python is downloaded from a content network; say so when that fails ------

def node_run(code: str):
    out = subprocess.run([node, "-"], input=code, capture_output=True, text=True, timeout=60, encoding="utf-8")
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def test_web_demo_worker_explains_a_failed_python_download():
    """Offline, or a school network that blocks the content network: `importScripts` throws before anything else
    runs. The page showed "Starting…" for ever. Now the worker says what failed and answers every request."""
    worker = (DOCS / "app" / "worker.js").read_text(encoding="utf-8")
    got = node_run("""const sent = [];
      globalThis.importScripts = () => { throw new Error("NetworkError: failed to load"); };
      globalThis.postMessage = m => sent.push(m);
      globalThis.fetch = () => Promise.reject(new Error("no network"));
      """ + worker + """
      (async () => { await new Promise(f => setTimeout(f, 20));
        await onmessage({ data: { id: 7, method: "GET", path: "/api/state", query: "", body: "" } });
        console.log(JSON.stringify(sent)); })();""")
    status = [m for m in got if m.get("type") == "status"][-1]
    assert status["failed"] is True and "cdn.jsdelivr.net" in status["text"] and "reload" in status["text"]
    answer = next(m for m in got if m.get("id") == 7)
    assert answer["status"] == 503 and "cdn.jsdelivr.net" in json.loads(answer["body"])["error"]


def test_web_demo_page_shows_the_reason_and_stops_waiting():
    browser = (DOCS / "app" / "browser.js").read_text(encoding="utf-8")
    got = node_run("""const els = { loading: { textContent: "Connecting to the app…" }, "conn-text": { textContent: "Starting…" } };
      let w; globalThis.Worker = class { constructor() { w = this; this.posted = []; } postMessage(m) { this.posted.push(m); } };
      globalThis.window = globalThis; globalThis.location = { href: "https://example.org/app/index.html" };
      globalThis.document = { getElementById: id => els[id] || null };
      globalThis.fetch = () => Promise.reject(new Error("real network not expected"));
      """ + browser + """
      (async () => {
        const early = window.fetch("/app/api/state");                 // asked before the failure is known
        w.onmessage({ data: { type: "status", text: "Couldn't download Python for the browser (cdn.jsdelivr.net).", failed: true } });
        const a = await early, b = await window.fetch("/app/api/state");
        const first = [a.status, (await a.json()).error, b.status, els.loading.textContent, els["conn-text"].textContent];
        els.loading.textContent = "x"; w.onerror({ message: "worker.js: script error" });
        console.log(JSON.stringify([first, els.loading.textContent])); })();""")
    first, after_error = got
    assert first[0] == 503 and "cdn.jsdelivr.net" in first[1] and first[2] == 503
    assert "cdn.jsdelivr.net" in first[3] and first[4] == "Demo not started"
    assert "could not start" in after_error.lower()                  # any other worker failure is shown too
