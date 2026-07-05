"""Command-line entry point for the audio-drama pipeline.

Typical flow:

    audiodrama script book.txt --out script.json
    audiodrama cast script.json --out voices.yaml     # edit voices.yaml, then
    audiodrama render script.json voices.yaml --out output/

or, to run everything with default voice casting:

    audiodrama generate book.txt --out output/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import script_gen
from .ingest import load_book_text, split_into_chapters
from .models import Script
from .renderer import render_script
from .tts_client import SeedAudioClient
from .voice_casting import auto_cast, load_voice_map, save_voice_map


def cmd_script(args: argparse.Namespace) -> None:
    text = load_book_text(args.input)
    raw_chapters = split_into_chapters(text)
    print(f"Detected {len(raw_chapters)} chapter(s).", file=sys.stderr)
    title = args.title or Path(args.input).stem
    script = script_gen.generate_script(title, raw_chapters)
    Path(args.out).write_text(json.dumps(script.to_dict(), indent=2), encoding="utf-8")
    print(f"Wrote script with {len(script.characters)} character(s) to {args.out}")


def cmd_cast(args: argparse.Namespace) -> None:
    script = Script.from_dict(json.loads(Path(args.script).read_text(encoding="utf-8")))
    existing = load_voice_map(args.existing) if args.existing else {}
    voices = auto_cast(script.characters, existing=existing)
    save_voice_map(voices, args.out)
    print(f"Wrote casting sheet for {len(voices)} character(s) to {args.out}")
    print("Edit it to point characters at real BytePlus speaker IDs or reference audio before rendering.")


def cmd_render(args: argparse.Namespace) -> None:
    script = Script.from_dict(json.loads(Path(args.script).read_text(encoding="utf-8")))
    voices = load_voice_map(args.voices)
    client = SeedAudioClient()
    manifest = render_script(script, voices, args.out, client=client)
    print(f"Rendered {len(manifest['chapters'])} chapter(s) to {args.out}")
    if "total_duration_s" in manifest:
        print(f"Total runtime: {manifest['total_duration_s'] / 60:.1f} minutes")


def cmd_generate(args: argparse.Namespace) -> None:
    text = load_book_text(args.input)
    raw_chapters = split_into_chapters(text)
    print(f"Detected {len(raw_chapters)} chapter(s).", file=sys.stderr)
    title = args.title or Path(args.input).stem
    script = script_gen.generate_script(title, raw_chapters)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    script_path = out_dir / "script.json"
    script_path.write_text(json.dumps(script.to_dict(), indent=2), encoding="utf-8")

    voices = auto_cast(script.characters)
    voices_path = out_dir / "voices.yaml"
    save_voice_map(voices, voices_path)

    client = SeedAudioClient()
    manifest = render_script(script, voices, out_dir, client=client)
    print(f"Rendered {len(manifest['chapters'])} chapter(s) to {out_dir}")
    if "total_duration_s" in manifest:
        print(f"Total runtime: {manifest['total_duration_s'] / 60:.1f} minutes")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="audiodrama", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_script = sub.add_parser("script", help="Turn a book into a structured drama script (JSON)")
    p_script.add_argument("input", help="Path to a .txt or .epub book")
    p_script.add_argument("--out", default="script.json")
    p_script.add_argument("--title", default=None)
    p_script.set_defaults(func=cmd_script)

    p_cast = sub.add_parser("cast", help="Generate/update a character voice-casting sheet (YAML)")
    p_cast.add_argument("script", help="Path to script.json")
    p_cast.add_argument("--out", default="voices.yaml")
    p_cast.add_argument("--existing", default=None, help="Existing voices.yaml to merge with")
    p_cast.set_defaults(func=cmd_cast)

    p_render = sub.add_parser("render", help="Render a cast script into chapter audio files")
    p_render.add_argument("script", help="Path to script.json")
    p_render.add_argument("voices", help="Path to voices.yaml")
    p_render.add_argument("--out", default="output")
    p_render.set_defaults(func=cmd_render)

    p_generate = sub.add_parser("generate", help="Run script + cast + render end-to-end")
    p_generate.add_argument("input", help="Path to a .txt or .epub book")
    p_generate.add_argument("--out", default="output")
    p_generate.add_argument("--title", default=None)
    p_generate.set_defaults(func=cmd_generate)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
