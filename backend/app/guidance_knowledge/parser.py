"""Document parser and semantic chunker for guidance knowledge base.

Spec �29.2:
  - Target chunk size: 300�800 tokens
  - Semantic boundary: paragraph / heading split preferred
  - Overlap: 50 tokens between consecutive chunks
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Chunk:
    content: str
    char_start: int
    char_end: int


# Rough token estimator: 1 token � 4 chars (English)
AVG_CHARS_PER_TOKEN = 4
MIN_TOKENS = 100
MAX_TOKENS = 800
TARGET_TOKENS = 500
OVERLAP_TOKENS = 50


class DocumentParser:
    """Parses text documents and splits them into semantic chunks."""

    def parse(self, path: Path) -> list[Chunk]:
        suffix = path.suffix.lower()
        if suffix in {".md", ".txt", ".rst"}:
            text = path.read_text(encoding="utf-8", errors="replace")
            return self.chunk_text(text)
        elif suffix == ".pdf":
            return self._parse_pdf(path)
        elif suffix in {".html", ".htm"}:
            return self._parse_html(path)
        else:
            # Treat as plain text
            return self.chunk_text(path.read_text(encoding="utf-8", errors="replace"))

    def _parse_pdf(self, path: Path) -> list[Chunk]:
        try:
            import pypdf  # type: ignore

            reader = pypdf.PdfReader(str(path))
            text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
            return self.chunk_text(text)
        except ImportError as exc:
            raise RuntimeError("pypdf not installed. Run: pip install pypdf") from exc

    def _parse_html(self, path: Path) -> list[Chunk]:
        try:
            from bs4 import BeautifulSoup  # type: ignore

            html = path.read_text(encoding="utf-8", errors="replace")
            soup = BeautifulSoup(html, "html.parser")
            # Remove scripts, styles
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            text = soup.get_text(separator="\n")
            return self.chunk_text(text)
        except ImportError as exc:
            raise RuntimeError(
                "beautifulsoup4 not installed. Run: pip install beautifulsoup4"
            ) from exc

    def chunk_text(self, text: str) -> list[Chunk]:
        """Split text into chunks of TARGET_TOKENS with OVERLAP_TOKENS overlap."""
        # Normalise whitespace
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if not text:
            return []

        # Split on paragraph boundaries first
        paragraphs = re.split(r"\n\n+", text)
        chunks: list[Chunk] = []
        current = ""
        current_start = 0
        offset = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                offset += 2
                continue

            combined = (current + "\n\n" + para).strip() if current else para
            combined_tokens = len(combined) // AVG_CHARS_PER_TOKEN

            if combined_tokens > MAX_TOKENS and current:
                # Flush current chunk
                chunks.append(
                    Chunk(
                        content=current.strip(),
                        char_start=current_start,
                        char_end=current_start + len(current),
                    )
                )
                # Start new chunk with overlap
                overlap_text = self._extract_tail(current, OVERLAP_TOKENS)
                current = overlap_text + "\n\n" + para if overlap_text else para
                current_start = offset
            else:
                current = combined
                if not chunks:
                    current_start = offset
            offset += len(para) + 2

        if current.strip():
            # Check if last chunk is long enough
            if len(current.strip()) // AVG_CHARS_PER_TOKEN >= MIN_TOKENS:
                chunks.append(
                    Chunk(
                        content=current.strip(),
                        char_start=current_start,
                        char_end=current_start + len(current),
                    )
                )
            elif chunks:
                # Merge into previous chunk
                chunks[-1] = Chunk(
                    content=(chunks[-1].content + "\n\n" + current.strip()),
                    char_start=chunks[-1].char_start,
                    char_end=current_start + len(current),
                )
            else:
                chunks.append(Chunk(content=current.strip(), char_start=0, char_end=len(current)))

        return chunks

    @staticmethod
    def _extract_tail(text: str, tokens: int) -> str:
        """Extract the last `tokens` approximate tokens from text."""
        chars = tokens * AVG_CHARS_PER_TOKEN
        if len(text) <= chars:
            return text
        # Find paragraph boundary near the tail
        tail = text[-chars:]
        boundary = tail.find("\n\n")
        if boundary > 0:
            return tail[boundary:].strip()
        return tail.strip()
