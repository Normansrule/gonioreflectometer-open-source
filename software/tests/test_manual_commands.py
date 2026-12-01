"""Every `opengonio …` command the manual, the wiki, the README and the website quote must be one the software
really takes: the sub-command exists, every option exists, the values parse. Stops invented or outdated commands."""
import contextlib
import html
import io
import re
import shlex
from pathlib import Path

import pytest

from opengonio.cli import build_parser

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [ROOT / ".github" / "phases.yml", ROOT / "README.md", *sorted((ROOT / "wiki" / "src").glob("*.md")),
           *sorted((ROOT / "phases").glob("*/design.md")), *sorted((ROOT / "docs").glob("*.html")), ROOT / "docs" / "assembly.yaml"]
GENERIC = ("…", "...", "[", "{")                    # `opengonio controller …`, `opengonio scan [action]`: not one command


def quoted_commands(text: str) -> set[str]:
    """Commands between backticks or <code> tags, and the lines of fenced blocks, that start with `opengonio `."""
    found = set(re.findall(r"`(opengonio [^`\n]+)`", text))
    found |= {html.unescape(c) for c in re.findall(r"<code>(opengonio [^<\n]+)</code>", text)}
    for block in re.findall(r"```[a-z]*\n(.*?)```", text, flags=re.S):
        found |= {ln.strip() for ln in block.splitlines() if ln.strip().startswith("opengonio ")}
    return found


def variants(command: str) -> list[list[str]]:
    """The argument lists a quoted command stands for: comments dropped, `a|b` alternatives spelled out,
    `<placeholders>` given a value. Empty when the text is a pattern, not a command."""
    command = re.sub(r"\s+#.*$", "", command).strip()
    command = re.split(r"\s+(?:&&|;|\|\s|>)", command)[0]                  # only the first command of a pipeline
    if any(g in command for g in GENERIC):
        return []
    try:
        tokens = shlex.split(command)[1:]
    except ValueError:
        return []
    tokens = [re.sub(r"<[^>]+>", "1", t) for t in tokens if not re.fullmatch(r"\$\w+", t)]      # $C: options set earlier in the step
    out = [[]]
    for t in tokens:
        alts = t.split("|") if "|" in t and "=" not in t else [t]
        out = [o + [a] for o in out for a in alts]
    return out


def parses(args: list[str]) -> str | None:
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            build_parser().parse_args(args)
    except SystemExit as exc:
        if exc.code not in (0, None):
            return err.getvalue().strip().splitlines()[-1]
    return None


def test_the_check_itself_tells_real_commands_from_invented_ones():
    assert parses(["--sim", "mirror", "capture", "mirror", "--theta", "30"]) is None
    assert "invalid choice" in parses(["check"])                          # once written into the manual by mistake
    assert "unrecognized arguments" in parses(["verify", "run", "--settle", "2"])
    assert variants("opengonio hub flash oct|plain") == [["hub", "flash", "oct"], ["hub", "flash", "plain"]]
    assert variants("opengonio verify data/<job>   # PASS / WARN / FAIL") == [["verify", "data/1"]]
    assert variants("opengonio $C --sim ptfe $G capture dark") == [["--sim", "ptfe", "capture", "dark"]]
    assert variants("opengonio controller …") == [] and variants("opengonio scan run --out s && ls") == [["scan", "run", "--out", "s"]]
    assert quoted_commands("Run `opengonio home`, then <code>opengonio status</code>.\n```bash\nopengonio sleep\n```") == \
        {"opengonio home", "opengonio status", "opengonio sleep"}


def test_every_quoted_command_is_one_the_software_takes():
    bad = {}
    seen = 0
    for src in SOURCES:
        for command in sorted(quoted_commands(src.read_text(encoding="utf-8"))):
            for args in variants(command):
                seen += 1
                why = parses(args)
                named_only = len(args) == 1 and "arguments are required" in (why or "")   # "`opengonio verify` answers …": a name
                if why and not named_only:
                    bad[f"{src.relative_to(ROOT)}: {command}"] = why
    assert seen > 150, seen                                                # the extraction still finds the manual's commands
    assert not bad, "\n" + "\n".join(f"{k}\n    {v}" for k, v in bad.items())


def quoted_paths(text: str) -> set[str]:
    """Repository files and folders named between backticks: `software/config/machine.yaml`, `tools/cad/parts.py` …"""
    paths = set()
    for q in re.findall(r"`([^`\n]+)`", text):
        for tok in q.split():
            tok = tok.strip("\"'(),;:")
            if re.match(r"(software|tools|firmware|scripts|docs|wiki|paper|pcb|phases|exports)/[\w./-]+$", tok) and "<" not in tok and "*" not in tok and "…" not in tok:
                paths.add(tok.rstrip("/."))
    return paths


MADE_BY_THE_BUILDER = ("phases/",)        # photos, measurements and results the builder adds while building
TO_BE_WRITTEN = {"software/src/opengonio/scan/texture.py", "software/tests/test_texture.py",   # M36.1: the texture tool
                 "paper/xr/protocol.md"}                                                       # M53.2: the study protocol


def test_every_repository_file_the_manual_names_exists():
    """A step that says "edit `software/config/machine.yaml`" must name a real file. Found by this check when it was
    written: stage 14 told the builder to create `software/src/opengonio/web.py` (the app had long been built)."""
    text = (ROOT / ".github" / "phases.yml").read_text(encoding="utf-8")
    named = quoted_paths(text)
    missing = sorted(p for p in named if not (ROOT / p).exists() and not p.startswith(MADE_BY_THE_BUILDER) and p not in TO_BE_WRITTEN)
    assert len(named) > 40
    assert not missing, missing
    built = sorted(p for p in TO_BE_WRITTEN if (ROOT / p).exists())          # written since: the step must stop saying "new file"
    assert not built, f"exists now, rewrite its step and take it off TO_BE_WRITTEN: {built}"
