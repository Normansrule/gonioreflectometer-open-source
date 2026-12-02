#!/usr/bin/env python3
"""Hand-over zips for scripts/update.sh, with the time they were built.

    python tools/pack.py pack [out.zip] ["note"]     the working tree as a zip (tracked + new files; no data/, nothing ignored)
    python tools/pack.py compare ZIP_ROOT [REPO]     newer | same | older | unstamped, then both build times
    python tools/pack.py gate ZIP_ROOT REPO ZIP MSG  what update.sh asks: exit 1 = an older build, do not copy (FORCE=1 overrides)
    python tools/pack.py stamp ["note"]              only write .github/build-stamp

`scripts/update.sh` replaces every tracked file with the zip's. A zip older than what the repository already holds
would undo the newer work without a word, so each zip carries `.github/build-stamp` and update.sh compares before it
removes anything. Standard library only (update.sh runs it before the project's environment exists).
SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAMP = Path(".github") / "build-stamp"
TOP = "Gonioreflectometer-Open-Source"


def write_stamp(root: str | Path = ROOT, when: str | None = None, note: str = "") -> dict:
    """One line of JSON: the build time in UTC (ISO 8601, so it sorts as text) and a note."""
    rec = {"time": when or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "note": note}
    path = Path(root) / STAMP
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    return rec


def read_stamp(root: str | Path = ROOT) -> dict | None:
    try:
        return json.loads((Path(root) / STAMP).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def compare(zip_root: str | Path, repo: str | Path = ROOT) -> tuple[str, str, str]:
    """(verdict, the zip's build time, the repository's). unstamped: the zip has no stamp (built before they existed)."""
    theirs, ours = read_stamp(zip_root), read_stamp(repo)
    a, b = (theirs or {}).get("time", "-"), (ours or {}).get("time", "-")
    if theirs is None:
        return "unstamped", a, b
    if ours is None or a > b:
        return "newer", a, b
    return ("same" if a == b else "older"), a, b


def gate(zip_root: str | Path, repo: str | Path, zip_name: str, msg: str, force: bool = False) -> tuple[bool, list[str]]:
    """Should update.sh copy this zip in? (go on, lines to print)."""
    verdict, theirs, ours = compare(zip_root, repo)
    if verdict == "older" and not force:
        folder = str(Path(zip_name).parent)
        return False, [f"STOP: {zip_name} was built {theirs}; this repository already holds a newer build ({ours}).",
                       f'Applying it would undo the newer work. Is it the newest download?  ls -lt "{folder}"/{TOP}*.zip | head -3',
                       f'To apply it anyway: FORCE=1 bash scripts/update.sh "{msg}" "{zip_name}"']
    if verdict == "same":
        return True, [f"note: {zip_name} (built {theirs}) is the build already applied here: nothing new in it."]
    if verdict in ("newer", "older"):
        return True, [f"applying the build of {theirs}" + (" (older than the one here: FORCE)" if verdict == "older" else "")]
    return True, []


def pack(root: str | Path = ROOT, out: str | Path | None = None, note: str = "", when: str | None = None) -> Path:
    root = Path(root)
    out = Path(out) if out else root / "dist" / f"{TOP}.zip"
    write_stamp(root, when, note)
    names = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"], check=True,
                           capture_output=True).stdout.decode("utf-8").split("\0")
    files = sorted({n for n in names if n and not n.startswith("data/") and (root / n).is_file()})
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for n in files:
            if (root / n).resolve() != out.resolve():
                z.write(root / n, f"{TOP}/{n}")
    return out


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "pack"
    if cmd == "gate" and len(argv) >= 5:
        import os
        go, lines = gate(argv[1], argv[2], argv[3], argv[4], force=bool(os.environ.get("FORCE")))
        print("\n".join(lines))
        return 0 if go else 1
    if cmd == "compare" and len(argv) >= 2:
        print(*compare(argv[1], argv[2] if len(argv) > 2 else ROOT))
    elif cmd == "stamp":
        print(json.dumps(write_stamp(note=argv[1] if len(argv) > 1 else "")))
    elif cmd == "pack":
        out = pack(out=argv[1] if len(argv) > 1 else None, note=argv[2] if len(argv) > 2 else "")
        print(f"{out} ({out.stat().st_size / 1e6:.1f} MB, built {read_stamp()['time']})")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
