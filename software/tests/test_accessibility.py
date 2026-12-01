"""Accessibility floor for every page of the website and the control app (WCAG 2.2 level AA, the parts a
static check can prove). The full audit, with a browser, is `python tools/a11y_audit.py` (see wiki Accessibility)."""
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGES = sorted((ROOT / "docs").glob("*.html")) + [ROOT / "software/src/opengonio/app/static/index.html"]
VOID = {"img", "input", "br", "hr", "meta", "link", "source", "area", "col", "wbr", "circle", "path", "rect", "line"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.stack, self.ids, self.label_for = [], [], [], set()
        self.text = {}                                   # index of an open button/a/label -> its text

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        i = len(self.tags)
        self.tags.append((tag, a, [t for t, _ in self.stack]))
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "label" and "for" in a:
            self.label_for.add(a["for"])
        if tag not in VOID:
            self.stack.append((tag, i))
        for _, j in self.stack:
            if tag == "img" and a.get("alt"):
                self.text[j] = self.text.get(j, "") + a["alt"]
            if tag == "svg" and a.get("aria-label"):
                self.text[j] = self.text.get(j, "") + a["aria-label"]

    def handle_endtag(self, tag):
        for k in range(len(self.stack) - 1, -1, -1):
            if self.stack[k][0] == tag:
                del self.stack[k:]
                return

    def handle_data(self, data):
        for _, j in self.stack:
            self.text[j] = self.text.get(j, "") + data.strip()


def parse(path):
    p = Page()
    p.feed(path.read_text(encoding="utf-8"))
    return p


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.name)
def test_page_structure(path):
    p = parse(path)
    by = lambda t: [(a, anc) for tag, a, anc in p.tags if tag == t]
    assert by("html")[0][0].get("lang"), "language of the page (3.1.1)"
    assert by("title"), "page title (2.4.2)"
    vp = [a for a, _ in by("meta") if a.get("name") == "viewport"][0]["content"]
    assert "user-scalable=no" not in vp and "maximum-scale=1" not in vp, "zoom must stay possible (1.4.4)"
    assert by("main") or any(a.get("role") == "main" for _, a, _ in p.tags), "main landmark (1.3.1)"
    assert len(by("h1")) == 1, "one h1 (1.3.1)"
    dup = {i for i in p.ids if p.ids.count(i) > 1}
    assert not dup, f"duplicate ids {dup} (4.1.2)"
    for a, _ in by("img"):
        assert "alt" in a, f"img without alt: {a.get('src')} (1.1.1)"
    first_link = by("a")[0][0]
    assert first_link.get("href", "").startswith("#") and "skip" in first_link.get("class", ""), "skip link first (2.4.1)"


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.name)
def test_controls_have_names(path):
    p = parse(path)
    for i, (tag, a, anc) in enumerate(p.tags):
        named = a.get("aria-label") or a.get("aria-labelledby") or a.get("title")
        if tag == "button" or (tag == "a" and "href" in a):
            assert named or p.text.get(i), f"{tag} without a name: {a} (4.1.2)"
        if tag in ("input", "select", "textarea") and a.get("type") not in ("hidden", "submit", "button"):
            assert named or "label" in anc or a.get("id") in p.label_for, f"{tag} without a label: {a} (3.3.2)"
        if a.get("role") == "slider":
            assert {"aria-valuenow", "aria-valuemin", "aria-valuemax"} <= set(a), f"slider values: {a.get('id')} (4.1.2)"
        if tag == "canvas":
            assert named or a.get("role") in ("img", "application") or a.get("aria-hidden") == "true", f"canvas: {a.get('id')} (1.1.1)"
        assert not (a.get("tabindex", "0").lstrip("-").isdigit() and int(a.get("tabindex", "0")) > 0), "no positive tabindex (2.4.3)"


def lum(hexc):
    c = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def themes():
    """The colour tokens of each theme block in og.css: [(name, {token: #hex})]."""
    css = (ROOT / "docs/og/og.css").read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"([^{}]*)\{([^{}]*--ground:[^{}]*)\}", css):
        tok = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\b", m.group(2)))
        out.append((" ".join(m.group(1).split())[-40:], tok))
    return out


def test_text_colours_meet_contrast_in_every_theme():
    ts = themes()
    assert len(ts) >= 2                                              # dark and light
    for name, t in ts:
        grounds = [v for k, v in t.items() if k.startswith("ground")]
        for g in grounds:
            assert contrast(t["ink"], g) >= 4.5, (name, "ink", g)          # body text (1.4.3)
            if "ink-2" in t:
                assert contrast(t["ink-2"], g) >= 4.5, (name, "ink-2", g)  # secondary text
        if "ink-3" in t:
            assert contrast(t["ink-3"], t["ground"]) >= 3.0, (name, "ink-3")   # large text and marks only (1.4.11)


def test_motion_can_be_reduced_and_focus_is_visible():
    og = (ROOT / "docs/og/og.css").read_text(encoding="utf-8")
    assert "prefers-reduced-motion: reduce" in og                     # 2.3.3
    assert ":focus-visible" in og                                     # 2.4.7
    for js in ("docs/og/og.js", "docs/og/xr.js"):
        assert "prefers-reduced-motion" in (ROOT / js).read_text(encoding="utf-8"), js
