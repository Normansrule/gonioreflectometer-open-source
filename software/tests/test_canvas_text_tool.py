"""tools/canvas_text_audit.py: words drawn on a canvas are invisible to the page's layout and to axe, so nothing else
notices when two of them overlap, one runs off its canvas, or a chart drawn wide is shown small. The tool records what
each canvas wrote in its last frame; these tests cover the judging, which needs no browser."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import canvas_text_audit as tool  # noqa: E402

A = {"t": "light", "l": 10, "r": 50, "top": 10, "b": 24, "px": 12}


def test_two_labels_sharing_ground_are_an_overlap_and_touching_ones_are_not():
    b = dict(A, t="θr 0°", l=40, r=80, top=18, b=32)
    assert tool.judge([A, b], 300, 200, 1.0)["overlap"] == ["light  ><  θr 0°"]
    beside = dict(A, t="θr 0°", l=51, r=90)
    assert tool.judge([A, beside], 300, 200, 1.0)["overlap"] == []


def test_a_label_past_the_edge_is_cut():
    assert tool.judge([dict(A, t="θi 60°", l=280, r=312)], 300, 200, 1.0)["cut"] == ["θi 60°"]
    assert tool.judge([A], 300, 200, 1.0)["cut"] == []


def test_the_same_label_written_twice_in_a_frame_counts_once():
    assert tool.judge([A, dict(A)], 300, 200, 1.0) == {"labels": 1, "overlap": [], "cut": [], "small": [], "smallest_px": 12.0}


def test_text_is_judged_at_the_size_it_is_shown():
    """A 900 px canvas shown 305 px wide: its 12 px words are 4 px on the screen."""
    got = tool.judge([A], 900, 560, 305 / 900)
    assert got["small"] == ["light"] and abs(got["smallest_px"] - 4.07) < 0.01
    assert tool.judge([A], 305, 200, 1.0)["small"] == []


def test_a_new_frame_starts_when_the_canvas_is_cleared_or_resized():
    """Else words of an earlier, wider frame are judged against the present one (found the hard way: 17 false findings)."""
    assert "clearRect" in tool.HOOK and '"width", "height"' in tool.HOOK and "seen.set(this" in tool.HOOK
