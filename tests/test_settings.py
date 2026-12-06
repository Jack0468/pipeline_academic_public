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


def test_every_command_shim_starts_settings_first():
    shims = sorted((Path(__file__).parents[1] / "scripts").glob("*.py"))
    assert shims and all("settings.start()" in p.read_text("utf-8") for p in shims)


def test_university_details_come_from_the_environment(tmp_path):
    """R5: another university sets its time zone, outline URL and share name; nothing in code changes."""
    import json
    import os
    import subprocess
    import sys
    env = dict(os.environ, PIPELINE_TIMEZONE="Europe/London", SHARE_NAME="uni-notes",
               UNIT_OUTLINE_URL="https://example.edu/units/{code}/{year}/{session}", PYTHONPATH=str(PKG.parent))
    code = ("import json; from pipeline_academic import common, fetch_unit_outline, peer; "
            "print(json.dumps([str(common.TZ), fetch_unit_outline.BASE, peer.SHARE_NAME]))")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, cwd=tmp_path)
    assert json.loads(out.stdout) == ["Europe/London", "https://example.edu/units/{code}/{year}/{session}", "uni-notes"]


def test_defaults_sydney_time_zone_and_no_outline_page():
    from pipeline_academic import common, fetch_unit_outline
    assert str(common.TZ) == "Australia/Sydney"
    assert fetch_unit_outline.BASE == ""          # no outline page by default (any university)


def test_no_test_can_reach_the_real_google_account():
    """A trial run once found the repo's own .secrets/ token (2026-12-03): the login location is sandboxed."""
    from conftest import SANDBOX
    from pipeline_academic import gcal_sync, paths
    assert SANDBOX in paths.SECRETS.parents and gcal_sync.SECRETS == paths.SECRETS
    assert SANDBOX in gcal_sync.TOKEN.parents and SANDBOX in gcal_sync.CLIENT.parents


def test_diag_records_the_traceback(sandbox):
    from pipeline_academic import diag
    try:
        raise ValueError("odd course")
    except ValueError as e:
        diag.record("canvas_sync", e)
    log = (sandbox["state"] / "logs" / "errors.log").read_text("utf-8")
    assert "canvas_sync" in log and "ValueError: odd course" in log and "Traceback" in log


def test_env_example_is_generated_from_the_registry():
    """One list of settings (review 2026-12-02: .env.example missed 15 of them). Regenerate after a change:
    python scripts/pipeline.py settings --env-example > .env.example"""
    example = (Path(__file__).parents[1] / ".env.example").read_text("utf-8")
    assert example == settings.env_example()


def test_every_variable_the_code_reads_is_a_declared_setting():
    import re
    read = set()
    for p in PKG.rglob("*.py"):
        read |= set(re.findall(r"os\.environ(?:\.get\(|\[)\s*\"([A-Z_][A-Z0-9_]*)\"", p.read_text("utf-8")))
    assert read - settings.names() - settings.SYSTEM == set()


def test_a_name_in_env_that_isnt_a_setting_is_flagged(tmp_path):
    env = tmp_path / ".env"
    env.write_text("GEMINI_BACKEN=agy\nVAULT_PATH=x\nexport OTHER_TOOL_KEY=y\n# AI_AGENT=claude\nOneDrive=z\n", "utf-8")
    assert settings.unknown_in_env(env) == ["GEMINI_BACKEN", "OTHER_TOOL_KEY"]


def test_a_second_env_file_is_read_when_named(tmp_path, monkeypatch):
    main, extra = tmp_path / ".env", tmp_path / "keys.env"
    main.write_text(f"PIPELINE_EXTRA_ENV={extra}\n", "utf-8")
    extra.write_text("PA_TEST_KEY=from_extra\n", "utf-8")
    monkeypatch.setattr(settings, "ENV_FILES", [main])
    monkeypatch.setattr(settings, "_loaded", False)
    monkeypatch.delenv("PIPELINE_EXTRA_ENV", raising=False)
    monkeypatch.delenv("PA_TEST_KEY", raising=False)
    assert settings.load_env() == [main, extra]
    import os
    assert os.environ["PA_TEST_KEY"] == "from_extra"
    monkeypatch.delenv("PA_TEST_KEY")
