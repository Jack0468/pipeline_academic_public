"""mock_writer.build with a fake model: checkpoint and resume, rewrite acceptance, the generation log; plus mock
numbering and retries in gen_practice_exam.

Ported from the scratch suite (test_fixes, test_mock_log). No AI calls.
"""
from __future__ import annotations

import json
import random

import pytest

from pipeline_academic import gemini, mock_log
from pipeline_academic import gen_practice_exam as g
from pipeline_academic import mock_writer as mw


def _word(k: int, i: int, tag: str) -> str:
    """A letters-only word unique to question k, slot i (so no two questions overlap)."""
    return "zz" + "".join("abcdefghij"[int(c)] for c in f"{k:02d}{i}") + tag


def paper(nums, tag, key=None, kind="mc") -> str:
    q, s = [], []
    for k in nums:
        w = [_word(k, i, tag) for i in range(9)]
        if kind == "mc":
            opts = "\n".join(f"{L}. {w[5 + j]}" for j, L in enumerate("ABCD"))
            q.append(f"## Question {k} (1 mark)\n{w[0]} {w[1]} {w[2]}?\n{opts}")
            s.append(f"## Question {k}\n**Correct Answer: {(key or {}).get(k, 'A')}**\n[1] pick it\n"
                     f"*Source: L{1 + k % 13} p2*")
        else:
            q.append(f"## Question {k} (8 marks)\n{w[0]} {w[1]} {w[2]} at 2.4 GHz.\n(a) {w[3]}\n(b) {w[4]}")
            s.append(f"## Question {k}\n[1] step\n$$x=1$$\n*Source: L{1 + k % 13} p3*")
    head = "# Section A: Multiple choice (20 marks)\n" if kind == "mc" else "# Section B: Extended answer (40 marks)\n"
    return head + "\n\n".join(q) + "\n=====SOLUTIONS=====\n" + "\n\n".join(s)


def drawn_key(prompt: str) -> dict[int, str]:
    line = prompt.split("use exactly this key:**")[1].split("\n")[0].replace("Q", "")
    return {int(k): v for k, v in (x.split() for x in line.split(", "))}


class FakeModel:
    """Writes Section B, then Section A with one wrong letter on question `bad`. Its first rewrite of that question
    comes back without a solution; the second is complete. `fail_mc` makes Section A time out (count of times)."""

    def __init__(self, bad: int, fail_mc: int = 0):
        self.bad, self.fail_mc, self.calls, self.rewrites, self.key = bad, fail_mc, 0, 0, {}

    def __call__(self, pdfs, prompt, texts):
        self.calls += 1
        if "Write ONLY Section B" in prompt:
            return paper(range(21, 27), "w", kind="written")
        if "Write ONLY Section A" in prompt:
            if self.fail_mc:
                self.fail_mc -= 1
                raise RuntimeError("agy timed out")
            self.key = drawn_key(prompt)
            wrong = {k: (("B" if v != "B" else "C") if k == self.bad else v) for k, v in self.key.items()}
            return paper(range(1, 21), "m", wrong)
        self.rewrites += 1
        k = self.bad
        if self.rewrites == 1:
            return f"## Question {k} (1 mark)\nnew stem one two?\nA. a\nB. b\nC. c\nD. d\n=====SOLUTIONS=====\n"
        return (f"## Question {k} (1 mark)\nlonger replacement stem with several more words at 2.4 GHz and 50 ohm?\n"
                "A. a1\nB. b1\nC. c1\nD. d1\n=====SOLUTIONS=====\n"
                f"## Question {k}\n**Correct Answer: {self.key[k]}**\n[1] step one\n[1] step two\n$$y=2$$\n"
                "*Source: L6 p1*")


@pytest.fixture
def setup(unit_cfg):
    u = unit_cfg
    secs = mw.plan(u, g.mc_count(u))
    base = dict(n=99, unit_code=u["code"], unit_name=u["name"], seed=12345, reading_min=10, writing_min=120,
                conditions="", materials="", format="", scope="", research="", avoid="", pace="")
    return u, secs, base


def build(setup, model, checkpoint, log=None):
    u, secs, base = setup
    return mw.build(u, secs, base, [], [], model, random.Random(base["seed"]), g.draws, [],
                    log=log or (lambda m: None), checkpoint=checkpoint)


def test_plan_gives_20_mc_then_6_written(setup):
    _, secs, _ = setup
    assert [(s["id"], s["kind"], s["count"], s["marks"], s["first"]) for s in secs] == [
        ("A", "mc", 20, 20, 1), ("B", "written", 6, 40, 21)]


def test_checkpoint_resume_and_rewrite_acceptance(setup, tmp_path):
    ck, logs = tmp_path / "ck.json", []
    model = FakeModel(bad=5, fail_mc=1)
    with pytest.raises(RuntimeError):
        build(setup, model, ck, logs.append)
    assert ck.exists() and '"B"' in ck.read_text()                # Section B kept before the failure

    res = build(setup, model, ck, logs.append)
    resumed = next(i for i, m in enumerate(logs) if "resuming" in m)
    assert not any("Section B (written): writing" in m for m in logs[resumed:])
    assert any("no complete rewrite" in m and "Q5" in m for m in logs)       # round 1 rejected
    qs = {k: v for s in res["sections"] for k, v in s["qs"].items()}
    ss = {k: v for s in res["sections"] for k, v in s["sols"].items()}
    assert "a1" in qs[5] and f"Correct Answer: {model.key[5]}" in ss[5]     # round 2 taken with its solution
    assert len(qs) == 26 and len(ss) == 26


def test_rng_state_is_restored_exactly(setup, tmp_path):
    _, secs, base = setup
    ck = tmp_path / "x.json"
    r1 = random.Random(5)
    r1.random()
    mw.save_checkpoint(ck, base | {"seed": 5}, {}, [], r1)
    r2 = random.Random(5)
    mw.load_checkpoint(ck, base | {"seed": 5}, secs, r2)
    assert r1.random() == r2.random()


def test_generation_log_history_provenance_and_report(setup, tmp_path, monkeypatch):
    ck = tmp_path / "ck.json"
    model = FakeModel(bad=7, fail_mc=1)
    with pytest.raises(RuntimeError):
        build(setup, model, ck)
    journal = json.loads(ck.read_text())["journal"]
    assert len(journal["calls"]) == 2 and journal["calls"][1]["ok"] is False

    res = build(setup, model, ck)
    h = res["history"]
    assert [x["status"] for x in h] == ["incomplete rewrite (kept the old version)", "replaced"]
    assert all(x["question"] == 7 and x["section"] == "A" for x in h)
    assert h[1]["before"]["question"] == h[0]["before"]["question"]
    pb, pa = h[1]["before"]["profile"], h[1]["after"]["profile"]
    assert pa["stem_words"] > pb["stem_words"] and pa["mark_steps"] == 2 and pa["givens"] == 2
    pv = res["provenance"]
    assert pv[7]["status"] == "replaced (round 2)" and pv[1]["status"] == "first pass" and len(pv) == 26
    assert len(res["calls"]) == 5

    monkeypatch.setattr(mock_log, "LOGS", tmp_path / "mock_logs")
    verify = dict(status="checked by a second Gemini pass", changed=[7, 22], corrected=[22])
    u = setup[0]
    md = mock_log.write(u, 99, res, dict(seed=4242, model="fake", research=False, started="x", minutes=1.0), verify, [])
    text = md.read_text("utf-8")
    data = json.loads(md.with_suffix(".json").read_text("utf-8"))
    assert "## Sent back" in text and "| 2 | 7 | A |" in text and "replaced (round 2)" in text
    assert data["summary"]["replaced"] == 1 and data["summary"]["mean_change_when_replaced"]["mark_steps"] == 1
    idx = (tmp_path / "mock_logs" / "index.csv").read_text("utf-8").splitlines()
    assert len(idx) == 2 and idx[0].startswith("unit,mock")


def test_a_crash_in_a_rewrite_round_leaves_abandoned_records(setup, tmp_path):
    ck = tmp_path / "ck.json"
    model = FakeModel(bad=7)
    real = model.__call__

    def crash_in_round2(pdfs, prompt, texts):
        if "Write ONLY" not in prompt and model.rewrites == 1:
            model.rewrites = 0                        # the resumed run starts its rewrites again
            raise RuntimeError("agy timed out in round 2")
        return real(pdfs, prompt, texts)

    with pytest.raises(RuntimeError):
        build(setup, crash_in_round2, ck)
    journal = json.loads(ck.read_text())["journal"]
    assert any(x["status"].startswith("incomplete") for x in journal["history"])

    res = build(setup, model, ck)
    abandoned = [x for x in res["history"] if x.get("abandoned")]
    live = [x for x in res["history"] if not x.get("abandoned")]
    assert abandoned and [x["status"] for x in live] == ["incomplete rewrite (kept the old version)", "replaced"]
    assert res["provenance"][7]["times_sent_back"] == 2
    s = mock_log.summary(res)
    assert s["abandoned_records"] == len(abandoned) and s["failed_calls"] == 1


# --- numbering and retries -----------------------------------------------------------------------------------

def test_mock_numbering(tmp_path):
    for f in ["mock_exam_2.md", "mock_exam_2_solutions.md", "mock_exam_10.md", "mock_exam_9.md",
              "mock_exam_1_attempt.md", "mock_exam_11_solutions.md"]:
        (tmp_path / f).write_text("x")
    ms = g.mocks(tmp_path)
    assert [p.name for p in ms] == ["mock_exam_2.md", "mock_exam_9.md", "mock_exam_10.md"]   # numeric, papers only
    assert g.free_number(tmp_path, g.mock_no(ms[-1])) == 12        # skips a number whose solutions file exists
    (tmp_path / "mock_exam_10.md").unlink()
    assert g.free_number(tmp_path, 0) == 1 and g.free_number(tmp_path, 1) == 3     # never reuses a taken number


def test_with_retries_retries_transient_failures_only():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("agy timed out after 1200s")
        return "done"

    assert g.with_retries(flaky, wait_s=0) == "done" and len(calls) == 3

    def quota():
        calls.append(1)
        raise gemini.DailyQuotaExhausted(None)

    calls.clear()
    with pytest.raises(gemini.DailyQuotaExhausted):
        g.with_retries(quota, wait_s=0)
    assert len(calls) == 1
