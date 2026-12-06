"""fsutil.atomic_write_text (REFACTOR_PLAN R5): the same bytes as write_text, and never a half-written file."""
from __future__ import annotations

import os

import pytest

from pipeline_academic import fsutil


def test_same_bytes_as_write_text(tmp_path):
    text = "a\nb · c\n"
    (tmp_path / "plain.json").write_text(text, "utf-8")
    fsutil.atomic_write_text(tmp_path / "atomic.json", text)
    assert (tmp_path / "atomic.json").read_bytes() == (tmp_path / "plain.json").read_bytes()


def test_a_failed_replace_keeps_the_old_file_and_no_temp(tmp_path, monkeypatch):
    p = tmp_path / "manifest.json"
    p.write_text("old", "utf-8")

    def boom(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        fsutil.atomic_write_text(p, "new")
    assert p.read_text("utf-8") == "old" and [x.name for x in tmp_path.iterdir()] == ["manifest.json"]


def test_a_locked_target_is_retried(tmp_path, monkeypatch):
    real, calls = os.replace, []

    def locked_once(src, dst):
        calls.append(1)
        if len(calls) == 1:
            raise PermissionError("in use")
        real(src, dst)

    monkeypatch.setattr(os, "replace", locked_once)
    monkeypatch.setattr(fsutil.time, "sleep", lambda s: None)
    fsutil.atomic_write_text(tmp_path / "x.json", "v")
    assert (tmp_path / "x.json").read_text("utf-8") == "v" and len(calls) == 2
