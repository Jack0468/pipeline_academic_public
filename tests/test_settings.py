"""settings.load_env (REFACTOR_PLAN R1): .env is read once, by an entry point, never because a module was imported."""
from __future__ import annotations

from pathlib import Path

from pipeline_academic import settings

PKG = Path(__file__).parents[1] / "src" / "pipeline_academic"


def test_load_env_reads_once_and_never_overrides(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("PA_TEST_ONE=from_file\nPA_TEST_TWO=from_file\n", "utf-8")
    monkeypatch.setattr(settings, "ENV_FILES", [env, tmp_path / "missing.env"])
    monkeypatch.setattr(settings, "_loaded", False)
    monkeypatch.setenv("PA_TEST_TWO", "already_set")
    monkeypatch.delenv("PA_TEST_ONE", raising=False)
    assert settings.load_env() == [env]
    import os
    assert os.environ["PA_TEST_ONE"] == "from_file" and os.environ["PA_TEST_TWO"] == "already_set"
    assert settings.load_env() == []                     # the second call does nothing
    monkeypatch.delenv("PA_TEST_ONE")


def test_only_settings_reads_env_files():
    readers = [p.relative_to(PKG).as_posix() for p in PKG.rglob("*.py") if "load_dotenv" in p.read_text("utf-8")]
    assert readers == ["settings.py"]


def test_every_command_shim_loads_env_first():
    shims = sorted((Path(__file__).parents[1] / "scripts").glob("*.py"))
    assert shims and all("settings.load_env()" in p.read_text("utf-8") for p in shims)
