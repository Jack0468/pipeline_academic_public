"""Transcribe the student's handwritten ink from OneNote PDF exports (rank 1 source).

OneNote ink can't be exported as text by any tool, so: OneNote → File → Export → PDF (per section),
list the PDF under `sources.handwritten` in the unit config, then run this. Pages are split into
chunks and sent to Gemini vision; only handwriting is transcribed, as [!mine] / [!confused] /
[!check] callouts.

Output: <vault>/units/<unit>/sources/handwritten_<stem>.md (plus a confusion summary at the top)

Usage:
    python scripts/extract_handwriting.py [--unit ABCD1004] [--chunk 20] [--workers 3]
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from pipeline_academic import diag, gemini, notation
from pipeline_academic.common import (
    ALLOW_SAT_HELP,
    PROMPTS,
    STATE,
    TZ,
    Manifest,
    file_hash,
    file_uri,
    fill,
    find_sources,
    transcription_content,
    transcription_for,
    unit_path,
    work_units,
)

_lock = threading.Lock()


def split(pdf: Path, size: int, tag: str) -> list[tuple[int, int, Path]]:
    reader = PdfReader(str(pdf))
    n = len(reader.pages)
    outdir = STATE / "chunks" / tag
    outdir.mkdir(parents=True, exist_ok=True)
    chunks = []
    for a in range(0, n, size):
        b = min(a + size, n)
        dst = outdir / f"p{a + 1:03d}-{b:03d}.pdf"
        if not dst.exists():
            w = PdfWriter()
            for i in range(a, b):
                w.add_page(reader.pages[i])
            w.compress_identical_objects()
            with open(dst, "wb") as f:
                w.write(f)
        chunks.append((a + 1, b, dst))
    return chunks


def transcribe_chunk(chunk, u: dict, pdf: Path, part_dir: Path, src_hash: str, template: str, manifest: Manifest,
                     stop: threading.Event) -> str:
    """One chunk of pages to Markdown (cached by the scan's hash). A quota stop sets `stop` for the other workers."""
    a, b, cpdf = chunk
    key, part = f"{pdf.name}:{a}-{b}", part_dir / f"p{a:03d}-{b:03d}.md"
    if part.exists() and manifest.done(key, src_hash):
        return f"  = p{a}-{b} (cached)"
    if stop.is_set():
        return f"  … p{a}-{b} left for the next run"
    prompt = (fill(template, first=a, last=b, offset=a - 1, unit_code=u["code"], unit_name=u["name"])
              + "\n\n" + notation.legend(u))         # your shorthand; cached parts are not redone
    try:
        text = gemini.pdf_to_markdown(cpdf, prompt, temperature=0.1)
    except gemini.DailyQuotaExhausted as e:
        stop.set()
        return f"  STOPPED at p{a}-{b}: {e}"
    part.write_text(text + "\n", "utf-8")
    with _lock:
        manifest.mark(key, src_hash)
    return f"  ok p{a}-{b}"


def transcribe_parts(u, pdf, chunks, part_dir, src_hash, template, manifest, stop, workers: int) -> bool:
    """All chunks, `workers` at a time; -> whether any new part was written."""
    new_parts = False
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(transcribe_chunk, c, u, pdf, part_dir, src_hash, template, manifest, stop)
                   for c in chunks]
        for f in futures:
            try:
                res = f.result()
                new_parts |= res.startswith("  ok")
                print(res, flush=True)
            except Exception as e:
                diag.record(__name__, e)       # the traceback, for later
                print(f"  FAIL {str(e)[:200]}", flush=True)
    return new_parts


def transcription_text(u: dict, pdf: Path, parts: list[Path], n_chunks: int) -> tuple[str, int]:
    """(the transcription note, number of open questions) from the transcribed parts."""
    body = "\n\n".join(p.read_text("utf-8").strip() for p in parts)
    confused = re.findall(r"^> \[!confused\]\s*\n((?:>.*\n?)+)", body, re.M)
    head = ["---", f"unit: {u['code']}", "type: transcription", "source: handwritten", "rank: 1",
            f"transcribed_by: {gemini.model_name()}", f"generated: {datetime.now(TZ):%Y-%m-%d}",
            f"original: \"{file_uri(pdf)}\"", f"chunks: {len(parts)}/{n_chunks}", "---", "",
            f"# {u['code']}: your handwritten annotations",
            "", f"Machine transcription of your ink from [{pdf.name}]({file_uri(pdf)}). "
            "Your words outrank slide content. Where a transcription looks wrong, the PDF is the truth.", "",
            f"## Your open questions ({len(confused)})",
            "Things you marked as unclear while learning. Resolve each one before the exam.", ""]
    head += [f"- [ ] {' '.join(ln.lstrip('> ').strip() for ln in c.strip().splitlines())}" for c in confused]
    return "\n".join(head) + "\n\n## Page by page\n\n" + body + "\n", len(confused)


def content_hash(text: str) -> str:
    return hashlib.sha256(transcription_content(text).encode()).hexdigest()[:16]


def write_transcription(u: dict, pdf: Path, text: str, new_parts: bool, manifest: Manifest) -> Path | None:
    """Writes the note, never over your corrections: an edited note is kept while the scan is unchanged, and moved
    to _archive/ before a changed scan is re-transcribed. -> the note, or None when it was kept."""
    out = transcription_for(u, pdf)          # a transcription you renamed keeps its name
    out.parent.mkdir(parents=True, exist_ok=True)
    okey = f"{u['code']}:written:{pdf.name}"
    if out.exists():
        cur = out.read_text("utf-8")
        edited = (transcription_content(cur) != transcription_content(text)
                  and manifest.data.get(okey, {}).get("hash") != content_hash(cur))
        if edited and not new_parts:
            print(f"[kept] {out.name}: edited by hand and the scan is unchanged")
            return None
        if edited:
            arch = unit_path(u, "archive")
            arch.mkdir(parents=True, exist_ok=True)
            keep = arch / f"{out.stem}_edited_{datetime.now(TZ):%Y-%m-%d_%H%M}.md"
            out.replace(keep)
            print(f"[archived] your edited copy as _archive/{keep.name}: the scan changed, re-transcribed")
    out.write_text(text, "utf-8")
    manifest.mark(okey, content_hash(text))
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-sat", action="store_true", help=ALLOW_SAT_HELP)
    ap.add_argument("--unit", nargs="*")
    ap.add_argument("--chunk", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()

    template = (PROMPTS / "handwriting_annotations.md").read_text("utf-8")
    manifest = Manifest("handwriting")
    stop = threading.Event()
    for u in work_units(args.unit, args.allow_sat):
        for pdf in find_sources(u, "handwritten"):
            src_hash = file_hash(pdf)
            tag = f"{pdf.stem}_{src_hash[:8]}"     # a re-export gets fresh chunks/parts, never stale ones
            chunks = split(pdf, args.chunk, tag)
            part_dir = STATE / "handwriting_parts" / tag
            part_dir.mkdir(parents=True, exist_ok=True)
            print(f"{u['code']}: {pdf.name}: {len(chunks)} chunks of ≤{args.chunk} pages")
            new_parts = transcribe_parts(u, pdf, chunks, part_dir, src_hash, template, manifest, stop, args.workers)
            parts = sorted(part_dir.glob("p*.md"))
            text, n_open = transcription_text(u, pdf, parts, len(chunks))
            out = write_transcription(u, pdf, text, new_parts, manifest)
            if out:
                print(f"[written] {out}  ({len(parts)}/{len(chunks)} chunks, {n_open} open questions)")


if __name__ == "__main__":
    main()
