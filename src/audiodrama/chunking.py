"""Split arbitrary text into chunks that fit within a single Seed Audio
1.0 request: text_prompt is capped at 3000 characters, and the API caps
generated audio at 120 seconds. Speech rate varies by voice, so callers pick
a conservative characters-per-chunk budget (see config.DEFAULT_CHARS_PER_CHUNK)
well under the hard 3000-char ceiling.
"""
from __future__ import annotations

import re

from . import config

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+")


def split_sentences(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]


def chunk_text(
    text: str,
    max_chars: int = config.DEFAULT_CHARS_PER_CHUNK,
    hard_limit: int = config.MAX_TEXT_PROMPT_CHARS,
) -> list[str]:
    """Greedily pack sentences into chunks no longer than max_chars.

    A single sentence longer than max_chars is hard-split on word boundaries
    rather than dropped, and nothing ever exceeds hard_limit.
    """
    if max_chars > hard_limit:
        max_chars = hard_limit

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    def flush():
        nonlocal current, current_len
        if current:
            chunks.append(" ".join(current))
            current, current_len = [], 0

    for sentence in split_sentences(text):
        if len(sentence) > max_chars:
            flush()
            chunks.extend(_hard_split(sentence, max_chars))
            continue
        added_len = len(sentence) + (1 if current else 0)
        if current_len + added_len > max_chars:
            flush()
        current.append(sentence)
        current_len += len(sentence) + (1 if len(current) > 1 else 0)
    flush()
    return chunks


def _hard_split(text: str, max_chars: int) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for word in words:
        added_len = len(word) + (1 if current else 0)
        if current_len + added_len > max_chars and current:
            chunks.append(" ".join(current))
            current, current_len = [], 0
        current.append(word)
        current_len += len(word) + (1 if len(current) > 1 else 0)
    if current:
        chunks.append(" ".join(current))
    return chunks
