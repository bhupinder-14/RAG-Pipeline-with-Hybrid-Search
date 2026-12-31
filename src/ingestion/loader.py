"""Parse text and PDF pages. Keep retrieval identifiers independent of the host path."""

import re
from pathlib import Path, PurePosixPath

import pymupdf

from src.schemas.documents import ParsedDocument, ParsedSection

EXTENSIONS = {".md", ".txt", ".pdf"}
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def _slug(part: str) -> str:
    slug = re.sub(r"[^\w.-]+", "-", part.casefold()).strip(".-")
    if not slug:
        raise ValueError("Choose file and folder names with letters or numbers")
    return slug


def _text_sections(text: str, title: str) -> tuple[str, list[ParsedSection]]:
    sections: list[ParsedSection] = []
    stack: dict[int, str] = {}
    lines: list[str] = []
    fence = ""
    titled = False

    def flush():
        if body := "\n".join(lines).strip():
            sections.append(ParsedSection(heading=" > ".join(stack.values()) or None, text=body))
        lines.clear()

    for line in text.splitlines():
        if mark := FENCE.match(line):
            if not fence:
                fence = mark[1]
            elif mark[1].startswith(fence):
                fence = ""
        if not fence and (match := HEADING.match(line)):
            flush()
            level, label = len(match[1]), match[2].strip()
            stack = {k: v for k, v in stack.items() if k < level}
            if level == 1 and not titled:
                title, titled = label, True
            else:
                stack[level] = label
        else:
            lines.append(line)
    flush()
    return title, sections


def parse_bytes(source: str, raw: bytes) -> ParsedDocument:
    path = PurePosixPath(source)
    kind = path.suffix.lower()
    if kind not in EXTENSIONS or path.is_absolute() or ".." in path.parts:
        raise ValueError("Provide a relative Markdown, text or PDF path")
    doc_id = "/".join(_slug(s) for s in path.with_suffix("").parts)
    title = path.stem.replace("-", " ").replace("_", " ")
    if kind == ".pdf":
        try:
            with pymupdf.open(stream=raw, filetype="pdf") as pdf:
                if pdf.needs_pass or pdf.page_count > 500:
                    raise ValueError("Encrypted or oversized PDF")
                sections = [
                    ParsedSection(heading=f"Page {i}", page_number=i, text=body)
                    for i, page in enumerate(pdf, 1)
                    if (body := page.get_text().strip())
                ]
                if sections:
                    title = sections[0].text.splitlines()[0][:150]
        except (RuntimeError, ValueError, pymupdf.FileDataError, pymupdf.EmptyFileError) as exc:
            raise ValueError("Cannot read PDF") from exc
    else:
        title, sections = _text_sections(raw.decode("utf-8-sig"), title)
    return ParsedDocument(
        doc_id=doc_id, title=title, source_file=source, file_type=kind[1:], sections=sections
    )


def load_corpus(root: Path, directory: Path | None = None) -> list[ParsedDocument]:
    base = root.resolve()
    target = (directory or root).resolve()
    if not target.is_relative_to(base) or not target.is_dir():
        raise ValueError("Choose an existing directory inside CORPUS_DIR")
    docs = []
    for path in sorted(target.rglob("*")):
        if path.suffix.lower() not in EXTENSIONS or not path.is_file():
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(base):
            raise ValueError("Document symlinks are unsupported")
        docs.append(parse_bytes(path.relative_to(base).as_posix(), path.read_bytes()))
    return docs
