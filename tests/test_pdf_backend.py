"""PyMuPDF is optional (AGPL-3.0, THIRD_PARTY_LICENSES.md): the everyday PDF jobs work through pypdf without it, and
the print tools say plainly how to add it."""
import sys

import pymupdf
import pytest

from pipeline_academic import pdf_backend


@pytest.fixture
def deck(tmp_path):
    p = tmp_path / "deck.pdf"
    d = pymupdf.open()
    for i in range(1, 6):
        d.new_page().insert_text((72, 72), f"Slide {i} about poles")
    d.save(str(p))
    d.close()
    return p


@pytest.fixture
def no_pymupdf(monkeypatch):
    monkeypatch.setitem(sys.modules, "pymupdf", None)      # `import pymupdf` now raises ImportError


def test_pypdf_fallback_reads_pages_and_text(deck, no_pymupdf):
    assert not pdf_backend.have_pymupdf()
    assert pdf_backend.page_count(deck) == 5
    texts = pdf_backend.page_texts(deck)
    assert len(texts) == 5 and "Slide 3" in texts[2]


def test_pypdf_fallback_cuts_a_subset(deck, tmp_path, no_pymupdf):
    out = tmp_path / "sub.pdf"
    pdf_backend.write_subset(deck, [2, 4], out)
    texts = pdf_backend.page_texts(out)
    assert len(texts) == 2 and "Slide 2" in texts[0] and "Slide 4" in texts[1]


@pytest.mark.parametrize("missing", [False, True])
def test_unreadable_file_is_oserror(tmp_path, monkeypatch, missing):
    if missing:
        monkeypatch.setitem(sys.modules, "pymupdf", None)
    bad = tmp_path / "half_synced.pdf"
    bad.write_bytes(b"not a pdf")
    with pytest.raises(OSError):
        pdf_backend.page_count(bad)
    with pytest.raises(OSError):
        pdf_backend.page_texts(bad)


def test_print_tools_say_how_to_add_it(no_pymupdf):
    with pytest.raises(RuntimeError, match=r"Printing the handbook needs PyMuPDF.*AGPL-3\.0.*\.\[pdf\]"):
        pdf_backend.need_pymupdf("Printing the handbook")


def test_core_install_does_not_require_pymupdf():
    import re
    from pathlib import Path
    text = (Path(__file__).parents[1] / "pyproject.toml").read_text("utf-8")      # no tomllib on Python 3.10
    deps = re.search(r"(?m)^dependencies = \[(.*?)\]", text).group(1)
    assert "pymupdf" not in deps.lower()
    assert re.search(r'(?m)^pdf = \["pymupdf"\]', text)
