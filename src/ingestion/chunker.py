"""Use whitespace estimates for chunk budgets, including the indexed context header."""

import re
from collections.abc import Iterator
from uuid import NAMESPACE_URL, uuid5

from src.schemas.documents import Chunk, ParsedDocument

CODE = re.compile(r"(?ms)^ *?(`{3,}|~{3,})[^\n]*\n.*?^ *?\1[ \t]*(?=\n|$)")


def windows(text: str, size: int, overlap: int) -> Iterator[str]:
    words = list(re.finditer(r"\S+", text))
    # Prefer natural breakpoints, while keeping even a long paragraph bounded.
    breaks: list[list[int]] = [[], [], []]
    for i in range(1, len(words)):
        gap = text[words[i - 1].end() : words[i].start()]
        if gap.count("\n") >= 2:
            breaks[0].append(i)
        elif "\n" in gap:
            breaks[1].append(i)
        elif words[i - 1][0].endswith((".", "!", "?")):
            breaks[2].append(i)
    from bisect import bisect_left, bisect_right

    starts = [w.start() for w in words]
    fences = [
        (bisect_left(starts, m.start()), bisect_left(starts, m.end())) for m in CODE.finditer(text)
    ]
    start = 0
    while start < len(words):
        end = min(start + size, len(words))
        if end < len(words):
            for candidates in breaks:
                idx = bisect_right(candidates, end) - 1
                if idx >= 0 and candidates[idx] > start + max(size // 2, overlap):
                    end = candidates[idx]
                    break
            for left, right in fences:
                if left < end < right and right - left <= size:
                    end = right if right - start <= size else left
                    break
        yield text[words[start].start() : words[end - 1].end()]
        if end == len(words):
            break
        next_start = end - overlap if end - start > overlap else end
        for left, right in fences:
            if left < next_start < right and right - left <= size:
                next_start = left if left > start and end - left < size else right
                break
        start = next_start


def chunk_document(document: ParsedDocument, size: int = 450, overlap: int = 70) -> list[Chunk]:
    if not 0 <= overlap < size:
        raise ValueError("Require 0 <= overlap < size")
    chunks: list[Chunk] = []
    for section in document.sections:
        heading = section.heading or "Overview"
        header = f"[Doc: {document.title} | Section: {heading}]"
        budget = size - len(header.split())
        if budget < 1:
            raise ValueError("Chunk budget too small for document header")
        for body in windows(section.text, budget, min(overlap, budget - 1)):
            index = len(chunks) + 1
            chunk_id = f"{document.doc_id}::c{index:02d}"
            text = header + "\n" + body
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    point_id=str(uuid5(NAMESPACE_URL, chunk_id)),
                    doc_id=document.doc_id,
                    title=document.title,
                    source_file=document.source_file,
                    section_title=section.heading,
                    page_number=section.page_number,
                    chunk_index=index,
                    text=text,
                    token_count=len(text.split()),
                )
            )
    return chunks
