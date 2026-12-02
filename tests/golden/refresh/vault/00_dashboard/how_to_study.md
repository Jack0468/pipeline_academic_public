---
source: pipeline_academic
---
# How to study (exam sprint)

## The block (90 min)
1. **Blurt (5 min).** Notes closed. Write everything you remember about the block's topic.
2. **Check (15 min).** Open the slides and your notes. Fix gaps in a different colour. The gaps are the point.
3. **Recall questions (20 min).** `recall/<UNIT>_L<n>.md`. Answer out loud or on paper *before* expanding anything.
4. **Problems (45 min).** Tutorial / quiz / mock-exam questions using the hint ladder below.
5. **Log (5 min).** Every miss goes into `practice/error_log.md`. Every stuck point goes into `stuck_log.md`.

## Hint ladder (no AI until step 4)
1. Attempt cold for 20–25 min. Closed book first, then open notes.
2. Stuck: write one line in `stuck_log.md` saying exactly what you can't do. Check your notes and slides.
3. +10 min: find a *similar* worked example (lecture/tutorial), not this problem's solution.
4. Then AI in **hint-only** mode (paste `pipeline_academic/prompts/hint_tutor.md` into your chat AI as its
instructions): one hint at a time, never the working.
5. Only after a full attempt: compare with the solution and log every difference.

Why: in a large study (high-school maths), unrestricted AI during practice raised practice scores but cut exam scores by 17%; hint-only AI did not (Bastani et al., PNAS 2025).

## Open-book and notes-sheet exams are not easier
- Looking things up costs time you won't have (an exam's pace is often a minute or two per mark). Know the methods and look up only constants and long formulas.
- **Open-book units:** bring a *tabbed, indexed* binder. Build the index (`notes_sheet.md`) as you study, not the night before.
- **Restricted units (N × A4 sheets, see each unit's `exam.notes_sheet`):** writing the sheet *is* revision. Draft in `notes_sheet.md`, handwrite the final 2 days before.
- Put your **error-log traps** on the sheet. They're the mistakes you actually make.

## Evening spaced review (45 min)
Re-attempt, without looking, the recall questions you missed and the error-log items from the last 3 days, across all units.

## Exam simulation
Past papers come first if your unit releases them. Otherwise use the generated mock exams (`practice/mock_exam_<n>.md`, made on request: Practise my gaps in the panel). Time it strictly and allow only the permitted materials, then mark it honestly.
