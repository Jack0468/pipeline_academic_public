"""canvas_sync.sync_module_files with a fake Canvas: what is mirrored and skipped, re-runs, the report.

Ported from the scratch suite (test_canvas_mirror) and updated to today's rule: since 2026-11-20 the mirror is the
ground truth for lectures and tutorials, so every module file is saved, even one you already have elsewhere. No network.
"""
from __future__ import annotations

import json

import pytest

from pipeline_academic import canvas_sync as cs

UID = "2026_sc2_abcd1002"


class Resp:
    def __init__(self, b):
        self.b = b

    def read(self):
        return self.b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def canvas(sandbox, monkeypatch):
    unit = sandbox["onedrive"] / UID
    (unit / "lecture").mkdir(parents=True)
    (unit / "lecture" / "Lecture1.pdf").write_bytes(b"L1 bytes")            # you already have lecture 1
    blobs = {"u1": b"L1 bytes", "u2": b"L2 new", "u3": b"guide", "u4": b"video", "u5": b"icon", "u6": b"L2 new"}

    def f(i, name, filename, size, url, **kw):
        return {"id": i, "display_name": name, "filename": filename, "size": size, "url": url, "updated_at": "a", **kw}

    files = {1: f(1, "Lecture1.pdf", "Lecture1.pdf", 8, "u1"),
             2: f(2, "Tutorial 02 Solution", "Tutorial+02+Solution.pdf", 6, "u2"),
             3: f(3, "Exam Guide.pdf", "Exam_Guide.pdf", 5, "u3"),
             4: f(4, "Lab video.mp4", "Lab_video.mp4", 5, "u4", mime_class="file"),
             5: f(5, "icon.png", "icon.png", 4, "u5", mime_class="image"),
             6: f(6, "Copy of tut 2.pdf", "x.pdf", 6, "u6")}
    modules = [{"id": 10, "name": "Lectures", "items": [{"type": "File", "content_id": 1},
                                                         {"type": "File", "content_id": 4}]},
               {"id": 11, "name": "Week 2: Tutorials", "items": [{"type": "Page", "page_url": "week-2"},
                                                                 {"type": "File", "content_id": 2}]},
               {"id": 12, "name": "Final Exam", "items": None}]
    fetches = []

    def fake_get(path, **kw):
        if path.endswith("/modules"):
            return modules
        if path.endswith("/modules/12/items"):
            return [{"type": "File", "content_id": 3}, {"type": "Quiz", "content_id": 99}]
        if "/pages/" in path:
            return {"body": '<a href="/courses/1/files/2">tut</a> <img src="/courses/1/files/5/preview"> '
                            '<a href="/courses/1/files/6/download">copy</a> <a href="/courses/1/files/404">gone</a>'}
        fid = int(path.rsplit("/", 1)[1])
        if fid not in files:
            raise cs.urllib.error.HTTPError(path, 404, "nf", {}, None)
        return files[fid]

    def fake_request(url):
        fetches.append(url)
        return Resp(blobs[url])

    monkeypatch.setattr(cs, "get", fake_get)
    monkeypatch.setattr(cs, "request", fake_request)
    u = {"id": UID, "code": "ABCD1002", "onedrive_folder": UID, "sources": {"lectures": ["lecture/*.pdf"]}}
    return u, unit, files, blobs, fetches


def test_mirror_first_run(canvas):
    u, unit, *_ = canvas
    r = cs.sync_module_files(u, 1)
    rows = {x["name"]: x for x in r["rows"]}
    assert r["counts"] == {"new": 4, "updated": 0, "unchanged": 0, "skipped": 2, "failed": 0}
    assert (unit / "canvas" / "Lectures" / "Lecture1.pdf").read_bytes() == b"L1 bytes"      # saved though you have it
    assert (unit / "canvas" / "Week 2_ Tutorials" / "Tutorial 02 Solution.pdf").exists()   # extension restored
    assert (unit / "canvas" / "Final Exam" / "Exam Guide.pdf").exists()                    # large module fetched
    assert rows["Copy of tut 2.pdf"]["status"] == "new"                                     # a page's linked file
    assert not any((unit / "canvas").rglob("*.mp4")) and not any((unit / "canvas").rglob("*.png"))
    assert r["refused"] == 1                                       # a deleted file linked from a page
    assert not any(x["in_sources"] for x in r["rows"])             # the unit's globs point at lecture/, not the mirror
    assert (unit / "lecture" / "Lecture1.pdf").read_bytes() == b"L1 bytes"                  # your file untouched


def test_mirror_reruns_fetch_only_what_changed(canvas, sandbox):
    u, unit, files, blobs, fetches = canvas
    cs.sync_module_files(u, 1)
    fetches.clear()
    r2 = cs.sync_module_files(u, 1)
    assert not fetches and r2["counts"]["unchanged"] == 4
    files[3].update(updated_at="b", size=8)
    blobs["u3"] = b"guide v2"
    r3 = cs.sync_module_files(u, 1)
    assert fetches == ["u3"] and r3["counts"]["updated"] == 1
    assert (unit / "canvas" / "Final Exam" / "Exam Guide.pdf").read_bytes() == b"guide v2"

    md = cs.render({"code": "ABCD1002", "id": UID, "onedrive_folder": UID},
                   {"course": {"code": "T", "id": 1}, "fetched": "2026-11-17T00:00", "assignments": [],
                    "announcements": [], "module_files": r3})
    assert "## Course files (Canvas modules)" in md and "canvas/Final Exam/Exam Guide.pdf" in md
    assert "not in the pipeline's sources" in md and "`canvas/Lectures/Lecture1.pdf`" in md
    manifest = json.loads((sandbox["state"] / "canvas" / UID / "module_files.json").read_text("utf-8"))
    assert manifest["3"]["stamp"] == "b"
