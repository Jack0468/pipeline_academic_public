# Lecture recording transcripts: can the pipeline fetch them from Echo360?

Status: research log (2026-11-26). No code yet. Picked up after exams as part of Track B (BLUEPRINT.md,
"T: Lecture recording transcripts"). Related: `scripts/canvas_sync.py` (the Canvas mirror this would sit beside),
[ARCHITECTURE.md](ARCHITECTURE.md).

## The question

The university records lectures in Echo360 (now called "Echo Video"), opened from a Canvas course's Echo360 tool
link (an LTI launch). A recording's transcript is the only record of what the lecturer *said*: spoken emphasis,
worked examples done live with their answers, points that are not on the slides, and any hints about the exam.
Can the pipeline collect these transcripts per unit, automatically, and use them like the slides?

## Short answer

Probably yes, with one unknown to test (the login). The transcript itself is downloadable by students. Getting
into Echo360 without a browser is the hard part.

## What we know

| Fact | Source | Confidence |
|---|---|---|
| A lesson's **Download** button opens a "Download Assets" dialog with the **Transcript** tab first; TXT and VTT are offered | Echo360 support; City, University of London guide | High (documented) |
| Transcripts can always be downloaded; students can't download interactive media (transcripts included) until they have answered every poll in the lesson | Echo360 support | High |
| Media downloads can be off by default per course (instructor setting); transcripts are the exception above | Stony Brook IT | Medium (other institution) |
| Transcripts are made by Echo360's automatic speech recognition (ASR) | Macquarie, UTAS, ANU guides | High |
| A manual download is named `<media name>-transcript.txt` / `.vtt`; the VTT has timestamps, `<v Speaker N>` voice tags and per-word confidence in `NOTE CONF` lines | A real download (2026-11-26) | High (seen) |
| The official Echo360 public API needs institution-level API credentials; not available to a student | Echo360 developer docs (not re-checked) | Medium |
| Community downloaders log in through a browser or copied cookies and list a course's lessons: `soraxas/echo360` (PyPI `echo360`, browser driver), `dualscyther/echo360` (adapted for this university), `fjebaker/ReEcho` (cookies from a copied cURL request) | GitHub, PyPI | Medium (videos, not transcripts; may be stale) |
| None of those tools fetches transcripts; the transcript download URL is undocumented | Search, 2026-11-26 | Medium |
| No university policy page on students downloading recordings or transcripts was found | Search, 2026-11-26 | Unknown: check before automating |

## The unknown: logging in

The Canvas API token (`CANVAS_TOKEN`, already used by `canvas_sync.py`) does not reach Echo360, which is a
separate system entered through an LTI launch. Two routes, in order of preference:

1. **Canvas sessionless launch** (to test first). Canvas has an API call that turns a token into a one-time
   launch of an external tool: `GET /api/v1/courses/:course_id/external_tools/sessionless_launch?id=<tool id>`
   (the tool id is the number in the course's Echo360 link, `.../external_tools/<tool id>`). It returns a URL
   that performs the launch. If following it (submitting the LTI form it returns) leaves an Echo360 session
   cookie, everything can run headless on the token the pipeline already has. Unknowns: the institution may
   disable it; Echo360 may redirect to its own SSO after the launch.
2. **A browser profile you log into once** (fallback). Playwright with a persistent profile: you sign in through
   university SSO once; the script reuses the cookies until they expire, and asks you to sign in again when
   they do. This is what the community tools do.

Either way, the lesson list and transcript endpoints are internal and undocumented. Find them once by recording
the network traffic (browser DevTools, HAR file) while clicking Download > Transcript > VTT in your own session,
then code against those URLs. Expect them to change without notice; the sync must fail loudly, not silently.

**Fallback if a unit turns transcripts off:** download the video where downloads are allowed and transcribe it
locally (Whisper or similar), or transcribe the audio track only.

## Design sketch (fits the existing pipeline)

- **`ingest_transcripts.py` first** (useful even if automation never works): picks up `*-transcript.vtt` (and
  `.txt`) from Downloads, matches each to a unit and week (by the media name, the lesson date, or asking), and
  files it under the unit's OneDrive folder, e.g. `<unit>/recordings/<YYYY-MM-DD> <title>.vtt`. Keep the VTT:
  timestamps let a note link back to the minute in the recording.
- **`echo_sync.py`**, modelled on `canvas_sync.py`: per unit, list the lessons, download each new transcript,
  remember lesson IDs and versions in `state/echo/<unit id>.json` so reruns fetch only what changed. Same rules
  as the Canvas mirror: read-only, never deletes, nothing is added to `sources:` automatically (list unfiled
  transcripts in the unit's hub instead), and sat units are never touched (`common.work_units()`).
- **Config:** a `transcripts:` source kind in the unit config, resolved by `unit_inputs.py` like `lectures:`;
  optional `echo360:` block per unit (section ID, tool id) if it can't be found from the Canvas course.
- **Cleaning:** strip `NOTE CONF` lines; merge cues into paragraphs per speaker; drop the pre-lecture chatter;
  keep confidence to flag low-confidence technical terms (ASR misspells them: "responsibility" for
  responsivity, "photo dialled" for photodiode). A glossary pass against the slide text can fix most.
- **Uses (bulk reading goes to agy, per the dispatch rule):**
  - *Emphasis extract* per lecture: what the lecturer calls important, "remember", "exam", "you should be able
    to"; live worked examples with their numbers and answers; spoken points that are not on the slides. Written
    as a short note next to the lecture's recall file.
  - *Missed-lecture check*: diff a transcript against the unit's formula backbone and notes sheet, and list what
    is missing (done by hand on 2026-11-26 for one lecture: about six spoken points were not on the sheet, none
    were exam hints).
  - Inputs to recall questions, the backbone, cheatsheet topic experts and the handbook, ranked below the
    slides and your own notes (transcripts are ASR and conversational).
- **Privacy:** transcripts record other people: classmates' names and questions, and the lecturer. Keep them in
  the vault/OneDrive only, never in this repo; `share: never`; never in the peer share or a ChatGPT Edu upload.
  Add a `publish_block_patterns` entry so `check_personal.py` blocks a transcript if one is ever staged.

## Next steps (after exams)

1. Check the university's rules on downloading recordings and transcripts (unit outline, Canvas, or ask).
2. Probe, about 30 min, together: (a) the sessionless launch with the existing token; (b) one HAR capture of a
   transcript download, to find the lesson-list and transcript URLs.
3. Build `ingest_transcripts.py` (manual drop) regardless of the probe's result.
4. If the probe works: `echo_sync.py`, then the emphasis extract and the missed-lecture check.

## Sources

- [Echo360 support: downloading a transcript](https://support.echo360.com/hc/en-us/articles/11077285975565)
- [3Play Media: Echo360, download a transcript](https://support.3playmedia.com/hc/en-us/articles/227733448-Echo360-Download-a-Transcript)
- [City, University of London: lecture capture transcripts](https://city-uk-ett.libguides.com/staff/lecture-capture/after/transcripts)
- [Stony Brook IT: enable downloads in Echo360](https://it.stonybrook.edu/node/5901)
- [Macquarie: lecture recordings (ASR transcripts)](https://students.mq.edu.au/support/technology/systems/ilearn/lecture-recordings)
- [soraxas/echo360 on PyPI](https://pypi.org/project/echo360/)
- [dualscyther/echo360](https://github.com/dualscyther/echo360)
- [fjebaker/ReEcho](https://github.com/fjebaker/ReEcho)
