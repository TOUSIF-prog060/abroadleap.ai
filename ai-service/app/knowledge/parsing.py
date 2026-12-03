"""Turn uploaded files into structured sections: [{heading_path, page, blocks:[str]}].

Supported in the prototype: .md, .txt, .pdf, .docx. (Scanned PDFs need OCR - flagged, not guessed.)"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree


class UnsupportedFile(ValueError):
    pass


@dataclass
class Section:
    heading_path: str
    page: int | None = None
    blocks: list[str] = field(default_factory=list)


def _split_blocks(text: str) -> list[str]:
    """Paragraphs separated by blank lines. Tables and bullet lists stay together as one block."""
    blocks: list[str] = []
    for raw in re.split(r"\n\s*\n", text):
        block = raw.strip()
        if block:
            blocks.append(block)
    return blocks


def parse_markdown(text: str, title: str) -> list[Section]:
    sections: list[Section] = []
    stack: list[tuple[int, str]] = []
    current = Section(heading_path=title)
    buffer: list[str] = []

    def flush() -> None:
        nonlocal buffer
        body = "\n".join(buffer).strip()
        if body:
            current.blocks.extend(_split_blocks(body))
        buffer = []

    for line in text.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            flush()
            if current.blocks:
                sections.append(current)
            level, heading = len(m.group(1)), m.group(2).strip()
            stack = [(lvl, h) for lvl, h in stack if lvl < level] + [(level, heading)]
            current = Section(heading_path=" > ".join(h for _, h in stack))
        else:
            buffer.append(line)
    flush()
    if current.blocks:
        sections.append(current)
    return sections


def parse_pdf(data: bytes, title: str) -> list[Section]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    sections: list[Section] = []
    total_chars = 0
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = re.sub(r"[ \t]+", " ", text)
        total_chars += len(text.strip())
        blocks = _split_blocks(text) or ([text.strip()] if text.strip() else [])
        # PDFs often lack blank lines: fall back to ~6-line groups
        if len(blocks) == 1 and blocks[0].count("\n") > 12:
            lines = blocks[0].splitlines()
            blocks = ["\n".join(lines[j:j + 6]) for j in range(0, len(lines), 6)]
        if blocks:
            sections.append(Section(heading_path=f"{title} > page {i}", page=i, blocks=blocks))
    if total_chars < 50 * max(1, len(reader.pages)) * 0.2:
        raise UnsupportedFile("This PDF has almost no extractable text (probably scanned). OCR is needed.")
    return sections


def parse_docx(data: bytes, title: str) -> list[Section]:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        root = ElementTree.fromstring(zf.read("word/document.xml"))
    lines: list[str] = []
    for para in root.iter(f"{{{ns['w']}}}p"):
        style = para.find("w:pPr/w:pStyle", ns)
        text = "".join(t.text or "" for t in para.iter(f"{{{ns['w']}}}t")).strip()
        if not text:
            lines.append("")
            continue
        style_val = style.get(f"{{{ns['w']}}}val", "") if style is not None else ""
        m = re.match(r"Heading(\d)", style_val)
        lines.append(f"{'#' * int(m.group(1))} {text}" if m else text)
        lines.append("")
    return parse_markdown("\n".join(lines), title)


def parse_file(filename: str, data: bytes, title: str) -> list[Section]:
    name = filename.lower()
    if name.endswith((".md", ".markdown", ".txt")):
        return parse_markdown(data.decode("utf-8", errors="replace"), title)
    if name.endswith(".pdf"):
        return parse_pdf(data, title)
    if name.endswith(".docx"):
        return parse_docx(data, title)
    raise UnsupportedFile("Supported formats: .md, .txt, .pdf, .docx")
