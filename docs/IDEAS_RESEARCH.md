# Ideas: research, decisions and roadmap

Status 2026-11-25. The owner's idea notes and project spec (kept privately) asked for each idea to be researched and
folded in "with best educational and engineering practice". This document records, per idea, what the evidence says,
what was decided, and what is built. The order follows the spec's own rule: **the system with the current ideas and
features comes first; further research on learning and AI follows.**

## The aim, restated

A **closed feedback loop for one student's learning**: attempt, get checked against the course's own material, see
exactly what is not known yet, and practise that, on a plan that keeps a steady routine instead of sprints and
cramming. It is a toolbox and "an additional port of call", like a tutor between tutorials. It never replaces human
teaching or the pen on paper: doing things by hand and doing them with AI are different skills, and solving by hand
is the investment in yourself. So every tool asks for the attempt first and uses AI to check, explain and generate,
not to do the work (README, "Design principle"; prompts/hint_tutor.md).

## 1. Knowledge gaps drive everything ("maximise what we don't know")

**Evidence.** Retrieval practice and feedback are the strongest study effects measured (Roediger and Karpicke 2006;
Dunlosky et al. 2013). Feedback works when it is specific and acted on, and its value lies in closing a known gap
(Hattie and Timperley 2007). Students judge their own knowledge poorly after re-reading, so a measure from attempts
beats a feeling of familiarity (Bjork, Dunlosky and Kornell 2013).

**Decision.** One table per unit of what the attempts say: per lecture, the latest recall-check score, the practice
marks lost (traced through each mock question's `*Source:*` line) and the error-log lines; status gap, shaky, solid or
**untested**. Untested is kept apart because no evidence is not the same as known. Only the student's own attempts
count, not assignments done with AI help.

**Built.** `scripts/knowledge_gaps.py` writes `practice/knowledge_gaps.md` on every refresh (zero AI). Mocks get it in their weak points (2026-11-25). The
cheat-sheet draft reads it. Next: mocks target gap and untested lectures first (`gen_practice_exam.py` already
gets weak points; it should get the table), and the planner gives gap lectures more blocks.

## 2. The one-page cheat sheet

**Evidence.** The research on crib sheets is mixed, and mostly supports a *dependency* effect: expecting to use a
sheet lowers how much is learned, building a sheet does not reliably help, and leaning on it during the exam is linked
with lower scores (Dickson and Miller 2005, 2008; Dickson and Bauer 2008; Funk and Dickson 2011; a 2024 UNC study).
Sheet *quality* does correlate with results (Song and Thuente; the ASEE content analysis of support sheets). Writing
the sheet yourself, by hand, uses the generation effect.

**Decision.**
- The sheet holds what the student does not know: full formulas, conditions, method and traps for gap and shaky
  lectures, a one-line reminder for solid ones. It never drops an in-scope topic.
- The student's own hand-drawn, annotated diagrams come before slide figures (the owner's note; the transcriptions
  already mark `[sketch: ...]`).
- Mocks are sat *with* the sheet under exam conditions, so dependency shows up in practice and not in the exam.

**Built.** The knowledge gaps go into `build_cheatsheet.py --draft`. Open: fold in the "topic experts" pilot from
2026-11-24 (LaTeX boxes to millimetre budgets, coverage test, diagrams cropped from the slides; it raised coverage on
a mock from 70% to 99%). It is about half a day of work and needs per-unit config for budgets and areas.

## 3. Question generation: diagrams, variants, difficulty

**Evidence.** Automatic item generation uses *item models*: one question template with parameters, a solver and
distractor rules, which gives many variants of known quality (Gierl and Haladyna 2013). Difficulty predicted by AI is
a screen, not a measure: real response data calibrates items (classical facility and discrimination; Rasch or IRT
from about 30 attempts per item). The pacing evidence (exam minutes per mark) is already in `pace_recall.py`.
docs/QUESTION_GENERATION_RESEARCH.md holds the full review.

**Decision.**
- Diagrams in questions (circuits, block diagrams) are drawn from the same parameters the solver uses, in code
  (schemdraw for circuits, Graphviz or TikZ for block diagrams), never by a model, so the figure always matches the
  numbers.
- Variants come from item models built on the slides' and textbook's own worked examples.
- Difficulty is calibrated by data: the class results from the peer share (facility per question, n at least 5)
  and the student's own practice checks, per question ID.
- A paper can then be assembled for a target expected mark and the exam's time per mark.
- Assignment questions are never copied: test the same skill in a new situation.

**Built.** Stable question IDs and per-question class statistics (S0, R2). Next: the item-model trial in
QUESTION_GENERATION_RESEARCH.md, after R3's agy spike.

## 4. Patterns in your own results

**Evidence.** Within-person comparisons across units are confounded by unit difficulty, level, workload and marking,
and each unit is a single data point. With a few dozen units only large, consistent differences mean anything.
Self-assessment of strengths is often wrong, so a plain table is worth having.

**Decision.** Descriptive only: by kind of assessment, coursework against the final exam, units with and without a
final exam, each with its n and range and no significance tests. AI-assisted tasks are reported apart. The report is
private.

**Built.** `scripts/results_insights.py` writes to the private folder only (`share: never`); the console shows counts,
never marks. Optional `analysis.yaml` in the private config lists AI-assisted tasks.

## 5. Handwritten notes and shorthand

**Evidence.** Mature Obsidian ink plugins exist (Ink, Ink Notes, Inkpad). Some keep strokes as JSON that some sync
services skip by default, so syncing needs checking per plugin. The current pipeline works from OneNote exports.

**Decision.**
- A shorthand legend per unit (common engineering shorthand plus the unit's own symbols) goes to the transcription,
  which keeps the shorthand but writes each symbol the same way every time. Ditto marks are the one exception:
  their repeated words go in brackets.
- A circle with a cross (`⊗`) beside an answer means "written with notes open", and the recall check does not count
  it as recalled.
- The tablet app for 2027 is chosen before S1 Week 1 against these criteria: per-page export with a stable ID and
  modified time, sync to a folder the pipeline reads, and vector ink.

**Built.** `scripts/notation.py`, a `notation:` list in the unit config, and the rule in `prompts/grade_recall.md`.

## 6. Planning for a routine, not sprints

**Evidence.** Spacing beats massed study for the same time (Cepeda et al. 2006). Forgetting curves make reviews due on
a schedule (spaced repetition). Workload that peaks at assessment time crowds out learning, and rest and sleep
consolidate memory.

**Decision (next).**
- Plan the whole semester from Week 0: pre-semester reading of next semester's units, then weekly blocks per unit
  from the measured rate (minutes per concept recalled and practised, from the checks' timestamps), the weights
  (exam and assignment percentages) and the content still to come.
- Reviews are due on a spacing schedule per lecture, driven by the knowledge-gap table.
- Rest is a constraint, not leftover time: a configurable day off per week and no block after the late-night limit.
- The planner shows the forecast load per week, so peaks can be moved earlier.

**Built.** The exam-sprint planner (`plan_study.py`) already re-plans from now, respects sleep and busy times, and
since 2026-11-25 gives sat units no weight. Next: `day_off`, spacing intervals per lecture, and a semester horizon
(Track B "P" items).

## 7. Other disciplines

The unit config already holds what differs between units: assessment weights, exam format, sources, notation. Other
fields need other inputs and outputs (law: cases and essay plans; medicine: images and large-volume recall; maths:
proofs). Decision: keep the formats general (recall prompts, problems, mocks, sheets) and add a `discipline` field
only when a second field's student tries it, with their material as the test case.

## 8. Students for students

The peer share (S0) is the first step: shared practice material, pseudonymous class results (at least 5 attempts
before anything but n is published), error reports, and never assessment content or personal data. The risks the
notes name are real and stay design rules:
- **Academic integrity:** practice material only; never past assessment answers.
- **Privacy:** aggregates only; pseudonymous, and the consent note says so.
- **Wrong AI content:** checks, class error reports and the version hash on every question.
- **Copyright:** course slides are never re-shared.

A wider rollout (other units, other students, a shared question bank with year and lecturer versions) waits for S1
and for the front-end decision (docs/FRONTEND_OPTIONS.md).
