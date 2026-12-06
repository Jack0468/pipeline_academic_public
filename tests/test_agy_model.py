"""agy renames its models when it updates itself: the configured AGY_MODEL is checked against `agy models`, and a
name agy no longer offers falls back to the nearest one it does, with a warning, instead of failing every call."""
from __future__ import annotations

import pytest

from pipeline_academic import gemini

OFFERED = ["gemini-4-neon-high", "gemini-4-neon-medium", "gemini-4-neon-low", "gemini-4-carbon-medium",
           "gemini-pro-orchestrator", "claude-opus-5-5-medium"]


@pytest.mark.parametrize("configured, offered, want", [
    ("gemini-3.8-flash-medium", OFFERED, "gemini-4-neon-medium"),         # the 1.5.18 rename: same effort level
    ("gemini-3.8-flash-high", OFFERED, "gemini-4-neon-high"),
    ("gemini-3.8-flash-xhigh", OFFERED, "gemini-4-neon-medium"),          # no such effort: the default
    ("old", ["gemini-5-x-low", "gemini-5-x-medium"], "gemini-5-x-medium"),  # a family the code has never seen
    ("old", ["claude-opus-5-5-medium"], "claude-opus-5-5-medium"),        # no Gemini at all: whatever is offered
])
def test_fallback_is_the_nearest_offered_model(configured, offered, want):
    assert gemini.agy_fallback(configured, offered) == want


def test_a_stale_model_falls_back_once_with_a_warning(monkeypatch, capsys):
    monkeypatch.setattr(gemini, "AGY_MODEL", "gemini-3.8-flash-medium")
    calls = []
    monkeypatch.setattr(gemini, "agy_models", lambda: calls.append(1) or OFFERED)
    assert gemini.agy_model() == "gemini-4-neon-medium"
    assert gemini.agy_model() == "gemini-4-neon-medium"
    assert len(calls) == 1                                      # asked once per run
    cap = capsys.readouterr()
    assert cap.out.count("WARN agy no longer offers the model 'gemini-3.8-flash-medium'") == 1
    assert "not offered" not in cap.err                          # said once, not again by the log


def test_an_offered_model_is_used_as_configured(monkeypatch, capsys):
    monkeypatch.setattr(gemini, "AGY_MODEL", "gemini-4-carbon-medium")
    monkeypatch.setattr(gemini, "agy_models", lambda: OFFERED)
    assert gemini.agy_model() == "gemini-4-carbon-medium"
    assert capsys.readouterr().out == ""


def test_when_agy_cannot_be_asked_the_configured_model_is_used(monkeypatch):
    monkeypatch.setattr(gemini, "AGY_MODEL", "anything")
    monkeypatch.setattr(gemini, "agy_models", lambda: None)
    assert gemini.agy_model() == "anything"


def test_doctor_names_a_replacement_for_a_stale_model(monkeypatch):
    from pipeline_academic import pipeline
    monkeypatch.setenv("GEMINI_BACKEND", "agy")
    monkeypatch.setattr(gemini, "AGY_MODEL", "gemini-3.8-flash-medium")
    monkeypatch.setattr(gemini, "agy_models", lambda: OFFERED)
    monkeypatch.setattr(pipeline.shutil, "which", lambda name: "C:/agy/agy.exe" if name.startswith("agy") else None)
    rows = {c["check"]: c for c in pipeline.doctor()}
    row = rows["AI: agy offers the model gemini-3.8-flash-medium"]
    assert row["status"] == "warn" and "gemini-4-neon-medium" in row["fix"]
