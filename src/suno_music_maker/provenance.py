"""Privacy-preserving, append-only local provenance records."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_hash(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(encoded)


def append_audit_record(path: str | Path, *, event: str, input_hash: str, output_hash: str,
                        metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    """Append hashes and non-sensitive metadata; never store prompts, lyrics or audio."""
    for name, value in (("event", event), ("input_hash", input_hash), ("output_hash", output_hash)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be non-empty")
    record = {
        "schema": "suno-music-maker.audit.v1",
        "event": event,
        "input_sha256": input_hash,
        "output_sha256": output_hash,
        "metadata": metadata or {},
    }
    encoded = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
    fd = os.open(target, flags, 0o600)
    try:
        with os.fdopen(fd, "a", encoding="utf-8") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        raise
    return record
