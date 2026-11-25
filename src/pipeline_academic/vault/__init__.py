"""The vault's Markdown formats, each defined in one place (docs/REFACTOR_PLAN.md, R2).

    markdown   front matter and `## section` handling for any note
    ledger     append-once keyed lines (error log, notes-sheet and handbook to-dos, Canvas feedback)
    progress   00_dashboard/progress.md: unit sections, ticks, counters, new lectures
    paper      mock papers: question blocks, sections, the solutions separator, parts, stable question IDs
    recall     recall files: the exam-style problems

Every module is pure text in, text out, standard library only. markdown and paper also run on classmates' machines
(share_vault.py copies this folder next to peer.py), so they stay Python 3.10-compatible and import nothing else.
"""
