"""Structure-aware chunking.

Rules (see docs/05-rag-pipeline.md):
* never cross a section (heading) boundary
* never split a block (paragraph, table, example dialogue)
* target ~350 tokens, overlap the last block of the previous chunk
* the heading path is prepended to the text that gets embedded ("contextual header")"""
from __future__ import annotations

from dataclasses import dataclass

from .parsing import Section


def count_tokens(text: str) -> int:
    # Rough but stable estimate; good enough for chunk sizing.
    return max(1, int(len(text.split()) * 1.35))


@dataclass
class Chunk:
    heading_path: str
    page: int | None
    content: str
    token_count: int

    @property
    def embed_text(self) -> str:
        return f"{self.heading_path}\n\n{self.content}"


def chunk_sections(sections: list[Section], target_tokens: int = 350, overlap_blocks: int = 1) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section in sections:
        buf: list[str] = []
        tokens = 0
        for block in section.blocks:
            t = count_tokens(block)
            if buf and tokens + t > target_tokens:
                content = "\n\n".join(buf)
                chunks.append(Chunk(section.heading_path, section.page, content, count_tokens(content)))
                buf = buf[-overlap_blocks:] if overlap_blocks and count_tokens(buf[-1]) < target_tokens // 2 else []
                tokens = sum(count_tokens(b) for b in buf)
            buf.append(block)
            tokens += t
        if buf:
            content = "\n\n".join(buf)
            chunks.append(Chunk(section.heading_path, section.page, content, count_tokens(content)))
    return chunks
