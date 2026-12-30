"""Exercise the inventory CLI with temporary files and no media tools."""

import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import Mock

MODULE = Path(__file__).resolve().parents[1] / "engine" / "skills" / "asset_inventory" / "cli.py"
spec = importlib.util.spec_from_file_location("asset_inventory", MODULE)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def inventory(monkeypatch, root, output, *flags):
    monkeypatch.setattr(sys, "argv", ["inventory", "--root", str(root), "--output", str(output), *flags])
    cli.main()
    return json.loads(output.read_text(encoding="utf-8"))


def test_empty_folder_writes_empty_manifest(tmp_path, monkeypatch):
    root = tmp_path / "assets"
    root.mkdir()

    assert inventory(monkeypatch, root, tmp_path / "manifest.json") == {
        "root": str(root), "assetCount": 0, "duplicateGroups": 0, "assets": [], "duplicates": []
    }


def test_mixed_extensions_only_probe_media(tmp_path, monkeypatch):
    root = tmp_path / "assets"
    (root / "images").mkdir(parents=True)
    (root / "images" / "card.PNG").write_bytes(b"still")
    (root / "clip.Mp4").write_bytes(b"clip")
    (root / "notes.txt").write_text("ignore", encoding="utf-8")
    probe = Mock(return_value={"format": {"duration": "2.5"}})
    monkeypatch.setattr(cli, "ffprobe_info", probe)

    manifest = inventory(monkeypatch, root, tmp_path / "manifest.json")
    assets = {item["path"]: item for item in manifest["assets"]}
    image = str(Path("images") / "card.PNG")
    assert manifest["assetCount"] == 2
    assert set(assets) == {image, "clip.Mp4"}
    assert assets[image]["extension"] == ".png"
    assert "media" not in assets[image]
    assert assets["clip.Mp4"]["media"]["duration"] == 2.5
    probe.assert_called_once_with(root / "clip.Mp4")


def test_repeated_scan_of_unchanged_files_writes_identical_json(tmp_path, monkeypatch):
    root = tmp_path / "assets"
    root.mkdir()
    for name in ("one.png", "copy.png"):
        (root / name).write_bytes(b"same")
    (root / "other.png").write_bytes(b"different")
    first, second = tmp_path / "first.json", tmp_path / "second.json"

    manifest = inventory(monkeypatch, root, first, "--dedupe")
    assert manifest["assetCount"] == 3
    assert manifest["duplicateGroups"] == 1
    assert {item["path"] for item in manifest["duplicates"][0]} == {"one.png", "copy.png"}
    inventory(monkeypatch, root, second, "--dedupe")
    assert first.read_bytes() == second.read_bytes()
