from audiodrama.ingest import split_into_chapters


def test_split_by_chapter_headings():
    text = """Chapter 1: Beginnings

Some text here about the beginning.

Chapter 2: Middles

Some text here about the middle.
"""
    chapters = split_into_chapters(text)
    assert len(chapters) == 2
    assert chapters[0].title.startswith("Chapter 1")
    assert "beginning" in chapters[0].text
    assert chapters[1].title.startswith("Chapter 2")
    assert "middle" in chapters[1].text


def test_split_falls_back_to_paragraphs_when_no_headings():
    paragraphs = "\n\n".join(f"Paragraph {i} " + ("word " * 50) for i in range(10))
    chapters = split_into_chapters(paragraphs, max_chars_per_chapter=300)
    assert len(chapters) > 1
    assert all(c.text for c in chapters)


def test_split_single_chapter_when_short_and_no_headings():
    text = "Just a short piece of text with no chapter markers at all."
    chapters = split_into_chapters(text)
    assert len(chapters) == 1
    assert chapters[0].text == text
