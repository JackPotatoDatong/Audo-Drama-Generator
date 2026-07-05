"""Client for the BytePlus Seed Audio 1.0 `tts/create` endpoint.

Docs: https://docs.byteplus.com/en/docs/byteplusvoice/seedaudio-01
"""
from __future__ import annotations

import base64
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

import requests

from . import config


class SeedAudioError(RuntimeError):
    def __init__(self, message: str, code: Optional[int] = None, status_code: Optional[int] = None):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


@dataclass
class VoiceConfig:
    """Voice/reference configuration for one character.

    Exactly one of `speaker`, `audio_url`, or `audio_data` should be set
    (matching the API's requirement). Leave all three unset to fall back to
    the client's default speaker.
    """

    speaker: Optional[str] = None
    audio_url: Optional[str] = None
    audio_data: Optional[str] = None  # base64-encoded audio
    speech_rate: int = 0
    loudness_rate: int = 0
    pitch_rate: int = 0

    def __post_init__(self):
        set_fields = [f for f in (self.speaker, self.audio_url, self.audio_data) if f]
        if len(set_fields) > 1:
            raise ValueError("VoiceConfig: provide at most one of speaker, audio_url, audio_data")


@dataclass
class SynthesisResult:
    audio_bytes: bytes
    format: str
    duration: float
    original_duration: float
    request_id: str


class SeedAudioClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        model: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout: float = 60.0,
        max_retries: int = 5,
        retry_backoff: float = 2.0,
    ):
        self.api_key = api_key or config.BYTEPLUS_API_KEY
        if not self.api_key:
            raise ValueError(
                "No BytePlus API key configured. Set BYTEPLUS_API_KEY in the environment "
                "or pass api_key= explicitly."
            )
        self.endpoint = endpoint or config.BYTEPLUS_TTS_ENDPOINT
        self.model = model or config.SEED_AUDIO_MODEL
        self.session = session or requests.Session()
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff

    def synthesize(
        self,
        text_prompt: str,
        voice: Optional[VoiceConfig] = None,
        audio_format: str = "wav",
        sample_rate: Optional[int] = None,
        watermark: bool = False,
        request_id: Optional[str] = None,
    ) -> SynthesisResult:
        if len(text_prompt) > config.MAX_TEXT_PROMPT_CHARS:
            raise ValueError(
                f"text_prompt is {len(text_prompt)} chars, exceeds the API's "
                f"{config.MAX_TEXT_PROMPT_CHARS}-char limit. Chunk it first (see chunking.py)."
            )

        voice = voice or VoiceConfig()
        body: dict = {
            "model": self.model,
            "text_prompt": text_prompt,
            "audio_config": {"format": audio_format},
        }
        if sample_rate:
            body["audio_config"]["sample_rate"] = sample_rate
        if voice.speech_rate:
            body["audio_config"]["speech_rate"] = voice.speech_rate
        if voice.loudness_rate:
            body["audio_config"]["loudness_rate"] = voice.loudness_rate
        if voice.pitch_rate:
            body["audio_config"]["pitch_rate"] = voice.pitch_rate

        if voice.speaker:
            body["speaker"] = voice.speaker
        elif voice.audio_url:
            body["audio_url"] = voice.audio_url
        elif voice.audio_data:
            body["audio_data"] = voice.audio_data

        if watermark:
            body["watermark"] = {"aigc_watermark": True}

        req_id = request_id or str(uuid.uuid4())
        headers = {
            "X-Api-Key": self.api_key,
            "X-Api-Request-Id": req_id,
            "Content-Type": "application/json",
        }

        response_json = self._post_with_retries(headers, body)

        code = response_json.get("code")
        if code not in (0, None, 200):
            raise SeedAudioError(
                f"Seed Audio API returned an error: {response_json.get('message')}", code=code
            )

        audio_b64 = response_json.get("audio")
        if audio_b64:
            audio_bytes = base64.b64decode(audio_b64)
        else:
            url = response_json.get("url")
            if not url:
                raise SeedAudioError("Response contained neither 'audio' nor 'url'")
            audio_bytes = self._download(url)

        return SynthesisResult(
            audio_bytes=audio_bytes,
            format=audio_format,
            duration=float(response_json.get("duration", 0.0)),
            original_duration=float(response_json.get("original_duration", 0.0)),
            request_id=req_id,
        )

    def _post_with_retries(self, headers: dict, body: dict) -> dict:
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries):
            try:
                resp = self.session.post(
                    self.endpoint, json=body, headers=headers, timeout=self.timeout
                )
            except requests.RequestException as e:
                last_exc = e
                self._sleep_backoff(attempt)
                continue

            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (429, 500, 502, 503, 504):
                last_exc = SeedAudioError(
                    f"HTTP {resp.status_code} from Seed Audio API: {resp.text[:500]}",
                    status_code=resp.status_code,
                )
                self._sleep_backoff(attempt)
                continue
            raise SeedAudioError(
                f"HTTP {resp.status_code} from Seed Audio API: {resp.text[:500]}",
                status_code=resp.status_code,
            )
        raise last_exc or SeedAudioError("Seed Audio API request failed after retries")

    def _sleep_backoff(self, attempt: int) -> None:
        time.sleep(self.retry_backoff * (2 ** attempt))

    def _download(self, url: str) -> bytes:
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        return resp.content
