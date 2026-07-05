import base64

import pytest

from audiodrama.tts_client import SeedAudioClient, SeedAudioError, VoiceConfig

ENDPOINT = "https://voice.ap-southeast-1.bytepluses.com/api/v3/tts/create"


def make_client():
    return SeedAudioClient(api_key="test-key", endpoint=ENDPOINT, max_retries=2, retry_backoff=0.001)


def test_voice_config_rejects_multiple_sources():
    with pytest.raises(ValueError):
        VoiceConfig(speaker="foo", audio_url="http://example.com/a.wav")


def test_synthesize_decodes_inline_audio(requests_mock):
    audio_bytes = b"RIFF....WAVEfmt "
    requests_mock.post(
        ENDPOINT,
        json={
            "code": 0,
            "message": "ok",
            "audio": base64.b64encode(audio_bytes).decode(),
            "duration": 1.5,
            "original_duration": 1.5,
        },
    )
    client = make_client()
    result = client.synthesize("Hello world", voice=VoiceConfig(speaker="narrator-1"))
    assert result.audio_bytes == audio_bytes
    assert result.duration == 1.5

    sent_body = requests_mock.last_request.json()
    assert sent_body["speaker"] == "narrator-1"
    assert sent_body["text_prompt"] == "Hello world"
    assert sent_body["model"] == "seed-audio-1.0"
    assert requests_mock.last_request.headers["X-Api-Key"] == "test-key"


def test_synthesize_downloads_from_url_when_no_inline_audio(requests_mock):
    audio_bytes = b"some-audio-bytes"
    requests_mock.post(ENDPOINT, json={"code": 0, "url": "https://cdn.example.com/clip.wav"})
    requests_mock.get("https://cdn.example.com/clip.wav", content=audio_bytes)

    client = make_client()
    result = client.synthesize("Hello", voice=VoiceConfig(speaker="narrator-1"))
    assert result.audio_bytes == audio_bytes


def test_synthesize_raises_on_error_code(requests_mock):
    requests_mock.post(ENDPOINT, json={"code": 400, "message": "bad request"})
    client = make_client()
    with pytest.raises(SeedAudioError):
        client.synthesize("Hello", voice=VoiceConfig(speaker="narrator-1"))


def test_synthesize_rejects_text_prompt_over_limit():
    client = make_client()
    with pytest.raises(ValueError):
        client.synthesize("x" * 3001, voice=VoiceConfig(speaker="narrator-1"))


def test_synthesize_retries_on_5xx_then_succeeds(requests_mock):
    audio_bytes = b"abc"
    requests_mock.post(
        ENDPOINT,
        [
            {"status_code": 503, "text": "unavailable"},
            {"json": {"code": 0, "audio": base64.b64encode(audio_bytes).decode()}},
        ],
    )
    client = make_client()
    result = client.synthesize("Hello", voice=VoiceConfig(speaker="narrator-1"))
    assert result.audio_bytes == audio_bytes


def test_image_and_audio_reference_are_independent_fields(requests_mock):
    """image_data isn't modeled on VoiceConfig; ensure a plain speaker call never sends it."""
    requests_mock.post(ENDPOINT, json={"code": 0, "audio": base64.b64encode(b"x").decode()})
    client = make_client()
    client.synthesize("Hello", voice=VoiceConfig(speaker="narrator-1"))
    body = requests_mock.last_request.json()
    assert "image_data" not in body
    assert "audio_url" not in body
    assert "audio_data" not in body
