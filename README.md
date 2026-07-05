# Audo Drama Generator

Turn an entire book or long text into a full-cast audio drama using
[BytePlus Seed Audio 1.0](https://docs.byteplus.com/en/docs/byteplusvoice/seedaudio-01).

Given a `.txt` or `.epub` file, the pipeline:

1. **Splits** the book into chapters.
2. **Scripts** each chapter with an LLM (Claude) into narration, per-character
   dialogue lines (with an emotion tag), and light SFX/ambience cues.
3. **Casts** a voice per character (a BytePlus speaker ID, or a cloned voice
   from a reference clip).
4. **Renders** every line through Seed Audio 1.0, chunking text to stay under
   the API's per-request limits.
5. **Assembles** the rendered clips into per-chapter and full-book audio
   files, with a manifest of scene/line timing.

## Why chunking matters

Seed Audio 1.0 is a non-streaming, per-request API with two hard limits:

- `text_prompt` is capped at **3000 characters** per request.
- Generated audio is capped at **120 seconds** per request.

A novel-length chapter blows past both, so this project never sends raw
chapter text to the API directly. Instead, `chunking.py` splits each line's
text on sentence boundaries into pieces sized well under those limits
(configurable via `AUDIODRAMA_CHARS_PER_CHUNK`, default 900 characters -
conservative enough that even a slow reference voice stays under 120s), and
the renderer stitches the resulting clips back together with natural pauses.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[epub,dev]"
cp .env.example .env   # fill in BYTEPLUS_API_KEY and ANTHROPIC_API_KEY
```

- `BYTEPLUS_API_KEY`: from the [BytePlus console](https://console.byteplus.com/voice/new/setting/apikeys?projectName=default).
  Seed Audio 1.0 currently requires early-access whitelist approval - see the
  application form linked from the API docs.
- `ANTHROPIC_API_KEY`: used only for the scripting step (book text -> structured
  scenes/lines/characters). Any Claude model works; defaults to `claude-sonnet-5`.

MP3 export is optional and best-effort: if `ffmpeg` is on `PATH`, chapter and
full-book files are also converted to `.mp3`. Otherwise everything is written
as `.wav`, which needs no external binary.

## Usage

Run the whole pipeline with default voice casting:

```bash
audiodrama generate examples/sample_book.txt --out output/
```

Or run it step by step, editing the casting sheet in between:

```bash
audiodrama script examples/sample_book.txt --out script.json
audiodrama cast script.json --out voices.yaml
# edit voices.yaml: point each character at a real speaker ID or reference clip
audiodrama render script.json voices.yaml --out output/
```

Output layout:

```
output/
  chapters/01_Chapter_1.wav   (or .mp3, if ffmpeg is available)
  chapters/02_Chapter_2.wav
  full_book.wav
  manifest.json               # chapter/scene/line offsets and durations
  script.json                 # only written by `generate`
  voices.yaml                 # only written by `generate`
```

## Voice casting

See `examples/voices.example.yaml`. Each character resolves to exactly one of
`speaker` (a TTS2.0 speaker ID or cloned-voice ID), `audio_url`, or
`audio_data` (base64), plus optional `speech_rate` / `loudness_rate` /
`pitch_rate` tuning. `audiodrama cast` auto-assigns characters missing from
the sheet to a small default speaker pool (`voice_casting.py`) so rendering
never blocks on manual casting - replace those placeholder IDs with real
speakers before a real render.

## Project layout

```
src/audiodrama/
  ingest.py        book (.txt/.epub) -> raw chapters
  script_gen.py     raw chapter text -> structured Script (via Claude)
  models.py         Script / Chapter / Scene / Line dataclasses
  voice_casting.py   character -> VoiceConfig casting sheet
  chunking.py        text -> API-safe chunks (3000 char / ~120s limits)
  tts_client.py      Seed Audio 1.0 HTTP client
  assembly.py        WAV concatenation/silence (stdlib `wave`, no ffmpeg needed)
  renderer.py        orchestrates chunking + TTS + assembly -> chapter/book files
  cli.py             `audiodrama script|cast|render|generate`
```

## Limitations / next steps

- Reference-image voice generation (`image_data`/`image_url`) and the
  multi-clip `@AudioN` reference-audio mode aren't wired into the CLI yet;
  `tts_client.VoiceConfig` only covers `speaker` / `audio_url` / `audio_data`.
  Add fields there if you want to experiment with those modes.
- No rate-limit-aware concurrency yet - rendering is sequential. If BytePlus
  publishes rate limits for your account tier, a thread pool in
  `renderer.py` would be the place to add bounded parallelism.
- Chapter detection is heading-based first (`Chapter N`, `Part N`) with a
  paragraph-count fallback; very irregularly formatted books may need a
  `--chapter-regex` escape hatch if the defaults misfire.
