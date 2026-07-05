"""Load/save a character-to-voice casting sheet (YAML)."""
from __future__ import annotations

from pathlib import Path

import yaml

from .tts_client import VoiceConfig

# Round-robin default pool used for characters that show up in the script
# but have no explicit entry in the casting sheet. Replace these with real
# TTS2.0 speaker IDs from https://console.byteplus.com before rendering.
DEFAULT_SPEAKER_POOL = [
    "en_male_narrator",
    "en_female_narrator",
    "en_male_bright",
    "en_female_bright",
    "en_male_deep",
    "en_female_warm",
]


def load_voice_map(path: str | Path) -> dict[str, VoiceConfig]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    voices: dict[str, VoiceConfig] = {}
    for character, cfg in data.items():
        cfg = cfg or {}
        voices[character] = VoiceConfig(
            speaker=cfg.get("speaker"),
            audio_url=cfg.get("audio_url"),
            audio_data=cfg.get("audio_data"),
            speech_rate=cfg.get("speech_rate", 0),
            loudness_rate=cfg.get("loudness_rate", 0),
            pitch_rate=cfg.get("pitch_rate", 0),
        )
    return voices


def save_voice_map(voices: dict[str, VoiceConfig], path: str | Path) -> None:
    data = {}
    for character, voice in voices.items():
        entry = {}
        if voice.speaker:
            entry["speaker"] = voice.speaker
        if voice.audio_url:
            entry["audio_url"] = voice.audio_url
        if voice.audio_data:
            entry["audio_data"] = voice.audio_data
        if voice.speech_rate:
            entry["speech_rate"] = voice.speech_rate
        if voice.loudness_rate:
            entry["loudness_rate"] = voice.loudness_rate
        if voice.pitch_rate:
            entry["pitch_rate"] = voice.pitch_rate
        data[character] = entry
    Path(path).write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def auto_cast(
    characters: list[str],
    existing: dict[str, VoiceConfig] | None = None,
    pool: list[str] | None = None,
) -> dict[str, VoiceConfig]:
    """Assign a default speaker to every character not already cast."""
    existing = dict(existing or {})
    pool = pool or DEFAULT_SPEAKER_POOL
    pool_idx = 0
    for character in characters:
        if character in existing:
            continue
        speaker = pool[pool_idx % len(pool)]
        pool_idx += 1
        existing[character] = VoiceConfig(speaker=speaker)
    return existing


def voice_for(character: str, voices: dict[str, VoiceConfig]) -> VoiceConfig:
    if character in voices:
        return voices[character]
    return voices.get("Narrator", VoiceConfig(speaker=DEFAULT_SPEAKER_POOL[0]))
