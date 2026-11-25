# USyd course study notes (peer share)

Study material for these units, shared between classmates. Open the folder as an Obsidian vault, or read the
Markdown directly (any Markdown viewer with LaTeX maths works).

- **[ABCD1001 Example Signals](ABCD1001/2099-S2/README.md)**: 0 lectures, 0 mock exam(s) with solutions
- **[ABCD1003 Example Control](ABCD1003/2099-S2/README.md)**: 2 lectures, 1 mock exam(s) with solutions
- **[ABCD1004 Example Networks](ABCD1004/2099-S2/README.md)**: 0 lectures, 0 mock exam(s) with solutions

## How to use it
1. Per lecture, answer the **free-recall prompts** closed-book first, then check against the slides.
2. Do the **exam-style problems** against the time allocation shown (exam pace per unit). Answers are collapsed:
   attempt first.
3. Sit a **mock exam** under real conditions before the final.
See `how_to_study.md` for the full method.

## Send back your marks (optional, about 5 minutes)
After sitting a mock, record your marks per question part, so everyone can see which questions the class finds
hard. From this folder (Python 3.10 or newer, nothing to install):

    python peer.py record ABCD1003 1             your marks for ABCD1003 mock exam 1, part by part
    python peer.py results ABCD1003 1            the class results next to yours
    python peer.py report ABCD1003 1 Q3 "..."    an error in a question or its solution
    python peer.py where                         where it found this folder, and your token

No Python? Fill in the mock's `mock_exam_<n>_results_template.csv` and save it as
`_submissions/<unit>/<session>/mock_exam_<n>/<any name>.csv`.

**What is shared, and who sees it.** Your file holds your marks per part, the option you chose (multiple choice),
minutes if you give them, the month you sat it, how it was marked and a random token made on your machine. No name,
SID or email. Only class aggregates are published, and only once at least 5 people have attempted a question.
OneDrive does show who created each file in `_submissions/`, to the sharer and to everyone in this group, so it is
not anonymous. Practice mocks only: never real exam questions, answers or marks. To withdraw, delete your files in
`_submissions/`, or send the sharer your token (`python peer.py token`).

## Read this
- **Most content is AI-generated** from the lecture slides (each file says so). Answers were spot-checked, not
  all verified: the slides and your lecturer are the authority. If you find an error, report it (above).
- **Academic integrity:** this is revision material, not assessment answers. It contains no assignment
  solutions. Don't use it for anything that is assessed.
- **No personal data:** marks, feedback and personal notes are deliberately not included.

_Generated 2099-11-16 by pipeline_academic `share_vault.py`. Layout: `<unit>/<year>-<session>/` so future
semesters and lecturers can sit side by side._
