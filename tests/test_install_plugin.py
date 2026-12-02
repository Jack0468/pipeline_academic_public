"""install_plugin.py: the plugin lands in the vault with its settings filled in, and your own settings are kept."""
from __future__ import annotations

import json

import pytest

from pipeline_academic import install_plugin


@pytest.fixture
def built(tmp_path):
    src = tmp_path / "obsidian-plugin"
    src.mkdir()
    for f in install_plugin.FILES:
        (src / f).write_text('{"version": "0.1.0"}' if f == "manifest.json" else f"/* {f} */", "utf-8")
    vault = tmp_path / "vault"
    (vault / ".obsidian").mkdir(parents=True)
    return src, vault


def test_install_copies_and_fills_settings(built):
    src, vault = built
    dest = install_plugin.install(vault, python="C:/py/python.exe", source=src)
    assert sorted(p.name for p in dest.iterdir()) == ["data.json", "main.js", "manifest.json", "styles.css"]
    data = json.loads((dest / "data.json").read_text("utf-8"))
    assert data == {"pipelineFolder": str(install_plugin.REPO), "pythonPath": "C:/py/python.exe"}


def test_your_settings_are_kept_on_reinstall(built):
    src, vault = built
    dest = vault / ".obsidian" / "plugins" / "study-loop"
    dest.mkdir(parents=True)
    (dest / "data.json").write_text(json.dumps({"pythonPath": "D:/mine/python.exe", "extra": 1}), "utf-8")
    install_plugin.install(vault, python="C:/py/python.exe", source=src)
    data = json.loads((dest / "data.json").read_text("utf-8"))
    assert data["pythonPath"] == "D:/mine/python.exe" and data["extra"] == 1 and "pipelineFolder" in data


def test_clear_errors(built, tmp_path):
    src, vault = built
    with pytest.raises(SystemExit, match="isn't an Obsidian vault"):
        install_plugin.install(tmp_path / "nowhere", source=src)
    (src / "main.js").unlink()
    with pytest.raises(SystemExit, match="build the plugin first"):
        install_plugin.install(vault, source=src)


def test_empty_settings_saved_by_the_plugin_are_filled(built):
    """Turning the plugin on before running the installer saves empty settings (engineering review, 2026-12-02)."""
    src, vault = built
    dest = vault / ".obsidian" / "plugins" / "study-loop"
    dest.mkdir(parents=True)
    (dest / "data.json").write_text(json.dumps({"pipelineFolder": "", "pythonPath": "  "}), "utf-8")
    install_plugin.install(vault, python="C:/py/python.exe", source=src)
    data = json.loads((dest / "data.json").read_text("utf-8"))
    assert data == {"pipelineFolder": str(install_plugin.REPO), "pythonPath": "C:/py/python.exe"}
