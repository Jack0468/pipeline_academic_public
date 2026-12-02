"""ICS times (review 2026-12-02): the pipeline writes UTC, but a calendar app's export or a hand edit can bring a local
time with its TZID, a local time without one, or an all-day date. status, the planner and the push must read all of
them instead of crashing on anything but UTC."""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from pipeline_academic import gcal_sync
from pipeline_academic.common import TZ

ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:a
DTSTART:20991123T020000Z
DTEND:20991123T033000Z
SUMMARY:utc
END:VEVENT
BEGIN:VEVENT
UID:b
DTSTART;TZID=Europe/London:20991123T090000
DTEND;TZID=Europe/London:20991123T103000
SUMMARY:london
END:VEVENT
BEGIN:VEVENT
UID:c
DTSTART:20991123T090000
DTEND:20991123T103000
SUMMARY:floating
END:VEVENT
BEGIN:VEVENT
UID:d
DTSTART;VALUE=DATE:20991124
DTEND;VALUE=DATE:20991125
SUMMARY:all day
END:VEVENT
BEGIN:VEVENT
UID:e
DTSTART;TZID=AUS Eastern Standard Time:20991123T090000
DTEND;TZID=AUS Eastern Standard Time:20991123T100000
SUMMARY:windows zone
END:VEVENT
END:VCALENDAR
"""


@pytest.fixture
def events(tmp_path):
    p = tmp_path / "plan.ics"
    p.write_text(ICS, "utf-8")
    return {e["SUMMARY"]: e for e in gcal_sync.parse_ics(p)}


@pytest.mark.parametrize("summary, want", [
    ("utc", datetime(2099, 11, 23, 2, 0, tzinfo=timezone.utc)),
    ("london", datetime(2099, 11, 23, 9, 0, tzinfo=ZoneInfo("Europe/London"))),
    ("floating", datetime(2099, 11, 23, 9, 0, tzinfo=TZ)),
    ("all day", datetime(2099, 11, 24, 0, 0, tzinfo=TZ)),
    ("windows zone", datetime(2099, 11, 23, 9, 0, tzinfo=TZ)),        # not an IANA name: this time zone
])
def test_every_kind_of_ics_time_is_read(events, summary, want):
    got = gcal_sync.ics_datetime(events[summary], "DTSTART")
    assert got == want and got.tzinfo is not None


def test_status_reads_a_calendar_with_local_times(sandbox, monkeypatch):
    from pipeline_academic import paths, pipeline
    paths.STUDY_ICS.parent.mkdir(parents=True, exist_ok=True)
    paths.STUDY_ICS.write_text(ICS, "utf-8")
    blocks = pipeline.upcoming_blocks(datetime(2099, 11, 22, tzinfo=TZ), limit=10)
    assert {b["title"] for b in blocks} == {"utc", "london", "floating", "all day", "windows zone"}
