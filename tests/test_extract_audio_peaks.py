"""Check frame timing and bass-sensitive peak detection with temporary PCM WAVs."""

import importlib.util
import json
import math
import struct
import wave
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "engine" / "audio" / "extract_audio_peaks.py"
spec = importlib.util.spec_from_file_location("extract_audio_peaks", MODULE_PATH)
assert spec is not None and spec.loader is not None
extractor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extractor)

SAMPLE_RATE = 8000
FPS = 20
FRAME = SAMPLE_RATE // FPS


def extract(tmp_path, samples):
    source = tmp_path / "input.wav"
    output = tmp_path / "data" / "peaks.json"
    with wave.open(str(source), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))

    assert extractor.extract_audio_peaks(str(source), str(output), fps=FPS)
    return json.loads(output.read_text(encoding="utf-8"))


def test_silence_has_one_zero_entry_per_frame(tmp_path):
    assert extract(tmp_path, [0] * (3 * FRAME)) == [
        {"frame": i, "rms": 0.0, "bass": 0.0, "peak": False} for i in range(3)
    ]


@pytest.mark.parametrize("frequency", [80, 2000])
def test_only_bass_pulses_trigger_peaks(tmp_path, frequency):
    # Same timing and amplitude, once below the low-pass cutoff and once well above it.
    pulse = [round(16000 * math.sin(math.tau * frequency * i / SAMPLE_RATE)) for i in range(FRAME)]
    hits = [2, 7, 12, 17]
    samples = [0] * SAMPLE_RATE
    for frame in hits:
        samples[frame * FRAME:(frame + 1) * FRAME] = pulse

    rows = extract(tmp_path, samples)
    assert [row["frame"] for row in rows] == list(range(FPS))
    assert all(0 <= row["rms"] <= 1 and 0 <= row["bass"] <= 1 for row in rows)
    assert [row["frame"] for row in rows if row["rms"] > 0] == hits
    assert [row["frame"] for row in rows if row["peak"]] == (hits if frequency == 80 else [])


@pytest.mark.parametrize("length", [0, 8, FRAME - 1])
def test_no_complete_frame_writes_an_empty_list(tmp_path, length):
    assert extract(tmp_path, [1000] * length) == []


def test_missing_file_does_not_create_a_report(tmp_path):
    output = tmp_path / "peaks.json"
    assert not extractor.extract_audio_peaks(str(tmp_path / "missing.wav"), str(output))
    assert not output.exists()
