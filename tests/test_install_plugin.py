"""install_plugin.py: the plugin lands in the vault with its settings filled in, and your own settings are kept."""
from __future__ import annotations

import json

import pytest

from pipeline_academic import install_plugin


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """No test downloads anything: no release unless a test provides one."""
    monkeypatch.setattr(install_plugin, "release_url", lambda: None)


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


@pytest.mark.parametrize("remote, want", [
    ("https://github.com/someone/pipeline_academic_public.git",
     "https://github.com/someone/pipeline_academic_public/releases/latest/download"),
    ("git@github.com:someone/pipeline_academic_public.git",
     "https://github.com/someone/pipeline_academic_public/releases/latest/download"),
    ("https://github.com/someone/repo\n", "https://github.com/someone/repo/releases/latest/download"),
    ("https://gitlab.com/someone/repo.git", None),
])
def test_the_release_is_found_from_the_repos_own_remote(remote, want):
    assert install_plugin.release_url_from(remote) == want


def test_without_a_local_build_the_release_is_downloaded(built, monkeypatch, tmp_path):
    """No Node.js needed (review 2026-12-02): the plugin comes from the latest GitHub release."""
    src, vault = built
    (src / "main.js").unlink()                                          # no local build
    served = {"manifest.json": b'{"id": "study-loop", "version": "0.3.0"}', "main.js": b"/* released */",
              "styles.css": b"/* css */"}

    class Reply:
        def __init__(self, url):
            self.body = served[url.rsplit("/", 1)[1]]
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def read(self):
            return self.body
    monkeypatch.setattr(install_plugin, "release_url", lambda: "https://example.invalid/dl")
    monkeypatch.setattr(install_plugin.urllib.request, "urlopen", lambda url, timeout: Reply(url))
    monkeypatch.setattr(install_plugin, "STATE", tmp_path / "state")
    monkeypatch.setattr(install_plugin, "download",
                        lambda url, dest=tmp_path / "state" / "plugin_release": DOWNLOAD(url, dest))
    dest = install_plugin.install(vault, python="C:/py/python.exe", source=src)
    assert (dest / "main.js").read_text("utf-8") == "/* released */"


def test_a_release_that_isnt_this_plugin_is_refused(monkeypatch, tmp_path):
    class Reply:
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def read(self):
            return b'{"id": "something-else"}'
    monkeypatch.setattr(install_plugin.urllib.request, "urlopen", lambda url, timeout: Reply())
    with pytest.raises(SystemExit, match="isn't the Study loop plugin"):
        install_plugin.download("https://example.invalid/dl", tmp_path / "r")


DOWNLOAD = install_plugin.download


def test_the_versions_are_in_step():
    """One version for the release: the Python package, the plugin's manifest and package.json, and versions.json
    (the Obsidian community store reads it). The release workflow checks the tag against the manifest."""
    import re
    from pathlib import Path
    root = Path(__file__).parents[1]
    # (a regex, not tomllib: the suite runs on Python 3.10)
    py = re.search(r'(?m)^version = "([^"]+)"', (root / "pyproject.toml").read_text("utf-8")).group(1)
    plug = root / "obsidian-plugin"
    manifest = json.loads((plug / "manifest.json").read_text("utf-8"))
    assert manifest["version"] == py == json.loads((plug / "package.json").read_text("utf-8"))["version"]
    assert json.loads((plug / "versions.json").read_text("utf-8")).get(py) == manifest["minAppVersion"]
