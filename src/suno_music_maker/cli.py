"""Command-line entry point for the offline-first core."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from .audio import inspect_wav
from .checkpoint import verify_msd_musicnn_checkpoint
from .compiler import compile_prompt
from .models import ProjectSpec

def main() -> int:
    parser = argparse.ArgumentParser(prog="suno-music-maker")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("compile", help="compile project JSON into Style/Lyrics/Exclude")
    c.add_argument("project_json"); c.add_argument("--output", "-o")
    a = sub.add_parser("inspect-wav", help="inspect PCM WAV metadata locally")
    a.add_argument("audio_file")
    k = sub.add_parser("verify-checkpoint", help="verify documented MSD MusicNN checkpoint hash")
    k.add_argument("checkpoint"); k.add_argument("--sha256")
    args = parser.parse_args()
    if args.command == "compile":
        data = json.loads(Path(args.project_json).read_text(encoding="utf-8"))
        output = json.dumps(compile_prompt(ProjectSpec.from_dict(data)).to_dict(), ensure_ascii=False, indent=2) + "\n"
        if args.output: Path(args.output).write_text(output, encoding="utf-8")
        else: print(output, end="")
        return 0
    if args.command == "inspect-wav":
        print(json.dumps(inspect_wav(args.audio_file), indent=2)); return 0
    if args.command == "verify-checkpoint":
        result = verify_msd_musicnn_checkpoint(args.checkpoint, args.sha256) if args.sha256 else verify_msd_musicnn_checkpoint(args.checkpoint)
        print(json.dumps(result, indent=2)); return 0 if result["verified"] else 2
    return 2

if __name__ == "__main__":
    raise SystemExit(main())
