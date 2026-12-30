"""Exercise caption validation and CLI exit codes with temporary caption files."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "skills" / "caption_qa" / "cli.py"
spec = importlib.util.spec_from_file_location("caption_qa", MODULE_PATH)
assert spec is not None and spec.loader is not None
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def run_cli(path, monkeypatch, capsys, expected_code):
    monkeypatch.setattr(sys, "argv", ["caption_qa", "--input", str(path), "--format", "json"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == expected_code
    return capsys.readouterr()


def test_clean_captions_with_minimum_gap_pass(tmp_path, monkeypatch, capsys):
    path = tmp_path / "captions.srt"
    path.write_text(
        "1\n00:00:00,000 --> 00:00:01,000\nReady?\n\n"
        "2\n00:00:01,040 --> 00:00:02,000\nLet's go.\n",
        encoding="utf-8",
    )
    result = run_cli(path, monkeypatch, capsys, 0)
    assert not result.err
    report = json.loads(result.out)
    assert report["passed"] is True
    assert report["chunks"] == 2
    assert report["errors"] == report["warnings"] == []


@pytest.mark.parametrize(
    ("start", "text", "diagnostic"),
    [
        (0.9, "Second.", "Insufficient gap"),
        (0.1, "Second.", "Chunk 2 starts before"),
        (1.2, "Wait.Then go.", "Glued token"),
        (1.2, "Wait,then go.", "Glued token"),
    ],
)
def test_invalid_captions_report_the_reason(tmp_path, monkeypatch, capsys, start, text, diagnostic):
    path = tmp_path / "captions.json"
    path.write_text(json.dumps([
        {"start": 0.2, "end": 1.0, "text": "First."},
        {"start": start, "end": 2.0, "text": text},
    ]), encoding="utf-8")
    result = run_cli(path, monkeypatch, capsys, 1)
    report = json.loads(result.out)
    assert report["passed"] is False
    assert any(diagnostic in error for error in report["errors"])


@pytest.mark.parametrize(("suffix", "content"), [
    (".srt", ""), (".vtt", ""), (".json", ""), (".json", " \n\t"),
])
def test_empty_file_is_an_input_error(tmp_path, monkeypatch, capsys, suffix, content):
    path = tmp_path / f"empty{suffix}"
    path.write_text(content, encoding="utf-8")
    result = run_cli(path, monkeypatch, capsys, 2)
    assert not result.out
    assert "No valid caption chunks" in result.err


def test_missing_file_is_an_input_error(tmp_path, monkeypatch, capsys):
    result = run_cli(tmp_path / "missing.srt", monkeypatch, capsys, 2)
    assert not result.out
    assert "File not found" in result.err
