"""pipeline.py init (SETUP_REPORT.md, 2026-12-06): guided .env creation without an editor, backups before changes,
timezone validation, hidden API keys, quoted paths and non-interactive script support."""
from __future__ import annotations

from pathlib import Path

import pytest
from dotenv import dotenv_values

from pipeline_academic import init_wizard, install_plugin, pipeline


@pytest.fixture(autouse=True)
def isolate_wizard(monkeypatch):
    """Never run real doctor checks, plugin downloads, or leak host AI/timezone env vars."""
    monkeypatch.setattr(pipeline, "doctor", lambda: [])
    monkeypatch.setattr(install_plugin, "install", lambda vault, *a, **k: None)
    for var in (
        "PIPELINE_TIMEZONE",
        "GEMINI_BACKEND",
        "AI_AGENT",
        "GEMINI_API_KEY",
        "UNIT_OUTLINE_URL",
        "CANVAS_BASE",
    ):
        monkeypatch.delenv(var, raising=False)


def _make_vault(base: Path, name: str = "vault", with_obsidian: bool = True) -> Path:
    vault = base / name
    vault.mkdir(parents=True, exist_ok=True)
    if with_obsidian:
        (vault / ".obsidian").mkdir(exist_ok=True)
    return vault


def test_non_interactive_writes_five_settings_keeps_existing_and_backs_up(tmp_path, capsys):
    vault = _make_vault(tmp_path, "My Vault")
    coursework = tmp_path / "coursework"
    coursework.mkdir()
    env_file = tmp_path / ".env"
    original = (
        "# Personal note to preserve\n"
        "UNRELATED_SETTING=keep_me\n"
        "VAULT_PATH=old_vault\n"
        "# PIPELINE_TIMEZONE=\n"
        "# CANVAS_BASE=\n"
    )
    env_file.write_text(original, "utf-8")

    rc = init_wizard.main([
        "--vault", str(vault),
        "--coursework", str(coursework),
        "--timezone", "Europe/London",
        "--ai", "handoff",
        "--canvas", "https://canvas.example.edu",
        "--yes",
        "--env", str(env_file),
    ])

    assert rc == 0
    backup = tmp_path / ".env.bak"
    assert backup.exists()
    assert backup.read_text("utf-8") == original

    text = env_file.read_text("utf-8")
    assert "# Personal note to preserve" in text
    assert "UNRELATED_SETTING=keep_me" in text
    assert "# PIPELINE_TIMEZONE=" not in text
    assert "# CANVAS_BASE=" not in text
    assert text.index("PIPELINE_TIMEZONE=Europe/London") < text.index("CANVAS_BASE=https://canvas.example.edu")
    assert f'VAULT_PATH="{vault.as_posix()}"' in text

    parsed = dotenv_values(env_file)
    assert Path(parsed["VAULT_PATH"]) == vault
    assert Path(parsed["ONEDRIVE_COURSEWORK"]) == coursework
    assert parsed["PIPELINE_TIMEZONE"] == "Europe/London"
    assert parsed["GEMINI_BACKEND"] == "handoff"
    assert parsed["CANVAS_BASE"] == "https://canvas.example.edu"

    out = capsys.readouterr().out
    assert "VAULT_PATH" in out and "PIPELINE_TIMEZONE" in out and "CANVAS_BASE" in out
    assert "https://canvas.example.edu" not in out


def test_existing_backup_is_overwritten(tmp_path):
    vault = _make_vault(tmp_path)
    coursework = tmp_path / "coursework"
    coursework.mkdir()
    env_file = tmp_path / ".env"
    backup = tmp_path / ".env.bak"
    env_file.write_text("VAULT_PATH=previous\n", "utf-8")
    backup.write_text("VAULT_PATH=very_old\n", "utf-8")

    rc = init_wizard.main([
        "--vault", str(vault),
        "--coursework", str(coursework),
        "--yes",
        "--env", str(env_file),
    ])

    assert rc == 0
    assert backup.read_text("utf-8") == "VAULT_PATH=previous\n"


def test_commented_example_lines_are_uncommented_in_place(tmp_path):
    vault = _make_vault(tmp_path)
    coursework = tmp_path / "coursework"
    coursework.mkdir()
    example = tmp_path / ".env.example"
    example.write_text(
        "# Header comment\n"
        "VAULT_PATH=\n"
        "ONEDRIVE_COURSEWORK=\n"
        "GEMINI_BACKEND=handoff\n"
        "# Time zone comment\n"
        "# PIPELINE_TIMEZONE=\n"
        "# Outline comment\n"
        "# UNIT_OUTLINE_URL=\n",
        "utf-8",
    )
    env_file = tmp_path / ".env"

    rc = init_wizard.main([
        "--vault", str(vault),
        "--coursework", str(coursework),
        "--timezone", "America/New_York",
        "--outline-url", "https://uni.example/units/{code}#top",
        "--yes",
        "--env", str(env_file),
    ])

    assert rc == 0
    assert not (tmp_path / ".env.bak").exists()
    lines = env_file.read_text("utf-8").splitlines()
    assert "# Header comment" in lines
    assert "# Time zone comment" in lines
    assert lines[lines.index("# Time zone comment") + 1] == "PIPELINE_TIMEZONE=America/New_York"
    assert lines[lines.index("# Outline comment") + 1] == 'UNIT_OUTLINE_URL="https://uni.example/units/{code}#top"'
    assert dotenv_values(env_file)["UNIT_OUTLINE_URL"] == "https://uni.example/units/{code}#top"


def test_bad_timezone_is_reasked_interactively(tmp_path, capsys):
    vault = _make_vault(tmp_path)
    coursework = tmp_path / "coursework"
    coursework.mkdir()
    env_file = tmp_path / ".env"

    answers = iter([
        str(vault),
        str(coursework),
        "Mars/Olympus",
        "Europe/London",
        "handoff",
        "",
        "",
        "n",
        "n",
    ])
    rc = init_wizard.main(["--env", str(env_file)], read=lambda prompt: next(answers))

    assert rc == 0
    out = capsys.readouterr().out
    assert "an IANA name like Europe/London or America/New_York" in out
    assert dotenv_values(env_file)["PIPELINE_TIMEZONE"] == "Europe/London"


def test_api_key_is_read_with_secret_and_never_printed(tmp_path, capsys):
    vault = _make_vault(tmp_path)
    coursework = tmp_path / "coursework"
    coursework.mkdir()
    env_file = tmp_path / ".env"
    secret_value = "AIza-fake-secret-token-never-echo"
    secret_called = []

    def fake_secret(prompt: str) -> str:
        secret_called.append(prompt)
        return secret_value

    answers = iter([
        str(vault),
        str(coursework),
        "Australia/Sydney",
        "api",
        "",
        "",
        "n",
        "n",
    ])
    rc = init_wizard.main(["--env", str(env_file)], read=lambda prompt: next(answers), secret=fake_secret)

    assert rc == 0
    assert len(secret_called) == 1
    captured = capsys.readouterr()
    assert secret_value not in captured.out
    assert secret_value not in captured.err
    assert "GEMINI_API_KEY" in captured.out
    assert dotenv_values(env_file)["GEMINI_API_KEY"] == secret_value


def test_non_interactive_api_key_comes_from_environment_only(tmp_path, monkeypatch, capsys):
    vault = _make_vault(tmp_path)
    coursework = tmp_path / "coursework"
    coursework.mkdir()
    env_file = tmp_path / ".env"
    secret_value = "AIza-env-only-secret-42"
    monkeypatch.setenv("GEMINI_API_KEY", secret_value)

    rc = init_wizard.main([
        "--vault", str(vault),
        "--coursework", str(coursework),
        "--ai", "api",
        "--yes",
        "--env", str(env_file),
    ])

    assert rc == 0
    captured = capsys.readouterr()
    assert secret_value not in captured.out
    assert secret_value not in captured.err
    assert dotenv_values(env_file)["GEMINI_API_KEY"] == secret_value


def test_quoted_paths_with_tilde_are_accepted(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    vault = _make_vault(tmp_path, "study vault")
    coursework = tmp_path / "my coursework"
    coursework.mkdir()
    env_file = tmp_path / ".env"

    answers = iter([
        '"~/study vault"',
        "'~/my coursework'",
        "",
        "",
        "",
        "",
        "n",
        "n",
    ])
    rc = init_wizard.main(["--env", str(env_file)], read=lambda prompt: next(answers))

    assert rc == 0
    parsed = dotenv_values(env_file)
    assert Path(parsed["VAULT_PATH"]) == vault
    assert Path(parsed["ONEDRIVE_COURSEWORK"]) == coursework


def test_vault_without_obsidian_warns_but_works(tmp_path, capsys):
    vault = _make_vault(tmp_path, "fresh_vault", with_obsidian=False)
    coursework = tmp_path / "coursework"
    coursework.mkdir()
    env_file = tmp_path / ".env"

    rc = init_wizard.main([
        "--vault", str(vault),
        "--coursework", str(coursework),
        "--yes",
        "--env", str(env_file),
    ])

    assert rc == 0
    out = capsys.readouterr().out
    assert "WARN" in out
    assert "open it in Obsidian once" in out
    assert Path(dotenv_values(env_file)["VAULT_PATH"]) == vault


def test_interactive_creates_missing_coursework_and_installs_plugin(tmp_path, monkeypatch):
    vault = _make_vault(tmp_path)
    coursework = tmp_path / "new_coursework"
    env_file = tmp_path / ".env"
    installed: list[Path] = []
    monkeypatch.setattr(install_plugin, "install", lambda v, *a, **k: installed.append(v))

    answers = iter([
        str(vault),
        str(coursework),
        "y",
        "Australia/Sydney",
        "command",
        "codex",
        "",
        "",
        "n",
        "y",
    ])
    rc = init_wizard.main(["--env", str(env_file)], read=lambda prompt: next(answers))

    assert rc == 0
    assert coursework.is_dir()
    assert installed == [vault]
    parsed = dotenv_values(env_file)
    assert parsed["GEMINI_BACKEND"] == "command"
    assert parsed["AI_AGENT"] == "codex"


def test_says_what_the_chosen_ai_still_needs(monkeypatch):
    """The core install has no AI package: choosing the Gemini API says how to add it; agy says where to get it."""
    import importlib.util
    import shutil as sh
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    monkeypatch.setattr(sh, "which", lambda name: None)
    assert '".[ai]"' in init_wizard._ai_needs("api")
    assert "GEMINI_SETUP" in init_wizard._ai_needs("agy")
    assert init_wizard._ai_needs("handoff") == ""


def test_api_choice_on_a_clean_install_without_google_packages(monkeypatch):
    """find_spec("google.genai") raises when no `google` package exists at all (a clean install): it must not crash."""
    import importlib.util

    def no_google(name, *a):
        raise ModuleNotFoundError(name)
    monkeypatch.setattr(importlib.util, "find_spec", no_google)
    assert '".[ai]"' in init_wizard._ai_needs("api")
