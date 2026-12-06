# Plan: modes, subject selection, assignment help, and the marks button

Status: **decided and built 2026-12-06**: the marks buttons, the panel modes, the subject planner, assignment help
(`pipeline.py assignment` / `gear`) and the quiz checker (`pipeline.py quiz`). Assignments and quizzes are listed
per unit under `assignments:` and `quizzes:` in the unit config.

Decisions:
- Marks page: **both buttons**, Refresh marks (seconds) and Refresh marks and re-plan (about a minute).
- Modes: **the panel suggests a mode from the calendar; you can always switch**, and a search box reaches every
  action from any mode.
- Assignment gear 2: **only when you switch** (never automatic), and only for assignments whose rules allow AI.
- Quizzes: **safe first, gated later**: a checker for practice quizzes and closed quizzes first; help during a
  quiz only where its rules allow AI.

## 1. The panel in modes

The panel now offers everything at once: three buttons, a twelve-tool More... menu, and cards for study and for
exams. A student at the start of semester doesn't need the exam handbook, and in exam week doesn't need subject
selection. So the panel gets **modes**, one per part of the academic year, each showing only what fits it.

| Mode | When | Shows |
|---|---|---|
| **Semester planning** | before and in the first weeks of a semester | subject selection, Add a unit, unit outlines, your study hours and rest day, calendar setup, marks and targets |
| **Regular study** | the semester's teaching weeks | Today, tonight's re-tests, Check my attempts, Prepare new lectures, lecture examples, handwriting, Update my plan |
| **Assignment help** | while an assignment is open | the open assignments with due dates and AI rules, the two gears (section 3), the AI-use declaration |
| **Exam season** | from about four weeks before the first exam | Practise my gaps (practice papers), the handbook or notes sheet, worked examples, word on the street, exam-day details |

- **Switching:** a row of four tabs at the top of the panel. The panel suggests a mode from the calendar (an exam
  within four weeks: exam season; an assignment due within its window: assignment help; before week 2: semester
  planning), shown as a highlighted tab, and you can always pick another. Modes only filter what is shown: every
  action stays reachable in every mode through a search box ("Find an action").
- **AI marking:** inside each mode, actions sit in two groups, **No AI** and **Uses AI**. Each AI action carries an
  icon (the same one everywhere, with a tooltip and screen-reader text: "Uses your AI"). The grouping also makes the
  privacy rule visible: everything under No AI stays on your computer.
- **Design rules:** one primary action per mode (the obvious next step: Update my plan, Check my attempts, Open the
  assignment, Practise my gaps); everything else secondary; the same card shapes in every mode; status in words, not
  colour alone; nothing hidden that the student needs this week.

Open questions: automatic mode suggestion (as above) or manual only? Four modes, or a fifth (for example "Thesis")?

## 2. Subject selection (semester planning)

**Principle: the rules decide, your data stays local, and the AI never sees your results.** Choosing units is mostly
rules: what each requirement still needs, prerequisites, prohibitions, and when a unit runs. A local program can work
all of that out; no AI is needed to know what you are allowed to take.

How it works:
1. **Your degree's rules**, from the university's public degree planner (at Sydney, CUSP: one page per degree, stream
   and year of commencement). Read once and cached, refreshed on request. The page is static HTML, so it can be read
   reliably; the unit pages it links give prerequisites, prohibitions and offering sessions.
2. **What you have done**, read locally from your results workbook or course inventory: unit codes and pass or
   fail only. Your marks are not needed and not read for this.
3. **The planner** works out, per requirement (core, projects, stream electives, free electives): the credit points
   still needed, and the units you are eligible for in each semester of the next year, with the reason any unit is
   not eligible ("needs ABCD3505 first", "not offered in Semester 1", "prohibition with ...").
4. **The page**: a private note in your vault, `00_dashboard/subject_planner.md`, with the requirement progress,
   the eligible units per semester, and for each unit its planner page and its official outline (the outline for the
   coming year appears around the start of semester; until then the latest one). Your interests (for example
   "telecommunications and optoelectronics") sort and highlight units; they don't change what is allowed.
5. **AI, optional and opt-in:** "Compare my shortlist" sends the AI only public material (the shortlisted units'
   descriptions and outlines) and the interests you typed, never your results or your history, and asks for a
   comparison of workload, assessment style and how each fits your interests.

Always checked against the official source: the page says so, and links the degree's handbook entry. A planner can
be wrong, and the faculty is the authority.

Open questions: is the course inventory enough for "what you have done" (codes and pass/fail), or should the planner
read the results workbook directly? Plan one year ahead, or the rest of the degree?

## 3. Assignment help: two gears

Built on the existing `uni_assignment` workflow (brief and marking criteria first, the student's working reviewed in
hints mode, solutions only when asked, every number verified, the AI-use declaration).

- **Gear 1, learning (from when the assignment opens):** hint mode only. You work the problems; the AI reviews your
  working part by part (done, wrong or missing), gives a hint and a check value, never the full solution, and logs
  each mistake to the error log, so the assignment teaches you the content. This is the friction that does the
  learning.
- **Gear 2, finishing (by default the last two days before it is due):** full help to get full marks: drafting from
  your own working, verifying every number in a script, explicit checks, fitting the length limit, proofreading, and
  a truthful AI-use declaration that lists what the AI did.
- **Gated by the assignment's AI rules.** Gear 2 unlocks only when the assignment allows AI use (at Sydney, an "open"
  assessment in the university's two-lane approach; the unit outline and the assignment's instructions say which).
  When an assignment forbids AI, the mode says so and stays in a study role (explaining the course content, not the
  assignment's questions). The window (two days) is a setting; you can switch to gear 2 earlier, and the declaration
  records when you did.
- Your scores on work done with AI don't count as evidence of what you know: the knowledge-gaps page leaves them out,
  as it already does for checks done with notes open.

Open questions: the default window for gear 2 (two days?), and whether gear 2 should ask you to confirm the AI rules
of each assignment once, or read them from the unit outline when it can.

## 4. Online open-book quizzes: a note on academic integrity

Many units run open-book online quizzes, and many students already use AI on them. Whether that is allowed depends on
the quiz, not on what is common: some units allow AI in open assessments (with acknowledgement), and using AI where a
quiz forbids it is academic misconduct, with real consequences.

So a quiz feature, if built, follows the same gate as gear 2:
- **Allowed (the quiz's or unit's rules permit AI):** a checker that compares your answers with the course material
  and explains disagreements, with the slide pages, before you submit, and notes the use for any declaration.
- **Not allowed, or unknown:** no help during the quiz. After the quiz closes, or on practice quizzes, the same checker
  becomes a learning tool: what you got wrong, and why.
- Quiz scores done with AI never count as evidence of knowledge (as above).

Open question: build the after-the-quiz and practice-quiz checker first (no integrity risk), and the during-the-quiz
checker only for quizzes that allow AI?

## 5. A refresh button inside the marks page

The plugin draws a button inside `00_dashboard/marks.md` (the marks page writes a small `study-loop` block at its top,
which the plugin renders as a button; without the plugin it shows as a line of text). What the button could run:

| Option | What it does | Time | When it's the right one |
|---|---|---|---|
| **Marks only** | re-reads your results workbook, recomputes what each exam needs, and rewrites the marks page | a few seconds | you just typed a new mark into the workbook and want the page to show it |
| **Full update** | the same, then re-plans your study blocks with the new weights, refreshes the vault pages, syncs Canvas and your calendar if set up | about a minute | a new mark should also move your study time (a unit you are now safe in gets less time) |
| **Both** | two buttons side by side | | you want the quick view, and the full re-plan when you're ready |

Neither uses AI. The marks themselves come from your results workbook in both cases: Canvas sync brings marker
feedback and the Canvas record, but doesn't write marks into the workbook.

Open question: which of the three?
