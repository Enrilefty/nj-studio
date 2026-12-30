"""Exercise sync measurement with short, synthetic PCM signals and no FFmpeg dependency."""

import importlib.util
import json
import shutil
import sys
import wave
from pathlib import Path

import numpy as np
import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "skills" / "sync_offset_calc" / "cli.py"
spec = importlib.util.spec_from_file_location("sync_offset_calc", MODULE_PATH)
assert spec is not None and spec.loader is not None
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)

SAMPLE_RATE = 1000  # One sample per millisecond.


def signal(delay_ms):
    samples = np.zeros(1000, dtype="<i2")
    start = 300 + delay_ms
    samples[start:start + 4] = [1000, 3000, -3000, -1000]
    return samples


def run_cli(tmp_path, monkeypatch, delay_ms):
    video = tmp_path / "video.wav"
    audio = tmp_path / "reference.wav"
    output = tmp_path / "offset.json"
    for path, samples in [(video, signal(delay_ms)), (audio, signal(0))]:
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes(samples.tobytes())

    # These inputs are already mono WAVs. Keep the real WAV reader and offset calculation.
    def extract(source, target, sample_rate):
        assert sample_rate == SAMPLE_RATE
        shutil.copyfile(source, target)
        return True

    monkeypatch.setattr(cli, "extract_audio", extract)
    monkeypatch.setattr(sys, "argv", [
        "sync_offset_calc", "--video", str(video), "--audio", str(audio),
        "--sample-rate", str(SAMPLE_RATE), "--max-offset", "0.1", "--output", str(output),
    ])
    cli.main()
    return json.loads(output.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("delay_ms", "frames", "direction"),
    [(0, 0, "aligned"), (50, 3, "audio_late"), (-50, -3, "video_late")],
)
def test_cli_measures_signed_drift(tmp_path, monkeypatch, delay_ms, frames, direction):
    result = run_cli(tmp_path, monkeypatch, delay_ms)
    assert result["offsetSeconds"] == pytest.approx(delay_ms / 1000)
    assert result["offsetFrames"] == frames
    assert result["direction"] == direction
    assert result["sampleRate"] == SAMPLE_RATE


@pytest.mark.parametrize("delay_ms", [-100, 0, 100])
def test_drift_includes_both_limits_and_zero(delay_ms):
    offset = cli.cross_correlation_offset(signal(delay_ms), signal(0), SAMPLE_RATE, 0.1)
    assert offset == pytest.approx(delay_ms / 1000)


@pytest.mark.parametrize("delay_ms", [-101, 101])
def test_cli_reports_excess_drift_without_writing_a_false_match(tmp_path, monkeypatch, capsys, delay_ms):
    with pytest.raises(SystemExit) as exc:
        run_cli(tmp_path, monkeypatch, delay_ms)
    assert exc.value.code == 1
    assert "--max-offset" in capsys.readouterr().err
    assert not (tmp_path / "offset.json").exists()


@pytest.mark.parametrize("samples", [np.zeros(0), np.zeros(1000)])
def test_empty_or_silent_input_has_no_reliable_match(samples):
    with pytest.raises(ValueError, match="Cannot measure"):
        cli.cross_correlation_offset(signal(0), samples, SAMPLE_RATE)


@pytest.mark.parametrize("limit", [-1, float("nan"), float("inf")])
def test_invalid_drift_limit_is_rejected(limit):
    with pytest.raises(ValueError, match="--max-offset"):
        cli.cross_correlation_offset(signal(0), signal(0), SAMPLE_RATE, limit)
