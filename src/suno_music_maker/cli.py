"""Command-line entry point for the offline-first core."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from .audio import inspect_wav
from .checkpoint import verify_msd_musicnn_checkpoint
from .compiler import compile_prompt
from .model_registry import load_registry, verify_model_file
from .models import ProjectSpec
from .toolchains import discover_toolchains


def _json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(prog="suno-music-maker")
    sub = parser.add_subparsers(dest="command", required=True)

    c = sub.add_parser("compile", help="compile project JSON into Style/Lyrics/Exclude")
    c.add_argument("project_json")
    c.add_argument("--output", "-o")

    a = sub.add_parser("inspect-wav", help="inspect PCM WAV metadata locally")
    a.add_argument("audio_file")

    k = sub.add_parser("verify-checkpoint", help="verify documented MSD MusicNN checkpoint hash")
    k.add_argument("checkpoint")
    k.add_argument("--sha256")

    d = sub.add_parser("doctor", help="discover local tools and Python capabilities without installing anything")
    d.add_argument("--json", action="store_true", dest="as_json")

    m = sub.add_parser("models", help="inspect local model registry")
    msub = m.add_subparsers(dest="models_command", required=True)
    ml = msub.add_parser("list", help="list model metadata and readiness")
    ml.add_argument("--registry", default="models/registry.json")
    mv = msub.add_parser("verify", help="verify a local model file hash without loading it")
    mv.add_argument("model_id")
    mv.add_argument("model_file")
    mv.add_argument("--registry", default="models/registry.json")

    args = parser.parse_args()
    if args.command == "compile":
        data = json.loads(Path(args.project_json).read_text(encoding="utf-8"))
        output = json.dumps(compile_prompt(ProjectSpec.from_dict(data)).to_dict(),
                            ensure_ascii=False, indent=2) + "\n"
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            print(output, end="")
        return 0
    if args.command == "inspect-wav":
        _json(inspect_wav(args.audio_file))
        return 0
    if args.command == "verify-checkpoint":
        result = (verify_msd_musicnn_checkpoint(args.checkpoint, args.sha256)
                  if args.sha256 else verify_msd_musicnn_checkpoint(args.checkpoint))
        _json(result)
        return 0 if result["verified"] else 2
    if args.command == "doctor":
        report = discover_toolchains()
        _json(report)
        return 0 if report["python"]["supported"] else 2
    if args.command == "models":
        registry = load_registry(args.registry)
        if args.models_command == "list":
            _json({"schema": registry["schema"], "models": [
                {key: value for key, value in item.items()
                 if key not in {"expected_sha256"}}
                for item in registry["models"]
            ]})
            return 0
        if args.models_command == "verify":
            result = verify_model_file(registry, args.model_id, args.model_file)
            _json(result)
            return 0 if result["verified"] else 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
