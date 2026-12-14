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
    ("Learn", [("./", "Start"), ("light.html", "How light reflects"), ("lab.html", "Lab"), ("network.html", "Neural network, step by step"), ("derivation.html", "The whole calculation, one page"), ("pipeline.html", "Measurement to passport, every step"),
               ("inside.html", "Inside the project")]),
    ("Build", [("build.html", "Build book"), ("wiring.html", "Wiring guide"), ("power.html", "Power wiring"),
               ("controller.html", "Controller wiring"), ("machine.html", "Machine wiring"), ("addons.html", "Hub add-ons")]),
    ("Use", [("app/", "Control app"), ("render.html", "Render"), ("xr.html", "AR and VR")]),
    ("Project", [("explore/", "Project map"), (f"{REPO}/blob/main/paper/build/opengonio.pdf", "Paper (PDF)"),
                 (f"{REPO}/wiki", "Wiki"), (REPO, "GitHub")]),
]
# Reading order for the "Next" link; after the last page comes the control app.
PATH = ["./", "light.html", "lab.html", "network.html", "derivation.html", "pipeline.html", "inside.html", "build.html", "wiring.html", "power.html", "controller.html",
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
    out += [" </nav>", ' <button class="btn theme" type="button" data-theme-toggle><span data-theme-label>Light</span></button>', "</header>"]
    return "\n".join(out)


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
    if "--check" in sys.argv and stale:
        print("navigation out of date (run `make build`): " + ", ".join(stale))
        return 1
    print(f"site navigation: {len(stale)} page(s) rewritten" if stale else "site navigation: up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
