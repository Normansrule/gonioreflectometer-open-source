#!/usr/bin/env python3
"""Website navigation: one definition, written into every docs/*.html (`make build`).

Each page gets, between marker comments:
  <!-- sitenav -->   the header: logo, four menus (Learn, Build, Use, Project), theme button. The menus are
                     <details> elements, so they open without any script; og/nav.js only closes them (Escape, a click
                     outside). The link of the page itself carries aria-current="page" and its menu is marked.
  <!-- sitefoot -->  a "Next" link (the pages in reading order) and every page again as a small site map.
A page's own section links stay in the page, in <nav class="onpage">, right after the header: this tool only moves
them there the first time it meets an old header.

    python tools/site_nav.py            rewrite the pages
    python tools/site_nav.py --check    exit 1 if a page is out of date
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Normansrule/Gonioreflectometer-Open-Source"

# Menu -> (href, label). Every docs/*.html is in exactly one menu (tests/test_site_nav.py).
GROUPS: list[tuple[str, list[tuple[str, str]]]] = [
    ("Learn", [("./", "Start"), ("light.html", "How light reflects"), ("lab.html", "Lab"), ("network.html", "Neural network, step by step"), ("derivation.html", "The whole calculation, one page"), ("pipeline.html", "Measurement to passport, every step"), ("guide.html", "The guide: ask, and see every step"),
               ("inside.html", "Inside the project")]),
    ("Build", [("build.html", "Build book"), ("wiring.html", "Wiring guide"), ("power.html", "Power wiring"),
               ("controller.html", "Controller wiring"), ("machine.html", "Machine wiring"), ("addons.html", "Hub add-ons")]),
    ("Use", [("app/", "Control app"), ("render.html", "Render"), ("xr.html", "AR and VR")]),
    ("Project", [("explore/", "Project map"), (f"{REPO}/blob/main/paper/build/opengonio.pdf", "Paper (PDF)"),
                 (f"{REPO}/wiki", "Wiki"), (REPO, "GitHub")]),
]
# Reading order for the "Next" link; after the last page comes the control app.
PATH = ["./", "light.html", "lab.html", "network.html", "derivation.html", "pipeline.html", "guide.html", "inside.html", "build.html", "wiring.html", "power.html", "controller.html",
        "machine.html", "addons.html", "render.html", "xr.html", "app/"]
LABEL = {href: label for _, items in GROUPS for href, label in items}


def _href(name: str) -> str:
    return "./" if name == "index.html" else name


def header(name: str, cls: str) -> str:
    me = _href(name)
    out = [f'<header class="{cls}">', ' <a class="mark display" href="./"' + (' aria-label="OpenGonio home"' if cls == "top" else "") + ">OpenGonio</a>",
           ' <nav class="sn" aria-label="Site">']
    for group, items in GROUPS:
        here = any(h == me for h, _ in items)
        links = "".join(f'<a href="{h}"' + (' aria-current="page"' if h == me else "") + f">{label}</a>" for h, label in items)
        out.append(f'  <details name="sn"><summary' + (' aria-current="true"' if here else "") + f'>{group}</summary><div class="menu">{links}</div></details>')
    out += [" </nav>", ' <button class="btn sn-find" type="button" data-search aria-haspopup="dialog" aria-keyshortcuts="/">Search <kbd aria-hidden="true">/</kbd></button>',
            ' <button class="btn theme" type="button" data-theme-toggle><span data-theme-label>Light</span></button>', "</header>", SEARCH]
    return "\n".join(out)


SEARCH = """<dialog class="sn-dialog" id="sn-search" aria-labelledby="sn-search-h">
 <form method="dialog">
  <div class="sn-row"><label id="sn-search-h" for="sn-q">Search pages and sections</label><button class="btn" type="submit">Close</button></div>
  <input id="sn-q" type="search" autocomplete="off" spellcheck="false" role="combobox" aria-expanded="true" aria-controls="sn-results" aria-autocomplete="list" placeholder="wiring, bearing, passport …">
  <p class="sn-status" id="sn-status" role="status" aria-live="polite"></p>
  <ul id="sn-results" role="listbox" aria-label="Results"></ul>
  <p class="sn-hint">↑ ↓ move · Enter opens · Esc closes · <kbd>/</kbd> opens this from any page</p>
 </form>
</dialog>"""


def _plain(html: str) -> str:
    import html as _html
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", html))).strip()


def index() -> list[dict]:
    """What the search looks through: every page of the menus, then each page's own sections (its row of section
    links, and headings that carry an id)."""
    rows, sections = [], []
    for group, items in GROUPS:
        for href, label in items:
            rows.append({"t": label, "u": href, "g": group, "k": "page"})
            page = ROOT / "docs" / ("index.html" if href == "./" else href)
            if not page.is_file():                                     # the web demo and other folders: a page of the menu, no sections here
                continue
            text = page.read_text(encoding="utf-8")
            about = re.search(r'<meta name="description" content="([^"]*)"', text)
            if about:
                rows[-1]["x"] = _plain(about.group(1))                 # searched, not shown
            seen = set()
            own = re.search(r'<nav class="onpage"[^>]*>(.*?)</nav>', text, re.S)
            found = re.findall(r'<a href="#([\w-]+)"[^>]*>(.*?)</a>', own.group(1), re.S) if own else []
            found += re.findall(r'<h2[^>]*\bid="([\w-]+)"[^>]*>(.*?)</h2>', text, re.S)
            found += [(a, t) for a, t in re.findall(r'<section[^>]*\bid="([\w-]+)"[^>]*>\s*(?:<[^h][^>]*>\s*)*<h2[^>]*>(.*?)</h2>', text, re.S)]
            for anchor, title in found:
                title = _plain(title)
                if anchor in seen or not title or len(title) > 80:
                    continue
                seen.add(anchor)
                sections.append({"t": title, "u": f"{href}#{anchor}", "g": group, "k": "section", "p": label})
    book = ROOT / "docs" / "build-book.js"                           # every step of the build, by its title and its text
    if book.exists():
        import json
        raw = book.read_text(encoding="utf-8")
        steps = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])["steps"]
        for k, step in enumerate(steps, 1):
            sections.append({"t": step["title"], "u": f"build.html#step-{k}", "g": "Build", "k": "section", "p": f"Build step {k} of {len(steps)}",
                             "x": _plain(" ".join(step.get("text", [])))[:600]})
    return rows + sections


def index_js() -> str:
    import json
    return ("/* Written by tools/site_nav.py (make build): the pages and sections the site search looks through. */\n"
            "window.OG_INDEX = " + json.dumps(index(), ensure_ascii=False, indent=0) + ";\n")


def footer(name: str) -> str:
    me = _href(name)
    nxt = PATH[PATH.index(me) + 1]
    cols = "".join("<div><b>" + group + "</b>" + "".join(f'<a href="{h}"' + (' aria-current="page"' if h == me else "") + f">{label}</a>" for h, label in items) + "</div>"
                   for group, items in GROUPS)
    nxt_row = f' <p class="next-row"><a class="next-page" href="{nxt}">Next: {LABEL[nxt]} <span aria-hidden="true">→</span></a></p>'
    if name == "index.html":                                   # the first page's footer has its own columns of links
        return nxt_row
    return nxt_row + f'\n <nav class="sitemap" aria-label="All pages">{cols}</nav>'


def _between(text: str, name: str, body: str) -> str:
    a, b = f"<!-- {name} -->", f"<!-- /{name} -->"
    return text[:text.index(a) + len(a)] + "\n" + body + "\n" + text[text.index(b):]


def apply(text: str, name: str) -> str:
    """The page with its head lines, header block and footer block as this file defines them. Idempotent."""
    if "og/nav.css" not in text:
        text = text.replace('<link rel="stylesheet" href="og/og.css">', '<link rel="stylesheet" href="og/og.css">\n<link rel="stylesheet" href="og/nav.css">', 1)
    if "og/nav.js" not in text:
        text = text.replace('<script src="og/og.js"></script>', '<script src="og/og.js"></script>\n<script src="og/nav.js" defer></script>', 1)
    if "og/search.js" not in text:
        text = text.replace('<script src="og/nav.js" defer></script>', '<script src="og/nav.js" defer></script>\n<script src="og/site-index.js" defer></script>\n<script src="og/search.js" defer></script>', 1)
    if "<!-- sitenav -->" not in text:                          # an old header: keep its section links as the page's own row
        m = re.search(r'<header class="(bar|top)">.*?</header>', text, re.S)
        own = re.search(r'<nav aria-label="(?!Pages")[^"]*">(.*?)</nav>', m.group(0), re.S)
        onpage = f'\n<nav class="onpage" aria-label="On this page">{own.group(1).strip()}</nav>' if own else ""
        text = text[:m.start()] + "<!-- sitenav -->\n<!-- /sitenav -->" + onpage + text[m.end():]
    cls = "top" if name == "index.html" else "bar"
    text = _between(text, "sitenav", header(name, cls))
    if "<!-- sitefoot -->" not in text:
        old = re.search(r'\s*<nav aria-label="Pages">.*?</nav>', text[text.index("<footer"):], re.S)
        at = text.index("<footer")
        if old:                                                # the old flat list of pages
            text = text[:at + old.start()] + "\n <!-- sitefoot -->\n <!-- /sitefoot -->" + text[at + old.end():]
        else:                                                  # the first page: its footer has its own columns
            end = text.index(">", at) + 1
            text = text[:end] + "\n <!-- sitefoot -->\n <!-- /sitefoot -->" + text[end:]
    return _between(text, "sitefoot", footer(name))


def main() -> int:
    stale = []
    for p in sorted((ROOT / "docs").glob("*.html")):
        old = p.read_text(encoding="utf-8")
        new = apply(old, p.name)
        if new != old:
            stale.append(p.name)
            if "--check" not in sys.argv:
                p.write_text(new, encoding="utf-8")
    target, js = ROOT / "docs" / "og" / "site-index.js", index_js()
    if not target.exists() or target.read_text(encoding="utf-8") != js:
        stale.append("og/site-index.js")
        if "--check" not in sys.argv:
            target.write_text(js, encoding="utf-8")
    if "--check" in sys.argv and stale:
        print("navigation out of date (run `make build`): " + ", ".join(stale))
        return 1
    print(f"site navigation: {len(stale)} page(s) rewritten" if stale else "site navigation: up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
