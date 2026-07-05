import io
import wave

import pytest

from audiodrama import assembly


def make_wav(seconds: float, framerate: int = 8000) -> bytes:
    n_frames = int(seconds * framerate)
    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(framerate)
        wf.writeframes(b"\x01\x00" * n_frames)
    return out.getvalue()


def test_wav_duration_seconds():
    clip = make_wav(2.0)
    assert assembly.wav_duration_seconds(clip) == pytest.approx(2.0, abs=0.01)


def test_concatenate_wavs_adds_pause_and_preserves_total_duration():
    clip_a = make_wav(1.0)
    clip_b = make_wav(1.5)
    combined = assembly.concatenate_wavs([clip_a, clip_b], pause_s=0.5)
    assert assembly.wav_duration_seconds(combined) == pytest.approx(3.0, abs=0.02)


def test_concatenate_wavs_rejects_mismatched_formats():
    clip_a = make_wav(1.0, framerate=8000)
    clip_b = make_wav(1.0, framerate=16000)
    with pytest.raises(assembly.IncompatibleAudioError):
        assembly.concatenate_wavs([clip_a, clip_b])


def test_concatenate_wavs_requires_at_least_one_clip():
    with pytest.raises(ValueError):
        assembly.concatenate_wavs([])
