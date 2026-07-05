"""Data model for a parsed audio-drama script."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class LineType(str, Enum):
    NARRATION = "narration"
    DIALOGUE = "dialogue"
    SFX = "sfx"


@dataclass
class Line:
    type: LineType
    text: str
    character: Optional[str] = None
    emotion: Optional[str] = None
    description: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["type"] = self.type.value
        return d

    @staticmethod
    def from_dict(d: dict) -> "Line":
        return Line(
            type=LineType(d["type"]),
            text=d.get("text", ""),
            character=d.get("character"),
            emotion=d.get("emotion"),
            description=d.get("description"),
        )

    @property
    def voice_key(self) -> str:
        """The character name used to look up a voice for this line."""
        if self.type == LineType.NARRATION:
            return self.character or "Narrator"
        if self.type == LineType.DIALOGUE:
            return self.character or "Narrator"
        return "SFX"


@dataclass
class Scene:
    id: str
    lines: list[Line] = field(default_factory=list)
    setting: Optional[str] = None

    def to_dict(self) -> dict:
        return {"id": self.id, "setting": self.setting, "lines": [l.to_dict() for l in self.lines]}

    @staticmethod
    def from_dict(d: dict) -> "Scene":
        return Scene(
            id=d["id"],
            setting=d.get("setting"),
            lines=[Line.from_dict(l) for l in d.get("lines", [])],
        )


@dataclass
class Chapter:
    id: int
    title: str
    scenes: list[Scene] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "scenes": [s.to_dict() for s in self.scenes]}

    @staticmethod
    def from_dict(d: dict) -> "Chapter":
        return Chapter(
            id=d["id"],
            title=d.get("title", f"Chapter {d['id']}"),
            scenes=[Scene.from_dict(s) for s in d.get("scenes", [])],
        )


@dataclass
class Script:
    title: str
    characters: list[str] = field(default_factory=list)
    chapters: list[Chapter] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "characters": self.characters,
            "chapters": [c.to_dict() for c in self.chapters],
        }

    @staticmethod
    def from_dict(d: dict) -> "Script":
        return Script(
            title=d.get("title", "Untitled"),
            characters=d.get("characters", []),
            chapters=[Chapter.from_dict(c) for c in d.get("chapters", [])],
        )
