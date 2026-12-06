# Your data, the AI, and your university's rules

## What stays on your machine

The code is public; nothing of yours is in it. Your notes, recall files, checks, marks, settings and logins live in
your vault and in files beside the code that are never committed (`.env`, `config/`, `state/`, `.secrets/`). Every
commit to this project is scanned for personal data. The Obsidian panel makes no network calls itself.

## What leaves your machine, and to whom

Only when a task uses the AI, and only that task's inputs:

| Backend | What is sent | To |
|---|---|---|
| `handoff` | nothing by the pipeline: you upload the task's files to the chat you chose | that chat's provider |
| `command` | the task's files are copied into a folder the agent reads | the agent's provider (Anthropic, OpenAI, Google) |
| `agy` | the task's files and prompt | Google (your AI Pro account) |
| `api` | the task's files and prompt | Google (the Gemini API) |

A task's inputs are what it needs: for preparing a lecture, that lecture's slides; for checking an attempt, your
scanned attempt, the lecture's slides and its recall file; for a practice paper, the unit's slides, tutorials and
your own record of what you got wrong. Nothing else is sent, and never your marks, your `.env` or your login.

**Whether the provider may learn from what you send depends on your plan, not on this tool.** As a rule of thumb, free
consumer tiers may use your content to improve their models and paid or education plans usually don't. Check the
current terms of the plan you use (for example, the Gemini API's free and paid tiers differ). A university's own AI
(such as an education plan your university provides) usually has the strictest terms: prefer it when you have it.

**Sharing with classmates** (optional, [SHARING.md](SHARING.md)) copies only study material you choose to a folder
you share with the people you invite. Your marks, your own notes and your error log never go there, and the export
refuses to write a file that still contains your student ID, your email or your name.

## Using AI with your studies, honestly

- **Study tools are for study.** Recall checks, practice papers and worked examples are for learning your course
  material, not for handing in.
- **Two kinds of assessment.** Universities increasingly split assessments into two lanes: **secure assessments**
  (exams, in-person or supervised tests), where AI is not allowed, and **open assessments** (most assignments and
  online quizzes), where the unit says whether and how AI may be used and expects you to acknowledge it. Never use the
  pipeline on a secure assessment.
- **Rules are recorded per assessment.** Each assignment or quiz in your unit config records its AI rule
  (`ai: allowed` or `ai: not allowed`); one you haven't checked counts as not allowed.
- **Assignment help, gear 1 (hints):** runs only where the assignment's rules allow AI. It reviews your own working
  part by part and gives hints, never full solutions. Where AI isn't allowed, assignment help is off: study the course
  content with the study tools instead.
- **Assignment help, gear 2 (full help):** runs only after you switch to it yourself, and only where the rules allow
  AI. It writes an AI-use declaration that records when you switched and what the AI did.
- **Quiz checker:** checks your answers after a quiz closes. While a quiz is open it runs only where that quiz's rules
  allow AI, and the check is marked as AI-assisted.
- **Check your unit's rules.** Universities set AI rules per assessment (some allow AI, some forbid it, some ask you to
  declare it); your unit outline and assessment instructions say which. Study material for yourself is usually fine;
  if in doubt, ask your coordinator.
- **Lecture slides** belong to whoever made them. Using them for your own study is what they are for; check your
  university's rules before uploading them to an AI service, and never share them beyond the people the course
  already shares them with.
- **The AI can be wrong.** Every check links the slide page it relied on: if a verdict looks wrong, the slide is the
  authority. Practice papers' solutions are checked by a second AI pass, which still isn't the same as a person.
- **Attempt first.** The design keeps the AI to checking and to hints, because doing the work yourself is what
  builds the understanding the exam tests ([IDEAS_RESEARCH.md](IDEAS_RESEARCH.md)).
