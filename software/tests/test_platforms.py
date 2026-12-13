"""The software on other systems: guards that run here for faults that would show on Windows, macOS or a phone."""
import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "software" / "src" / "opengonio"


def run_cli(args, encoding):
    env = {**os.environ, "PYTHONIOENCODING": encoding, "PYTHONUTF8": "0"}
    code = f"import sys; from opengonio.cli import main; sys.exit(main({args!r}))"
    return subprocess.run([sys.executable, "-c", code], capture_output=True, env=env, cwd=ROOT, timeout=120)


@pytest.mark.parametrize("args", [["bringup"], ["doctor"], ["twin", "params"], ["scan", "plan"]])
def test_commands_do_not_crash_on_a_console_that_cannot_print_every_symbol(args):
    """A Windows console or a redirected output often cannot encode an arrow or a degree sign. The text may lose
    the symbol; the command must not end in a traceback."""
    if args[0] == "twin":
        pytest.importorskip("mujoco")
    r = run_cli(args, "ascii")
    err = r.stderr.decode("ascii", "replace")
    assert "UnicodeEncodeError" not in err and "Traceback" not in err, err[-400:]
    assert r.stdout                                                     # and it still says something


# --- text files: always UTF-8, whatever the system default (cp1252 on many Windows machines) -------------------------

NOT_FILES = {"os", "webbrowser", "Image", "tarfile", "zipfile", "gzip", "wave", "shelve", "io", "urllib", "socket"}


def default_encoding_calls(src: str) -> list[tuple[int, str]]:
    """(line, what) for each text read or write that would use the system's default encoding."""
    out = []
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
        kws = {k.arg for k in node.keywords}
        if "encoding" in kws or None in kws:                               # explicit, or passed on with **kwargs
            continue
        if name == "read_text" and isinstance(f, ast.Attribute) and not node.args:
            out.append((node.lineno, "read_text()"))
        elif name == "write_text" and isinstance(f, ast.Attribute) and len(node.args) == 1:
            out.append((node.lineno, "write_text()"))
        elif name == "open" and (isinstance(f, ast.Name) or not (isinstance(f.value, ast.Name) and f.value.id in NOT_FILES)):
            pos = 1 if isinstance(f, ast.Name) else 0                      # where the mode sits: open(p, "r") / p.open("r")
            if isinstance(f, ast.Name) and not node.args:
                continue
            if len(node.args) > pos and not isinstance(node.args[pos], ast.Constant):
                continue                                                   # mode decided at run time: not judged here
            mode = node.args[pos].value if len(node.args) > pos else None
            mode = next((k.value.value for k in node.keywords if k.arg == "mode" and isinstance(k.value, ast.Constant)), mode)
            if mode is None or (isinstance(mode, str) and "b" not in mode):
                out.append((node.lineno, "open()"))
        elif name in ("run", "check_output", "Popen", "check_call") and isinstance(f, ast.Attribute) \
                and isinstance(f.value, ast.Name) and f.value.id == "subprocess" \
                and any(k.arg in ("text", "universal_newlines") and getattr(k.value, "value", False) for k in node.keywords):
            out.append((node.lineno, "subprocess text"))
    return out


def test_the_encoding_check_itself_sees_the_fault():
    bad = "from pathlib import Path\nPath('a').read_text()\nopen('a')\nPath('a').write_text('x')\nopen('a', 'w')\n" \
          "import subprocess\nsubprocess.run(['x'], text=True)\n"
    assert [w for _, w in default_encoding_calls(bad)] == ["read_text()", "open()", "write_text()", "open()", "subprocess text"]
    good = "from pathlib import Path\nPath('a').read_text(encoding='utf-8')\nopen('a', 'rb')\nopen('a', encoding='utf-8')\n" \
           "import subprocess\nsubprocess.run(['x'], text=True, encoding='utf-8')\nimport webbrowser\nwebbrowser.open('u')\n"
    assert default_encoding_calls(good) == []


def test_no_text_file_is_read_or_written_with_the_system_default_encoding():
    """Windows decodes with its code page unless told otherwise: "°" in a YAML comment or a run record then breaks."""
    found = []
    for folder in ("software/src/opengonio", "tools", "software/packaging", "scripts"):
        for p in sorted((ROOT / folder).rglob("*.py")):
            if "data/firmware" in p.as_posix():                             # MicroPython for the hub, not this Python
                continue
            found += [f"{p.relative_to(ROOT)}:{line} {what}" for line, what in default_encoding_calls(p.read_text(encoding="utf-8"))]
    assert not found, "add encoding=\"utf-8\":\n" + "\n".join(found)


def test_text_files_keep_one_line_ending_on_every_system():
    """Git for Windows checks text out with CRLF unless told otherwise: the shell scripts then fail and generated
    files differ from the checked-in ones."""
    rules = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "* text=auto eol=lf" in rules
    assert any(r.split()[:2] == ["exports/bom/opengonio-bom.csv", "-text"] for r in rules if r.strip())   # a spreadsheet export: CRLF on purpose
    crlf = [p.relative_to(ROOT).as_posix() for pat in ("scripts/*.sh", "firmware/**/*.py", "firmware/**/*.txt", "Makefile")
            for p in ROOT.glob(pat) if b"\r\n" in p.read_bytes()]
    assert not crlf, crlf


# --- phones (iPhone Safari, Android Chrome): what a static check can hold on to ---------------------------------------

DOCS = ROOT / "docs"
APP_STATIC = ROOT / "software" / "src" / "opengonio" / "app" / "static"
PAGES = sorted(DOCS.glob("*.html")) + [APP_STATIC / "index.html"]


def css(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_every_page_fits_a_phone_and_can_go_on_its_home_screen():
    for p in PAGES:
        t = p.read_text(encoding="utf-8")
        assert 'name="viewport" content="width=device-width, initial-scale=1"' in t, p.name   # and zoom stays allowed
        assert "user-scalable=no" not in t and "maximum-scale" not in t, p.name                # WCAG 1.4.4
        assert 'rel="apple-touch-icon"' in t, p.name                                           # iPhone home-screen icon
        icon = re.search(r'rel="apple-touch-icon" href="([^"]+)"', t).group(1)
        assert (p.parent / icon).is_file(), (p.name, icon)


def test_form_fields_do_not_make_an_iphone_zoom_the_page():
    """iOS Safari zooms the whole page when a field with text under 16 px takes focus, and does not zoom back."""
    og = css("docs/og/og.css")
    block = og[og.index("@media (pointer: coarse)"):]
    block = block[:block.index("\n}") + 2]
    assert "select" in block and "textarea" in block and "input" in block and "font-size: max(16px, 1em)" in block


def test_small_links_and_buttons_get_a_24_px_target():
    """WCAG 2.2, 2.5.8: found at phone sizes on 2026-11-30 (footer links 22 px high, 'Lab' 23 px wide, the axis
    buttons of the first page 20 px wide, the step numbers of the build book, the app's 'Blocked' line)."""
    og, site, guide = css("docs/og/og.css"), css("docs/og/site.css"), css("docs/og/guide.css")
    app = css("software/src/opengonio/app/static/app.css")
    def rule(sheet, selector):
        i = sheet.index(selector + " {")
        return sheet[i:sheet.index("}", i)]
    foot = rule(og, ".site-foot nav a")
    assert "min-height: 24px" in foot and "min-width: 24px" in foot
    assert "min-width: 24px" in rule(site, ".top a:not(.mark)") and "min-width: 24px" in rule(guide, ".bar nav a")
    assert "min-width: 24px" in rule(css("docs/og/lab.css"), ".bar nav a")
    assert "min-width: 24px" in rule(site, ".story-index button")
    assert "min-height: 24px" in rule(guide, ".ev-step h4 a") and "min-height: 24px" in rule(guide, ".g-head .legend a")
    assert "min-height: 24px" in rule(app, ".light summary")


def test_the_first_page_header_fits_a_phone_held_sideways():
    """740 px wide: ten links and the theme button needed 833 px. The extra links now leave below 880 px."""
    site = css("docs/og/site.css")
    assert "@media (max-width: 880px) { .top .hide-s { display: none; } }" in site
    assert "@media (max-width: 640px) { .top .hide-s" not in site


def test_long_file_paths_wrap_on_a_narrow_phone():
    """inside.html at 320 px: a module's file path ran 60 px past the screen edge."""
    inside = css("docs/og/inside.css")
    i = inside.index("details.in-item p a {")
    assert "overflow-wrap: anywhere" in inside[i:inside.index("}", i)]
    j = inside.index("main code {")                                          # and a long command or path in the text, by 3 px
    assert "overflow-wrap: anywhere" in inside[j:inside.index("}", j)]


def test_pages_say_what_they_do_without_webxr():
    """iPhone Safari has no WebXR: the trainer must still open, in its on-screen 3D mode, and say so."""
    js = (DOCS / "og" / "xr.js").read_text(encoding="utf-8")
    assert "navigator.xr" in js and "isSessionSupported" in js
    html = (DOCS / "xr.html").read_text(encoding="utf-8")
    assert "iPhone" in html and "on-screen" in html


def test_binary_files_are_never_given_new_line_endings():
    """`text=auto` guesses from a file's first bytes. Every binary type in the repository is named, so a guess is
    never what keeps a picture, a mesh or a PDF intact."""
    rules = (ROOT / ".gitattributes").read_text(encoding="utf-8").split()
    named = {rules[i][2:] for i in range(len(rules) - 1) if rules[i].startswith("*.") and rules[i + 1] == "binary"}
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if listed.returncode != 0:
        pytest.skip("not a git checkout")
    unnamed = set()
    for rel in listed.stdout.splitlines():
        p = ROOT / rel
        if p.is_file() and not rel.startswith("data/") and b"\x00" in p.read_bytes()[:8000] and p.suffix[1:] not in named:
            unnamed.add(p.suffix or rel)
    assert not unnamed, f"add to .gitattributes as binary: {sorted(unnamed)}"


# --- macOS: bash 3.2 and BSD tools ------------------------------------------------------------------------------------

GNU_ONLY = [r"cp --parents", r"sed -i(?! (''|\"\"|-e ))(?=\s)", r"grep -[a-zA-Z]*P\b", r"readlink -f", r"\bdate -d\b", r"stat -c\b",
            r"xargs -r\b", r"sort -V\b", r"\bsha256sum\b", r"\bnproc\b", r"\btac\b", r"find [^|;\n]* -printf", r"head -n -\d",
            r"base64 -w"]
BASH4 = [r"declare -A", r"\bmapfile\b", r"\breadarray\b", r"\$\{\w+(,,|\^\^)\}", r"\|&", r"\bcoproc\b", r"shopt -s globstar"]
LINUX_ONLY_SCRIPTS = {"ci_local.sh"}            # replays GitHub's Linux machine on purpose


def portability_faults(text: str) -> list[str]:
    code = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    return [pat for pat in GNU_ONLY + BASH4 if re.search(pat, code)]


def test_the_portability_check_itself_sees_the_fault():
    assert portability_faults("cp --parents a b/\n") == [GNU_ONLY[0]]
    assert portability_faults("sed -i 's/a/b/' f\n") == [GNU_ONLY[1]]           # BSD sed needs sed -i ''
    assert portability_faults("declare -A m\n") == [BASH4[0]]
    assert portability_faults("# cp --parents in a comment\nsed -i '' 's/a/b/' f\ncp -a x y\n") == []


def test_scripts_and_makefile_run_with_the_tools_a_mac_has():
    """macOS ships bash 3.2 and BSD cp, sed, stat, date. `make setup` and `make build` are offered to Mac users."""
    found = {}
    for p in [ROOT / "Makefile", *sorted((ROOT / "scripts").glob("*.sh"))]:
        if p.name in LINUX_ONLY_SCRIPTS:
            continue
        faults = portability_faults(p.read_text(encoding="utf-8"))
        if faults:
            found[p.name] = faults
    assert not found, found


# --- camera on Windows and macOS: the OpenCV path, with a stand-in for the camera ----------------------------------

from types import SimpleNamespace                                                      # noqa: E402

from opengonio.camera.uvc import CameraSettings, CameraSettingsError, opencv_configure  # noqa: E402

CV = SimpleNamespace(CAP_PROP_AUTO_EXPOSURE=21, CAP_PROP_EXPOSURE=15, CAP_PROP_GAIN=14, CAP_PROP_AUTO_WB=44, CAP_PROP_WB_TEMPERATURE=45)


class FakeCap:
    def __init__(self, accepts=(21, 15, 14, 44, 45), stuck=None):
        self.accepts, self.stuck, self.values, self.order = set(accepts), stuck or {}, {}, []

    def set(self, k, v):
        self.order.append(k)
        if k not in self.accepts:
            return False
        self.values[k] = self.stuck.get(k, v)
        return True

    def get(self, k):
        return self.values.get(k, 0.0)


def test_windows_camera_reports_the_exposure_it_really_applied():
    """DirectShow takes exposure as a whole power of two in seconds: 20 ms asked is 2^-6 s = 15.625 ms applied.
    The run must record the applied value, not the wish."""
    cap = FakeCap()
    got = opencv_configure(cap, CV, CameraSettings(20, gain=0, wb_kelvin=5000), "Windows")
    assert got["exposure_ms"] == pytest.approx(15.625) and got["wb_kelvin"] == 5000
    assert "power of 2" in got["note"] and "OpenCV" in got["method"]
    assert cap.order.index(CV.CAP_PROP_AUTO_EXPOSURE) < cap.order.index(CV.CAP_PROP_EXPOSURE)      # manual mode first
    assert opencv_configure(FakeCap(), CV, CameraSettings(64), "Windows")["exposure_ms"] == pytest.approx(62.5)


def test_a_camera_that_ignores_the_exposure_is_refused():
    with pytest.raises(CameraSettingsError, match="exposure not applied"):                  # accepted, then not kept
        opencv_configure(FakeCap(stuck={15: -3.0}), CV, CameraSettings(20), "Windows")
    with pytest.raises(CameraSettingsError, match="exposure not applied") as e:              # not accepted at all
        opencv_configure(FakeCap(accepts=()), CV, CameraSettings(20), "Windows")
    assert "macOS" not in str(e.value)


def test_a_mac_is_told_why_and_what_still_works():
    with pytest.raises(CameraSettingsError) as e:
        opencv_configure(FakeCap(accepts=()), CV, CameraSettings(20), "Darwin")
    msg = str(e.value)
    assert "exposure not applied" in msg and "macOS" in msg and "Platforms" in msg and "simulator" in msg


def test_gain_or_white_balance_refused_does_not_stop_a_capture_but_is_recorded():
    got = opencv_configure(FakeCap(accepts=(21, 15)), CV, CameraSettings(16, gain=3, wb_kelvin=5000), "Windows")
    assert got["exposure_ms"] == pytest.approx(15.625)
    assert got["not_applied"] == ["gain", "auto white balance off", "white balance"]


def test_linux_camera_also_records_a_refused_white_balance():
    """v4l2-ctl: manual mode, exposure and gain are mandatory. A camera without white-balance controls is still
    used, and the run says the white balance was not locked (the same words as on Windows and macOS)."""
    from opengonio.camera.uvc import v4l2_configure

    def run(args, **kw):
        if "-C" in args:
            return SimpleNamespace(returncode=0, stdout="auto_exposure: 1\nexposure_time_absolute: 200\ngain: 0\n")
        refused = any("white_balance" in a for a in args)
        return SimpleNamespace(returncode=1 if refused else 0, stdout="")
    got = v4l2_configure("/dev/video0", CameraSettings(20.0), run=run)
    assert got["exposure_ms"] == 20.0 and got["not_applied"] == ["auto white balance off", "white balance"]
    ok = v4l2_configure("/dev/video0", CameraSettings(20.0), run=lambda a, **k: SimpleNamespace(
        returncode=0, stdout="auto_exposure: 1\nexposure_time_absolute: 200\ngain: 0\nwhite_balance_temperature: 5000\n"))
    assert "not_applied" not in ok and ok["wb_kelvin"] == 5000


def test_the_build_book_pdf_can_use_a_browser_that_is_already_installed():
    """`make all` prints the build book (exports/build-book.pdf) with Playwright. Its own Chromium download is one more
    step and can be blocked; Chrome, Chromium or Edge on the computer does the same job."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_book", ROOT / "tools" / "build_book.py")
    bb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bb)
    assert bb.system_browser(lambda name: f"/opt/{name}" if name == "chromium" else None) == "/opt/chromium"
    assert bb.system_browser(lambda name: f"/usr/bin/{name}" if name in ("msedge", "google-chrome") else None) == "/usr/bin/google-chrome"
    assert bb.system_browser(lambda name: None, exists=lambda p: False) is None
    mac = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    assert bb.system_browser(lambda name: None, exists=lambda p: p == mac) == mac


def strings_only_312_reads(text: str) -> list[str]:
    """Places where an f-string reuses its own quote, or holds a backslash, inside its braces (new in Python 3.12)."""
    import io
    import tokenize
    found, inside = [], []                                           # inside: the quote of every f-string we are in
    clash = lambda q: any(q == o or (len(o) == 1 and q[0] == o) for o in inside)      # noqa: E731
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.FSTRING_START:
            q = tok.string.lstrip("rRfFbBuU")
            if clash(q):
                found.append(f"line {tok.start[0]}: an f-string inside an f-string with the same quote")
            inside.append(q)
        elif tok.type == tokenize.FSTRING_END:
            inside.pop()
        elif inside and tok.type == tokenize.STRING:
            body = tok.string.lstrip("rRbBuU")
            if clash(body[:3] if body[:3] in ('"""', "'''") else body[0]):
                found.append(f"line {tok.start[0]}: {tok.string[:30]} reuses the f-string's quote")
        elif inside and tok.type == tokenize.OP and tok.string == "\\":
            found.append(f"line {tok.start[0]}: backslash inside an f-string's braces")
    return found


def test_no_source_file_needs_python_312_string_syntax():
    """The package declares Python 3.10. One thing only 3.12 reads cannot be seen by running the tests on 3.11 or
    newer: an f-string that reuses its own quote inside the braces (`f"{d["k"]}"`). On 3.10 that is a SyntaxError at
    import. Found by walking the tokens (3.12 and later split f-strings into parts)."""
    import tokenize
    if not hasattr(tokenize, "FSTRING_START"):
        pytest.skip("this Python reads f-strings whole: it would refuse such a file itself")
    q = chr(34)
    assert strings_only_312_reads(f"x = f{q}{{d[{q}k{q}]}}{q}\n")                                # f"{d["k"]}": caught
    assert not strings_only_312_reads(f"x = f{q}{{d['k']}}{q}\n")                               # f"{d['k']}": fine on 3.10
    assert not strings_only_312_reads(f"x = f{q * 3}<a b={q}{{d[{q}k{q}]}}{q}>{q * 3}\n")       # inside triple quotes: fine
    files = [p for d in ("software/src", "software/tests", "tools", "firmware", "scripts") for p in (ROOT / d).rglob("*.py")]
    assert len(files) > 100
    bad = [f"{p.relative_to(ROOT)} {hit}" for p in files for hit in strings_only_312_reads(p.read_text(encoding="utf-8"))]
    assert not bad, "\n" + "\n".join(bad)


def test_azimuth_along_the_normal_is_zero_on_every_processor():
    """Straight down the surface normal there is no azimuth. atan2 of two numbers that are zero but for rounding gave
    0 on one processor and 180 on another: the generated website data then differed between a laptop and GitHub."""
    import numpy as np

    from opengonio.gantry.kinematics import to_sample
    for tiny in ((1e-17, 0.0), (-1e-17, 0.0), (-1e-17, -1e-17), (0.0, -0.0), (-3e-13, 2e-13)):
        theta, phi = to_sample(np.array([1.0, tiny[0], tiny[1]]), np.eye(3))       # the normal is the sample's own x
        assert theta == pytest.approx(0.0, abs=1e-9) and phi == 0.0, (tiny, phi)
    theta, phi = to_sample(np.array([np.sqrt(0.75), -0.5, 0.0]), np.eye(3))        # 30 degrees off: the azimuth is real
    assert theta == pytest.approx(30.0) and phi == pytest.approx(180.0)


def test_checkboxes_radio_buttons_and_the_scroll_hint_are_big_enough():
    """Audit R3: checkboxes were 13 px, radio buttons 20 px, the start page's "scroll" link 22 px high."""
    import re

    def body(sheet, selector):
        return re.search(re.escape(selector) + r"\s*\{([^}]*)\}", sheet).group(1)
    og = css("docs/og/og.css")
    box = body(og, 'input[type="checkbox"], input[type="radio"]')
    assert "width: 20px" in box and "height: 20px" in box and "accent-color: var(--light)" in box
    assert "min-height: 24px" in body(css("docs/og/site.css"), ".next")
    app = (APP_STATIC / "og" / "og.css").read_text(encoding="utf-8")
    assert 'input[type="checkbox"], input[type="radio"]' in app                      # the app shares the sheet


def test_the_paper_step_is_skipped_when_its_document_class_is_missing():
    """With latexmk and biber installed but not texlive-publishers, `make all` stopped on a LaTeX error
    (`elsarticle.cls` not found) instead of printing the line that names the packages to install."""
    mk = (ROOT / "Makefile").read_text(encoding="utf-8")
    rule = mk[mk.index("\npaper:"):mk.index("\npaper-check:")]
    assert "kpsewhich elsarticle.cls" in rule and "kpsewhich biblatex.sty" in rule
    assert rule.index("kpsewhich elsarticle.cls") < rule.index("latexmk -g")        # asked before LaTeX is started
    assert "texlive-publishers" in rule[rule.index("else echo"):]
