"""Environment-driven configuration for the pipeline."""
from __future__ import annotations

import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

BYTEPLUS_API_KEY = os.environ.get("BYTEPLUS_API_KEY", "")
BYTEPLUS_TTS_ENDPOINT = os.environ.get(
    "BYTEPLUS_TTS_ENDPOINT", "https://voice.ap-southeast-1.bytepluses.com/api/v3/tts/create"
)
SEED_AUDIO_MODEL = os.environ.get("SEED_AUDIO_MODEL", "seed-audio-1.0")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")

# Hard API limits (per BytePlus Seed Audio 1.0 docs).
MAX_TEXT_PROMPT_CHARS = 3000
MAX_OUTPUT_SECONDS = 120

# Conservative default chunk size so a single request's audio output stays
# comfortably under the 120s cap even for slow reference voices. Override via
# env if you know your voices speak faster/slower than ~12 chars/sec.
DEFAULT_CHARS_PER_CHUNK = int(os.environ.get("AUDIODRAMA_CHARS_PER_CHUNK", "900"))
