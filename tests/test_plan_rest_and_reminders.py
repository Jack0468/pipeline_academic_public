"""The study plan's rest days and calendar alerts (learning-science review, 2026-12-02): a day off each week except
just before an exam, and one alert per day that says how to start (plus one for the evening review), not one per
block."""
from __future__ import annotations

import copy
from datetime import date, datetime, timedelta

from pipeline_academic import common, plan_study

TZ = common.TZ


def unit(exam: datetime) -> dict:
    return {"code": "ABCD1003", "exam": {"start_dt": exam, "reading_min": 10, "writing_min": 120}}


def test_a_rest_day_has_no_study_unless_an_exam_is_close():
    cfg = {"rest_days": ["Sunday"]}
    units = [unit(datetime(2099, 11, 30, 9, 0, tzinfo=TZ))]          # a Monday
    assert plan_study.resting(cfg, units, date(2099, 11, 22))         # a Sunday 8 days out: a day off
    assert not plan_study.resting(cfg, units, date(2099, 11, 29))     # the Sunday before the exam: study
    assert not plan_study.resting(cfg, units, date(2099, 11, 23))     # a Monday is never a rest day here
    assert not plan_study.resting({}, units, date(2099, 11, 22))      # no rest_days: every day may have study


def test_build_slots_skips_rest_days(monkeypatch):
    cfg = copy.deepcopy(common.STUDY_PLAN_DEFAULTS)
    now = datetime(2099, 11, 16, 7, 0, tzinfo=TZ)                     # a Monday morning
    units = [unit(now + timedelta(days=20))]
    monkeypatch.setattr(plan_study, "busy_times", lambda *a, **k: [], raising=False)
    slots, reviews = plan_study.build_slots(cfg, units, now)
    days = {s["start"].date().weekday() for s in slots} | {r["start"].date().weekday() for r in reviews}
    sundays = {s["start"].date() for s in slots + reviews if s["start"].weekday() == 6}
    exam_day = units[0]["exam"]["start_dt"].date()
    assert all(0 <= (exam_day - d).days <= 2 for d in sundays), sundays    # only a Sunday just before the exam
    assert days - {6}                                                      # the other days have study


def test_only_the_first_block_of_each_day_and_the_review_get_an_alert():
    cfg = {"reminders": {"first_block_min": 10, "review_min": 5}}
    d0 = datetime(2099, 11, 16, 9, 0, tzinfo=TZ)
    slots = [{"start": d0, "end": d0 + timedelta(minutes=90), "title": "A", "desc": ""},
             {"start": d0 + timedelta(hours=2), "end": d0 + timedelta(hours=3.5), "title": "B", "desc": ""},
             {"start": d0 + timedelta(days=1), "end": d0 + timedelta(days=1, minutes=90), "title": "C", "desc": ""}]
    events = plan_study.block_events(cfg, slots, [{"start": d0 + timedelta(hours=10), "end": d0 + timedelta(hours=11)}])
    text = ["\n".join(e) for e in events]
    assert [t.count("BEGIN:VALARM") for t in text] == [1, 0, 1, 1]
    assert "TRIGGER:-PT10M" in text[0] and "Next: A. Start with a 5-minute blurt" in text[0]
    assert "TRIGGER:-PT5M" in text[3] and "Evening review" in text[3]
    off = plan_study.block_events({"reminders": {"first_block_min": None, "review_min": None}}, slots, [])
    assert not any("VALARM" in "\n".join(e) for e in off)              # null turns them off
