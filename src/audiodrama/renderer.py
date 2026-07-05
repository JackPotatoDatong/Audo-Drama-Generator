"""Render a Script into per-chapter and full-book audio via Seed Audio 1.0."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from . import assembly, config
from .chunking import chunk_text
from .models import LineType, Script
from .tts_client import SeedAudioClient, VoiceConfig
from .voice_casting import voice_for

SAMPLE_RATE = 24000
AUDIO_FORMAT = "wav"
PAUSE_BETWEEN_LINES_S = 0.35
PAUSE_BETWEEN_SCENES_S = 0.9


def _slug(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_") or "untitled"


def render_script(
    script: Script,
    voices: dict[str, VoiceConfig],
    out_dir: str | Path,
    client: Optional[SeedAudioClient] = None,
    max_chars_per_chunk: int = config.DEFAULT_CHARS_PER_CHUNK,
) -> dict:
    """Render every line, assemble per-chapter files and a full-book file.

    Returns the manifest dict that's also written to `<out_dir>/manifest.json`.
    """
    client = client or SeedAudioClient()
    out_dir = Path(out_dir)
    chapters_dir = out_dir / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)

    manifest = {"title": script.title, "chapters": []}
    full_book_clips: list[bytes] = []

    for chapter in script.chapters:
        chapter_clips: list[bytes] = []
        chapter_manifest = {"id": chapter.id, "title": chapter.title, "scenes": [], "offset_s": 0.0}
        cumulative_s = 0.0

        for scene_i, scene in enumerate(chapter.scenes):
            scene_manifest = {"id": scene.id, "setting": scene.setting, "lines": [], "offset_s": cumulative_s}

            for line in scene.lines:
                if line.type == LineType.SFX:
                    text_prompt = line.description or line.text
                    voice = VoiceConfig()
                else:
                    text_prompt = line.text
                    voice = voice_for(line.voice_key, voices)

                if not text_prompt or not text_prompt.strip():
                    continue

                for chunk in chunk_text(text_prompt, max_chars=max_chars_per_chunk):
                    result = client.synthesize(
                        chunk,
                        voice=voice,
                        audio_format=AUDIO_FORMAT,
                        sample_rate=SAMPLE_RATE,
                    )
                    chapter_clips.append(result.audio_bytes)
                    full_book_clips.append(result.audio_bytes)
                    duration = assembly.wav_duration_seconds(result.audio_bytes)
                    scene_manifest["lines"].append(
                        {
                            "type": line.type.value,
                            "character": line.character,
                            "emotion": line.emotion,
                            "text": chunk,
                            "offset_s": round(cumulative_s, 2),
                            "duration_s": round(duration, 2),
                        }
                    )
                    cumulative_s += duration + PAUSE_BETWEEN_LINES_S

            chapter_manifest["scenes"].append(scene_manifest)
            cumulative_s += PAUSE_BETWEEN_SCENES_S - PAUSE_BETWEEN_LINES_S

        if not chapter_clips:
            continue

        chapter_audio = assembly.concatenate_wavs(chapter_clips, pause_s=PAUSE_BETWEEN_LINES_S)
        chapter_manifest["duration_s"] = round(assembly.wav_duration_seconds(chapter_audio), 2)

        wav_path = chapters_dir / f"{chapter.id:02d}_{_slug(chapter.title)}.wav"
        assembly.write_wav(chapter_audio, wav_path)
        mp3_path = wav_path.with_suffix(".mp3")
        if assembly.try_convert_to_mp3(wav_path, mp3_path):
            chapter_manifest["file"] = str(mp3_path.relative_to(out_dir))
        else:
            chapter_manifest["file"] = str(wav_path.relative_to(out_dir))

        manifest["chapters"].append(chapter_manifest)

    if full_book_clips:
        full_audio = assembly.concatenate_wavs(full_book_clips, pause_s=PAUSE_BETWEEN_LINES_S)
        full_wav_path = out_dir / "full_book.wav"
        assembly.write_wav(full_audio, full_wav_path)
        full_mp3_path = full_wav_path.with_suffix(".mp3")
        if assembly.try_convert_to_mp3(full_wav_path, full_mp3_path):
            manifest["full_book_file"] = full_mp3_path.name
        else:
            manifest["full_book_file"] = full_wav_path.name
        manifest["total_duration_s"] = round(assembly.wav_duration_seconds(full_audio), 2)

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
