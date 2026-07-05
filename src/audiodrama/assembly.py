"""Stitch WAV clips into per-chapter and full-book audio files.

Uses only the stdlib `wave` module (no ffmpeg/pydub dependency) so it works
anywhere Python runs. This requires every clip to share the same sample
width, channel count, and frame rate - the renderer enforces that by
requesting the same `audio_config` on every Seed Audio call.
"""
from __future__ import annotations

import io
import shutil
import subprocess
import wave
from pathlib import Path


class IncompatibleAudioError(RuntimeError):
    pass


def _read_wav(data: bytes) -> tuple[tuple, bytes]:
    with wave.open(io.BytesIO(data), "rb") as wf:
        params = wf.getparams()
        frames = wf.readframes(wf.getnframes())
    return params, frames


def silence_frames(duration_s: float, params) -> bytes:
    n_frames = int(duration_s * params.framerate)
    return b"\x00" * (n_frames * params.sampwidth * params.nchannels)


def concatenate_wavs(clips: list[bytes], pause_s: float = 0.3) -> bytes:
    """Concatenate WAV byte-strings with a fixed pause between each."""
    if not clips:
        raise ValueError("no clips to concatenate")

    base_params = None
    all_frames = []
    for i, clip in enumerate(clips):
        params, frames = _read_wav(clip)
        if base_params is None:
            base_params = params
        elif (params.nchannels, params.sampwidth, params.framerate) != (
            base_params.nchannels,
            base_params.sampwidth,
            base_params.framerate,
        ):
            raise IncompatibleAudioError(
                f"clip {i} has format {(params.nchannels, params.sampwidth, params.framerate)}, "
                f"expected {(base_params.nchannels, base_params.sampwidth, base_params.framerate)}. "
                "Ensure every Seed Audio call uses the same audio_config."
            )
        if i > 0 and pause_s > 0:
            all_frames.append(silence_frames(pause_s, base_params))
        all_frames.append(frames)

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(base_params.nchannels)
        wf.setsampwidth(base_params.sampwidth)
        wf.setframerate(base_params.framerate)
        wf.writeframes(b"".join(all_frames))
    return out.getvalue()


def wav_duration_seconds(data: bytes) -> float:
    params, frames = _read_wav(data)
    n_frames = len(frames) // (params.sampwidth * params.nchannels)
    return n_frames / params.framerate


def write_wav(data: bytes, path: str | Path) -> None:
    Path(path).write_bytes(data)


def try_convert_to_mp3(wav_path: str | Path, mp3_path: str | Path) -> bool:
    """Best-effort mp3 conversion if ffmpeg is installed. Returns True on success."""
    if shutil.which("ffmpeg") is None:
        return False
    result = subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path), str(mp3_path)],
        capture_output=True,
    )
    return result.returncode == 0
