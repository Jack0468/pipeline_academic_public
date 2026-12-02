"""Shared test setup. Tests never touch the real vault, OneDrive, AI or network.

Every location the scripts read from the environment (paths.py) is pointed at a throwaway folder BEFORE any script is
imported, because the scripts bind those locations into module constants at import time (REFACTOR_PLAN R1 removes
that). Without this, paths.py would fall back to the real vault beside the repo and the real OneDrive. Each test
starts with those folders empty.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"

# --- isolation: must run before any script is imported -----------------------------------------------------------
SANDBOX = Path(tempfile.mkdtemp(prefix="pipeline_tests_"))
LOCATIONS = {
    "VAULT_PATH": SANDBOX / "vault",
    "ONEDRIVE_COURSEWORK": SANDBOX / "onedrive",
    "PIPELINE_STATE": SANDBOX / "state",
    "PIPELINE_OUT": SANDBOX / "out",
    "PIPELINE_CONFIG": SANDBOX / "config",
    "PIPELINE_PRIVATE": SANDBOX / "private",
    "PIPELINE_SECRETS": SANDBOX / "secrets",      # never the real Google login
}
for _var, _path in LOCATIONS.items():
    os.environ[_var] = str(_path)        # set, not setdefault: .env must never win (load_dotenv does not override)
for _var in ("SHARE_PATH", "SHARE_INBOX", "OneDriveCommercial", "OneDrive", "OneDriveConsumer"):
    os.environ.pop(_var, None)
os.environ["PEER_HOME"] = str(SANDBOX / "peer_home")
os.environ["AI_RETRY_WAIT_S"] = "0"     # retried fake failures don't sleep
os.environ["PIPELINE_EXTRA_ENV"] = ""   # never the author's shared key file

from pipeline_academic import paths  # noqa: E402  (after the environment is set, on purpose)

assert paths.VAULT == LOCATIONS["VAULT_PATH"] and paths.ONEDRIVE_COURSEWORK == LOCATIONS["ONEDRIVE_COURSEWORK"]
assert paths.STATE == LOCATIONS["PIPELINE_STATE"] and paths.CONFIG == LOCATIONS["PIPELINE_CONFIG"]


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(SANDBOX, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_sandbox(monkeypatch, tmp_path):
    """Each test starts with an empty vault, OneDrive, state, out, config and private folder."""
    for path in LOCATIONS.values():
        assert SANDBOX in path.parents                     # never empty anything outside the sandbox
        shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True)
    (LOCATIONS["PIPELINE_CONFIG"] / "units").mkdir()
    monkeypatch.setenv("PEER_HOME", str(tmp_path / "peer_home"))
    for var in ("SHARE_PATH", "SHARE_INBOX"):
        monkeypatch.delenv(var, raising=False)
    yield


@pytest.fixture(autouse=True)
def no_ai_calls(monkeypatch):
    """A test that reaches the real AI backend fails at once instead of spending quota."""
    from pipeline_academic import gemini

    def refuse(*a, **k):
        raise AssertionError("a test called the real AI backend; pass a fake model instead")

    monkeypatch.setattr(gemini, "generate", refuse)
    monkeypatch.setattr(gemini, "agy_models", lambda: None)      # never run the real agy, even to list models
    monkeypatch.setattr(gemini, "_agy_resolved", None)
    yield


@pytest.fixture
def sandbox() -> dict[str, Path]:
    """The test's locations: vault, onedrive, state, out, config, private."""
    return {k: LOCATIONS[v] for k, v in (("vault", "VAULT_PATH"), ("onedrive", "ONEDRIVE_COURSEWORK"),
                                          ("state", "PIPELINE_STATE"), ("out", "PIPELINE_OUT"),
                                          ("config", "PIPELINE_CONFIG"), ("private", "PIPELINE_PRIVATE"))}


# A synthetic unit with a 20 multiple-choice + 6 extended-answer paper, its exam far in the future so the freeze
# (common.work_units) never depends on today's date.
UNIT_YAML = """code: ABCD1003
name: Example Control
session: 2099_sc2
cp: 6
eihwam_weight: 3
results_sheet: 2099-sc2-abcd1003
onedrive_folder: 2099_sc2_abcd1003
confidence: 3
vault_layout: 2
exam:
  start: 2099-11-23T13:00
  reading_min: 10
  writing_min: 120
  total_marks: 60
  venue: ""
  conditions: OPEN book
  materials: [Calculator]
  scope: all weeks
  format: "20 multiple-choice questions, 1 mark each; 6 extended answer questions"
sources:
  lectures: ["canvas/*/*Lecture*.pdf"]
"""


@pytest.fixture
def unit_cfg(sandbox) -> dict:
    """Writes the synthetic unit config and returns it loaded through common.load_units."""
    from pipeline_academic import common
    (sandbox["config"] / "units" / "2099_sc2_abcd1003.yaml").write_text(UNIT_YAML, "utf-8")
    return common.load_units(["ABCD1003"])[0]


@pytest.fixture
def mock_md() -> tuple[str, str]:
    d = FIXTURES / "share"
    return (d / "mock_exam_1.md").read_text("utf-8"), (d / "mock_exam_1_solutions.md").read_text("utf-8")
