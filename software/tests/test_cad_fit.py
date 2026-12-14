"""The coupon's results are data (cad/fit.yaml), entered with one command, not edits to the parts' source: the
command refuses a value the coupon has no station for, and says what to enter in the slicer for the measured length."""
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "cad"))
import fit  # noqa: E402


def test_the_file_in_the_repo_holds_the_values_the_parts_are_drawn_with():
    values = fit.load()
    assert values == {"m2_tap": 1.7, "pocket": 22.2, "m8_bore": 8.2, "m8_nut": 13.3, "m2": 2.4, "length_mm": None}
    assert set(fit.STATIONS) == {"m2_tap", "pocket", "m8_bore", "m8_nut", "m2"} and fit.STATIONS["m2_tap"] == (1.5, 1.6, 1.7, 1.8, 1.9)
    src = (ROOT / "tools" / "cad" / "parts.py").read_text(encoding="utf-8")
    for name in ("M2_TAP", "CLEAR", "M8_BORE", "M8_NUT", "M2"):
        assert f"\n{name} = FIT[" in src or f"\n{name} = round(FIT[" in src, name     # no second copy of a value in the source


def test_a_result_is_written_and_read_back_and_other_values_stay(tmp_path):
    path = tmp_path / "fit.yaml"
    out = fit.record({"m2_tap": 1.8, "length_mm": 99.6}, path)
    assert fit.load(path) == {"m2_tap": 1.8, "pocket": 22.2, "m8_bore": 8.2, "m8_nut": 13.3, "m2": 2.4, "length_mm": 99.6}
    assert "M2_TAP 1.7 → 1.8" in out and "99.6 %" in out and "make parts" in out     # the slicer's shrinkage setting, and what to run next
    assert "generated" not in path.read_text(encoding="utf-8").lower() and yaml.safe_load(path.read_text(encoding="utf-8"))["m2_tap"] == 1.8


@pytest.mark.parametrize("bad", [{"m2_tap": 2.0}, {"pocket": 22.3}, {"m8_nut": 14.0}, {"length_mm": 80.0}, {"length_mm": 104.0}, {"hole": 1.7}])
def test_a_value_the_coupon_cannot_give_is_refused(tmp_path, bad):
    with pytest.raises(ValueError):
        fit.record(bad, tmp_path / "fit.yaml")
    assert not (tmp_path / "fit.yaml").exists()


def test_the_command_line_and_the_build_step_use_it():
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "cad" / "fit.py")], capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0 and "m2_tap" in out.stdout and "1.5, 1.6, 1.7, 1.8, 1.9" in out.stdout      # no arguments: shows what is set
    assert "tools/cad/fit.py" in (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "make fit" in (ROOT / ".github" / "phases.yml").read_text(encoding="utf-8")
