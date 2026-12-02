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


def test_the_defaults_are_sydney():
    from pipeline_academic import common, fetch_unit_outline
    assert str(common.TZ) == "Australia/Sydney"
    assert fetch_unit_outline.BASE == "https://www.sydney.edu.au/units/{code}/{year}-{session}-ND-CC"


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
