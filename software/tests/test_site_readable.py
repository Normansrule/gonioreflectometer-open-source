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
