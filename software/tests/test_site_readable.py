"""Text that can always be read whole. Found with a browser scan of every page and the app at six widths
(2026-12-15): on screens from about 1650 px the start page's headline lost its last letters ("gonioreflectome"),
on phones the start page's panels were cut after four lines, and in the app two runs of the same minute had the
same shortened name. These rules keep the causes out; the scan itself needs a browser and is run by hand."""
import re
from pathlib import Path

from opengonio.app.server import STATIC

ROOT = Path(__file__).resolve().parents[2]
SITE = (ROOT / "docs" / "og" / "site.css").read_text(encoding="utf-8")
APP = (STATIC / "app.css").read_text(encoding="utf-8")


def rule(css: str, selector: str) -> str:
    found = re.findall(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert found, selector
    return " ".join(found)


def test_the_headline_is_sized_from_its_own_column_so_its_longest_word_fits():
    assert "container-type: inline-size" in rule(SITE, ".hero-copy")
    sizes = re.findall(r"font-size:\s*([^;]+);", rule(SITE, ".hero h1"))
    assert any("cqi" in s for s in sizes) and "cqi" not in sizes[0]         # an older browser keeps the first, fixed size
    share = float(re.search(r"([\d.]+)cqi", " ".join(sizes)).group(1)) / 100
    assert share * 8.44 < 0.97          # "gonioreflectometer" is 8.44 times the font size wide in the display face: it must fit the column


def test_no_paragraph_of_the_site_is_cut_after_a_number_of_lines():
    for css in sorted((ROOT / "docs" / "og").glob("*.css")):
        assert "line-clamp" not in css.read_text(encoding="utf-8"), css.name


def test_a_runs_name_and_the_device_lines_are_shown_whole_in_the_app():
    name = rule(APP, ".runlist button span:first-child")
    assert "ellipsis" not in name and "nowrap" not in name and "overflow-wrap: anywhere" in name
    for selector in (".dev-part", ".dev-st", ".dev-d"):
        assert "ellipsis" not in rule(APP, selector) and "nowrap" not in rule(APP, selector), selector


def test_the_photo_check_finds_the_photos_of_a_run_made_in_several_passes(tmp_path):
    import numpy as np

    from opengonio import imageio
    from opengonio.app.server import App
    from opengonio.gantry.config import load_config
    app = App(load_config(), tmp_path / "runs", str(tmp_path / "calibration.yaml"))
    run = tmp_path / "runs" / "20261215-000000_active_96"
    for sub, count in (("pass0", 3), ("pass1", 2)):
        (run / sub).mkdir(parents=True)
        for k in range(count):
            imageio.write_png(run / sub / f"img_{k:04d}.png", np.full((40, 60), 90, np.uint8))
    (run / "manifest.json").write_text("{}", encoding="utf-8")
    got = app.run_photos(run.name)
    assert got["photos"] == 5 and [r["name"] for r in got["rows"]][:2] == ["pass0/img_0000.png", "pass0/img_0001.png"]


def test_charts_drawn_on_the_lab_page_are_laid_out_at_the_width_they_are_shown():
    """A chart drawn 900 px wide and shrunk to a phone showed 12 px labels at 4 px. The mirror and lamp charts are
    laid out in screen pixels (their title wraps), and the labels of the machine view and the lobe grow with the shrink."""
    page = (ROOT / "docs" / "lab.html").read_text(encoding="utf-8")
    chart = page[page.index("function chart(cv, pts, opts)"):page.index("function draw()", page.index("function chart(cv, pts, opts)"))]
    assert "cv.clientWidth" in chart and "W = cv.width" not in chart and "setTransform(dpr" in chart
    assert "wrapLines(" in chart and "ResizeObserver" in page[page.index("function chart(cv, pts, opts)"):]
    text = page[page.index("function text(v, t, col"):page.index("function text(v, t, col") + 300]
    assert "shown(cv)" in text
    assert "shown(lc)" in page[page.index('const lc = document.getElementById("lobe")'):]


def test_the_render_charts_legend_and_title_do_not_share_a_line_on_a_phone():
    js = (ROOT / "docs" / "og" / "render-page.js").read_text(encoding="utf-8")
    part = js[js.index('const cv = $("chart")'):js.index('const cv = $("chart")') + 3200]
    assert "narrow" in part and "Tm = narrow ?" in part


def test_ray_labels_on_the_light_page_keep_clear_of_each_other_and_the_notice_wraps():
    """At small angles the normal, the light ray and the mirror direction end at nearly the same place; found by
    stepping every slider (tools/canvas_text_audit.py). The 'not measurable' notice was wider than a phone's canvas."""
    js = (ROOT / "docs" / "og" / "light.js").read_text(encoding="utf-8")
    trace = js[js.index("function traceDraw()"):js.index("function traceDraw()") + 2600]
    assert "placed" in trace and "hits(" in trace
    assert "Not measurable at this pose: an angle is 90° or more." not in js.replace("\n", " ") or "notice(" in js
    assert "notice(" in js
