"""Metadata-only inspection for uncompressed PCM WAV files."""
from __future__ import annotations

import hashlib
import wave
from pathlib import Path


def inspect_wav(path: str | Path) -> dict[str, int | str]:
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("audio path must be a regular, non-symlink file")
    digest = hashlib.sha256()
    with target.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    try:
        with wave.open(str(target), "rb") as wav:
            if wav.getcomptype() != "NONE":
                raise ValueError("only uncompressed PCM WAV is supported")
            channels = wav.getnchannels()
            rate = wav.getframerate()
            frames = wav.getnframes()
            width = wav.getsampwidth()
            if channels < 1 or rate < 1 or frames < 1 or width not in (1, 2, 3, 4):
                raise ValueError("invalid or unsupported WAV metadata")
            return {
                "format": "wav-pcm",
                "channels": channels,
                "sample_rate": rate,
                "frames": frames,
                "sample_width_bytes": width,
                "duration_seconds": round(frames / rate, 6),
                "sha256": digest.hexdigest(),
            }
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"invalid WAV file: {exc}") from exc
