"""Safe-zone checks with synthetic caption boxes. No video or FFmpeg required."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "skills" / "safe_zone_check" / "cli.py"
spec = importlib.util.spec_from_file_location("safe_zone_check", MODULE_PATH)
assert spec is not None and spec.loader is not None
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def caption(x=100, y=500, frame=0):
    return {"frame": frame, "type": "caption", "x": x, "width": 100, "y": y, "height": 40}


@pytest.mark.parametrize(
    ("box", "severity"),
    [
        (caption(), None),
        (caption(y=200), None),       # Top at the recommended line.
        (caption(y=199), "warning"),
        (caption(y=180), "warning"),  # Top at the hard line.
        (caption(y=179), "error"),
        (caption(y=1580), None),      # Bottom at 1620.
        (caption(y=1581), "warning"),
        (caption(y=1600), "warning"),  # Bottom at 1640.
        (caption(y=1601), "error"),
        (caption(x=829), None),       # Last occupied pixel is 928.
        (caption(x=830), "error"),    # First pixel of the right UI strip.
    ],
)
def test_vertical_layout_checks_the_edges_of_the_box(box, severity):
    result = cli.check_safe_zone([box], "9:16", 1920)
    assert result["passed"] is (severity != "error")
    assert len(result["warnings"]) == int(severity == "warning")
    assert len(result["violations"]) == int(severity == "error")
    if severity:
        finding, = result["warnings"] + result["violations"]
        assert finding["severity"] == severity
        assert finding["frame"] == box["frame"]
        assert finding["type"] == box["type"]



def test_vertical_only_samples_keep_their_center_check():
    sample = {"frame": 0, "type": "caption", "y": 179, "height": 42}
    result = cli.check_safe_zone([sample], "9:16", 1920)
    assert result["passed"]
    assert not result["warnings"]


def test_right_icon_strip_is_specific_to_the_vertical_layout():
    result = cli.check_safe_zone([caption(x=900)], "16:9", 1080)
    assert result["passed"]
    assert not result["warnings"]


@pytest.mark.parametrize(("width", "x", "code"), [(1080, 829, 0), (1080, 830, 1), (1440, 830, 0)])
def test_cli_reports_the_frame_and_status(tmp_path, monkeypatch, width, x, code):
    video = tmp_path / "synthetic.mp4"
    video.touch()
    report = tmp_path / "report.json"
    monkeypatch.setattr(cli, "get_video_dimensions", lambda path: (width, 1920))
    monkeypatch.setattr(cli, "detect_text_regions", lambda path, count: [
        caption(frame=0), caption(y=180, frame=60), caption(x=x, frame=120),
    ])
    monkeypatch.setattr(sys, "argv", ["safe_zone_check", "-i", str(video), "-o", str(report)])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == code
    result = json.loads(report.read_text(encoding="utf-8"))
    assert result["dimensions"] == {"width": width, "height": 1920}
    assert result["passed"] is (code == 0)
    assert [w["frame"] for w in result["warnings"]] == ([60] if width == 1080 else [])
    assert [v["frame"] for v in result["violations"]] == ([120] if code else [])
    if code:
        assert result["violations"][0]["right"] == 930
