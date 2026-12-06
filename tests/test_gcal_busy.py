"""gcal_sync.cmd_busy with a fake Google Calendar service (REFACTOR_PLAN R4: pinned before the split): events read
one by one where allowed, free/busy blocks where not, an event seen through two accounts counted once, a skipped
marker, a long merged block warned about, and an API error reported."""
from __future__ import annotations

import json
import os

import pytest

import world
from pipeline_academic import common, gcal_sync

UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


class FakeQuery:
    def __init__(self, body, result):
        self.body, self.result = body, result

    def execute(self):
        return self.result


class FakeService:
    def __init__(self, freebusy):
        self.fb, self.bodies = freebusy, []

    def freebusy(self):
        return self

    def query(self, body):
        self.bodies.append(body)
        return FakeQuery(body, self.fb)


WORK = {"start": "2099-11-18T09:00:00+11:00", "end": "2099-11-18T21:00:00+11:00"}
CLUB = {"start": "2099-11-17T18:00:00+11:00", "end": "2099-11-17T20:00:00+11:00"}
MAIN_FB = {"calendars": {"work@x": {"busy": [WORK], "errors": [{"reason": "notFound"}]}}}
EXTRA_FB = {"calendars": {"club@y": {"busy": [CLUB]}}}
EVENT = {"start": "2099-11-17T18:00:00+11:00", "end": "2099-11-17T20:00:00+11:00", "title": "Training"}


@pytest.fixture
def busy(unit_cfg, sandbox, monkeypatch, capsys, tmp_path):
    world.freeze(monkeypatch, common, gcal_sync)
    token = tmp_path / "token.json"
    token.write_text("{}", "utf-8")
    monkeypatch.setattr(gcal_sync, "TOKEN", token)
    monkeypatch.setattr(gcal_sync, "extra_accounts", lambda: ["extra"])
    services = {None: FakeService(MAIN_FB), "extra": FakeService(EXTRA_FB)}
    monkeypatch.setattr(gcal_sync, "service", lambda account=None: services[account])
    cals = {None: {"primary": "Main", "work@x": "Work"}, "extra": {"club@y": "Club"}}
    def busy_calendars(svc, listed):
        return cals[None if svc is services[None] else "extra"]
    monkeypatch.setattr(gcal_sync, "busy_calendars", busy_calendars)

    def list_events(svc, cid, start, end):
        if cid == "work@x":
            raise RuntimeError("403: free/busy only")
        return [EVENT], [("All day: Study period", "2099-11-16", "an all-day marker")]

    monkeypatch.setattr(gcal_sync, "list_events", list_events)
    monkeypatch.setattr(gcal_sync, "_scopes", [gcal_sync.EVENTS_SCOPE, gcal_sync.LIST_SCOPE])
    gcal_sync.cmd_busy()
    return services, world.normalise(capsys.readouterr().out)


def test_busy_matches_golden(busy, sandbox):
    services, printed = busy
    data = json.loads((sandbox["state"] / "gcal_busy.json").read_text("utf-8"))
    snap = {"state/gcal_busy.json": json.dumps(data, indent=2), "stdout.txt": printed}
    diffs = world.compare_golden("gcal_busy", snap, UPDATE)
    assert not diffs, "\n".join(diffs[:30])
    assert len(data["busy"]) == 2                     # Training via two accounts counted once, plus the work block
    assert [i["id"] for i in services[None].bodies[0]["items"]] == ["work@x"]   # only the fallback calendar


def test_missing_google_packages_are_said_in_words_not_a_traceback(monkeypatch, sandbox):
    """Run with a Python that lacks them (a base install first on PATH), auth ended in ModuleNotFoundError
    (2026-12-06). Now it names the Python and the two fixes; doctor says the same once Google is set up."""
    import importlib.util

    from pipeline_academic import pipeline
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec",
                        lambda name, *a: None if name == "google_auth_oauthlib" else real(name, *a))
    msg = gcal_sync.missing_google_packages()
    assert "aren't installed in this Python" in msg and "conda activate pipeline_academic" in msg
    with pytest.raises(SystemExit, match="FAIL the Google Calendar packages"):
        gcal_sync.service(interactive=True)
    assert not any(c["check"] == "Google Calendar packages" for c in pipeline.doctor())    # not set up: no check
    gcal_sync.CLIENT.parent.mkdir(parents=True, exist_ok=True)
    gcal_sync.CLIENT.write_text("{}", "utf-8")
    row = {c["check"]: c for c in pipeline.doctor()}["Google Calendar packages"]
    assert row["status"] == "warn" and "pip install" in row["fix"]
