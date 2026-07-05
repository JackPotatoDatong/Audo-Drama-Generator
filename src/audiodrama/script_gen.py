"""Turn raw chapter text into a structured drama Script using an LLM.

The model is asked to split narration from dialogue, attribute dialogue
lines to characters, tag emotion, and insert light SFX/ambience cues -
everything the rendering stage needs to pick a voice and tone per line.
"""
from __future__ import annotations

import json
import re

from . import config
from .ingest import RawChapter
from .models import Chapter, Line, LineType, Scene, Script

SYSTEM_PROMPT = """You are a script editor preparing a novel for full-cast audio \
drama production. Given a chapter of prose, split it into scenes and lines \
that a text-to-speech pipeline can voice.

Rules:
- Narration (descriptive prose, not spoken by a character) becomes lines with
  type "narration" and character "Narrator".
- Every line of spoken dialogue becomes its own line with type "dialogue",
  the speaking character's name in "character", and a one- or two-word
  "emotion" tag (e.g. "angry", "whispering", "amused", "neutral").
- Use a consistent name per character across the whole chapter (resolve
  pronouns/epithets to the character's proper name where obvious).
- Optionally insert a small number of type "sfx" lines for clearly implied
  sound effects or ambience (e.g. "door slams", "rain on the window").
  Do not overuse these - only when the prose strongly implies a sound.
- Break the chapter into scenes at clear shifts in setting or time. Give each
  scene a short "setting" description (or null if not needed).
- Preserve the prose's actual wording for narration and dialogue text as
  closely as possible; you may lightly trim dialogue tags like 'she said'
  from the spoken text itself since the character/emotion fields already
  capture that.

Respond with ONLY a single JSON object, no prose, no markdown fences, matching
exactly this shape:

{
  "characters": ["Narrator", "Alice", ...],
  "scenes": [
    {
      "id": "1",
      "setting": "a rainy street at night" | null,
      "lines": [
        {"type": "narration", "text": "...", "character": "Narrator"},
        {"type": "dialogue", "text": "...", "character": "Alice", "emotion": "curious"},
        {"type": "sfx", "text": "", "description": "thunder rumbles"}
      ]
    }
  ]
}
"""


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
        raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw)


def generate_chapter_script(chapter: RawChapter, chapter_id: int, client=None) -> Chapter:
    """Call Claude to convert one chapter's raw text into a structured Chapter."""
    try:
        import anthropic
    except ImportError as e:
        raise RuntimeError(
            "Script generation requires the 'anthropic' package. Install it with: "
            "pip install anthropic"
        ) from e

    client = client or anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    message = client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=8192,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Chapter title: {chapter.title}\n\n{chapter.text}"}],
    )
    raw_text = "".join(block.text for block in message.content if getattr(block, "type", None) == "text")
    data = _extract_json(raw_text)

    scenes = []
    for scene_data in data.get("scenes", []):
        lines = []
        for line_data in scene_data.get("lines", []):
            lines.append(
                Line(
                    type=LineType(line_data["type"]),
                    text=line_data.get("text", ""),
                    character=line_data.get("character"),
                    emotion=line_data.get("emotion"),
                    description=line_data.get("description"),
                )
            )
        scenes.append(Scene(id=f"{chapter_id}.{scene_data.get('id', len(scenes) + 1)}",
                             setting=scene_data.get("setting"), lines=lines))

    return Chapter(id=chapter_id, title=chapter.title, scenes=scenes), data.get("characters", [])


def generate_script(title: str, chapters: list[RawChapter], client=None) -> Script:
    all_characters: set[str] = set()
    built_chapters = []
    for i, raw_chapter in enumerate(chapters, start=1):
        chapter, characters = generate_chapter_script(raw_chapter, i, client=client)
        built_chapters.append(chapter)
        all_characters.update(characters)
    return Script(title=title, characters=sorted(all_characters), chapters=built_chapters)
