"""Reading PDFs without requiring PyMuPDF.

PyMuPDF is licensed GNU AGPL-3.0 (or commercially by Artifex), so it is an optional extra (`pip install -e ".[pdf]"`):
see THIRD_PARTY_LICENSES.md. The everyday jobs (counting pages, reading a page's text, cutting a few slide pages into a
smaller PDF) use PyMuPDF when it is installed, because it is faster and reads text a little better, and otherwise pypdf
(BSD-3-Clause, always installed). The print tools (handbook, notes sheet, book index, reference conversion) need PyMuPDF
and say so plainly through `need_pymupdf`.

Every function here raises OSError for a file it can't read (locked, half-synced, damaged), whichever library read it.
"""
from __future__ import annotations

from pathlib import Path
from types import ModuleType

INSTALL_HINT = 'pip install -e ".[pdf]" (or uv pip install -e ".[pdf]")'


def have_pymupdf() -> bool:
    try:
        import pymupdf  # noqa: F401
    except ImportError:
        return False
    return True


def need_pymupdf(feature: str) -> ModuleType:
    """PyMuPDF for a feature that can't work without it, or a clear error saying how to add it."""
    try:
        import pymupdf
    except ImportError:
        raise RuntimeError(f"{feature} needs PyMuPDF, an optional extra (licence: GNU AGPL-3.0, see "
                           f"THIRD_PARTY_LICENSES.md). Install it with: {INSTALL_HINT}") from None
    return pymupdf


def _pypdf_reader(p: Path):
    from pypdf import PdfReader
    try:
        return PdfReader(str(p))
    except Exception as e:   # pypdf raises its own error types for damaged files
        raise OSError(f"can't read {p.name}: {e}") from e


def page_count(p: Path) -> int:
    if have_pymupdf():
        import pymupdf
        try:
            with pymupdf.open(str(p)) as d:
                return d.page_count
        except (RuntimeError, ValueError) as e:
            raise OSError(f"can't read {p.name}: {e}") from e
    return len(_pypdf_reader(p).pages)


def page_texts(p: Path) -> list[str]:
    """The text layer of each page ("" for a scanned page with none)."""
    if have_pymupdf():
        import pymupdf
        try:
            with pymupdf.open(str(p)) as d:
                return [pg.get_text() for pg in d]
        except (RuntimeError, ValueError) as e:
            raise OSError(f"can't read {p.name}: {e}") from e
    try:
        return [pg.extract_text() or "" for pg in _pypdf_reader(p).pages]
    except OSError:
        raise
    except Exception as e:
        raise OSError(f"can't read {p.name}: {e}") from e


def write_subset(src: Path, pages: list[int], out: Path) -> None:
    """Copy the 1-based `pages` of `src`, in order, into a new PDF at `out`."""
    if have_pymupdf():
        import pymupdf
        with pymupdf.open(str(src)) as d:
            sub = pymupdf.open()
            for q in pages:
                sub.insert_pdf(d, from_page=q - 1, to_page=q - 1)
            sub.save(str(out), garbage=4, deflate=True)
            sub.close()
        return
    from pypdf import PdfWriter
    reader = _pypdf_reader(src)
    w = PdfWriter()
    for q in pages:
        w.add_page(reader.pages[q - 1])
    w.compress_identical_objects()      # its defaults drop duplicate and unused objects (names differ across versions)
    with open(out, "wb") as f:
        w.write(f)
