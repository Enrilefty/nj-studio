"""Run the theme exporter with a synthetic workspace, without touching engine/dist."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


EXPORTER = Path(__file__).resolve().parents[1] / "engine" / "theme" / "export_tokens.py"
TOKENS = """
export const packs = {
  Sample: {
    id: "Sample", number: 7, label: "Test pack", mode: "light",
    palette: {
      background: "#ffeecc",
      polarityFlip: { background: "#112233" }
    },
    texture: { dotGridSizePx: 12 },
    typography: { heading: "serif" },
    motion: { enter: "ease-out" }
  }
};
export function getStylePack() {}
"""


def export(root):
    return subprocess.run(
        [sys.executable, str(EXPORTER)],
        cwd=root.parent,
        env={**os.environ, "NJ_STUDIO_ROOT": str(root), "PYTHONUTF8": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_export_writes_matching_json_and_css_and_is_repeatable(tmp_path):
    root = tmp_path / "sample workspace"
    source = root / "engine/primitives/theme/ThemeTokens.ts"
    source.parent.mkdir(parents=True)
    source.write_text(TOKENS, encoding="utf-8")
    dist = root / "engine/dist"
    data = dist / "nj_studio_tokens.json"
    css = dist / "nj_studio_tokens.css"

    result = export(root)
    assert result.returncode == 0, result.stderr
    packs = json.loads(data.read_text(encoding="utf-8"))["stylePacks"]
    assert list(packs) == ["Sample"]
    assert packs["Sample"]["number"] == 7
    assert packs["Sample"]["palette"] == {
        "background": "#ffeecc",
        "polarityFlip": {"background": "#112233"},
    }
    sheet = css.read_text(encoding="utf-8")
    assert ":root {" in sheet
    block = sheet.split(".theme-Sample {", 1)[1].split("}", 1)[0]
    assert "--background: #ffeecc;" in block
    assert "--polarity-flip-background: #112233;" in block
    assert "--dotGridSizePx: 12px;" in block
    assert "--font-heading: serif;" in block
    assert "--enter: ease-out;" in block

    original = (data.read_bytes(), css.read_bytes())
    result = export(root)
    assert result.returncode == 0, result.stderr
    assert (data.read_bytes(), css.read_bytes()) == original


@pytest.mark.parametrize(
    ("content", "error"),
    [(None, "not found"), ("export const packs = {};", "No style packs")],
)
def test_invalid_source_preserves_the_previous_export(tmp_path, content, error):
    root = tmp_path / "sample workspace"
    source = root / "engine/primitives/theme/ThemeTokens.ts"
    if content is not None:
        source.parent.mkdir(parents=True)
        source.write_text(content, encoding="utf-8")
    dist = root / "engine/dist"
    dist.mkdir(parents=True)
    outputs = [dist / f"nj_studio_tokens.{ext}" for ext in ("css", "json")]
    for output in outputs:
        output.write_bytes(b"previous")

    result = export(root)
    assert result.returncode != 0
    assert "ThemeTokens.ts" in result.stderr
    assert error in result.stderr
    assert "Traceback" not in result.stderr
    assert all(output.read_bytes() == b"previous" for output in outputs)
