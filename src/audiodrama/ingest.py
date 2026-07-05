"""Load a book (.txt or .epub) and split it into chapters of raw text."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

CHAPTER_HEADING_RE = re.compile(
    r"^\s*(chapter|part|book)\s+([0-9ivxlcdm]+|[a-z]+)\b.*$",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass
class RawChapter:
    title: str
    text: str


def _split_by_headings(text: str) -> list[RawChapter]:
    matches = list(CHAPTER_HEADING_RE.finditer(text))
    if not matches:
        return []
    chapters = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        title = m.group(0).strip()
        body = text[m.end():end].strip()
        if body:
            chapters.append(RawChapter(title=title, text=body))
    return chapters


def load_txt(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


def load_epub(path: str | Path) -> str:
    try:
        import ebooklib
        from ebooklib import epub
        from bs4 import BeautifulSoup
    except ImportError as e:
        raise RuntimeError(
            "Reading .epub files requires the 'ebooklib' and 'beautifulsoup4' packages. "
            "Install them with: pip install ebooklib beautifulsoup4"
        ) from e

    book = epub.read_epub(str(path))
    parts = []
    for item in book.get_items():
        if item.get_type() == ebooklib.ITEM_DOCUMENT:
            soup = BeautifulSoup(item.get_content(), "html.parser")
            text = soup.get_text(separator="\n").strip()
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def load_book_text(path: str | Path) -> str:
    p = Path(path)
    if p.suffix.lower() == ".epub":
        return load_epub(p)
    return load_txt(p)


def split_into_chapters(text: str, max_chars_per_chapter: int = 12000) -> list[RawChapter]:
    """Split raw book text into chapters.

    Tries to detect "Chapter N" / "Part N" headings first. If none are found,
    falls back to splitting on blank-line paragraph boundaries into roughly
    even-sized chunks so downstream LLM calls stay within a reasonable size.
    """
    text = text.strip()
    chapters = _split_by_headings(text)
    if chapters:
        return chapters

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chapters = []
    buf: list[str] = []
    buf_len = 0
    idx = 1
    for para in paragraphs:
        if buf and buf_len + len(para) > max_chars_per_chapter:
            chapters.append(RawChapter(title=f"Chapter {idx}", text="\n\n".join(buf)))
            idx += 1
            buf, buf_len = [], 0
        buf.append(para)
        buf_len += len(para)
    if buf:
        chapters.append(RawChapter(title=f"Chapter {idx}", text="\n\n".join(buf)))
    return chapters
