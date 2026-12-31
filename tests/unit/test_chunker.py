from pathlib import Path
from uuid import UUID

import pytest

from src.ingestion.chunker import chunk_document
from src.ingestion.loader import load_corpus, parse_bytes


def test_headings_and_stable_ids():
    doc = parse_bytes("guides/Best Fix.md", b"# Fix\n## Cache\n### TTL\nset TTL\n## DB\nrollback")
    a, b = chunk_document(doc)
    assert a.section_title == "Cache > TTL"
    assert a.text.startswith("[Doc: Fix | Section: Cache > TTL]")
    assert b.chunk_id == "guides/best-fix::c02"
    assert UUID(a.point_id).version == 5
    assert chunk_document(doc)[0] == a


def test_window_and_overlap():
    words = [str(i) for i in range(300)]
    chunks = chunk_document(parse_bytes("demo.txt", " ".join(words).encode()), 40, 8)
    assert all(c.token_count <= 40 for c in chunks)
    for a, b in zip(chunks, chunks[1:], strict=False):
        assert a.text.split()[-8:] == b.text.split("\n")[1].split()[:8]
    assert set(words) <= set(" ".join(c.text for c in chunks).split())


def test_code_and_empty():
    code = "```py\n# comment\nprint('a b c d e f g')\n```"
    raw = ("before " * 15 + "\n\n" + code + "\n\n" + "after " * 20).encode()
    chunks = chunk_document(parse_bytes("run.md", raw), 25, 3)
    assert any(code in c.text for c in chunks)
    assert all(c.text.count("```") in (0, 2) for c in chunks)
    assert not chunk_document(parse_bytes("empty.txt", b"  "))
    with pytest.raises(ValueError):
        chunk_document(parse_bytes("x.txt", b"one"), 15, 15)


def test_real_corpus_and_pdf():
    docs = load_corpus(Path("data/corpus"))
    assert len(docs) == 32
    chunks = [c for doc in docs for c in chunk_document(doc)]
    assert len(chunks) == len({c.point_id for c in chunks}) == 61
    assert [c.page_number for c in chunks if c.source_file.endswith(".pdf")] == [1, 2, 1, 2]
