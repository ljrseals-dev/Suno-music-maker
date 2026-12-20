"""Read and verify local model manifests without loading model code or weights."""
from __future__ import annotations
import json
from pathlib import Path
import re
from typing import Any
from .checkpoint import sha256_file

MAX_MANIFEST_BYTES = 256 * 1024
MAX_MODEL_BYTES = 8 * 1024 * 1024 * 1024
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")

def load_registry(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("model registry must be a regular, non-symlink file")
    if target.stat().st_size > MAX_MANIFEST_BYTES:
        raise ValueError("model registry exceeds size limit")
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != "suno-music-maker.model-registry.v1":
        raise ValueError("unsupported model registry schema")
    models = data.get("models")
    if not isinstance(models, list):
        raise ValueError("registry models must be an array")
    seen = set()
    for item in models:
        if not isinstance(item, dict) or not isinstance(item.get("model_id"), str):
            raise ValueError("each model entry requires model_id")
        if item["model_id"] in seen:
            raise ValueError("duplicate model_id: " + item["model_id"])
        seen.add(item["model_id"])
        digest = item.get("expected_sha256")
        if digest is not None and not SHA256_RE.fullmatch(digest):
            raise ValueError("invalid expected_sha256 for " + item["model_id"])
    return data

def verify_model_file(registry: dict[str, Any], model_id: str, path: str | Path) -> dict[str, Any]:
    entry = next((m for m in registry["models"] if m["model_id"] == model_id), None)
    if entry is None:
        raise KeyError("unknown model_id: " + model_id)
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("model must be a regular, non-symlink file")
    size = target.stat().st_size
    if size > MAX_MODEL_BYTES:
        raise ValueError("model exceeds configured 8 GiB safety limit")
    expected = entry.get("expected_sha256")
    actual = sha256_file(target)
    matches = bool(expected) and actual.lower() == expected.lower()
    return {
        "model_id": model_id, "path": str(target), "size_bytes": size,
        "expected_sha256": expected, "actual_sha256": actual, "verified": matches,
        "load_performed": False,
        "readiness": "discovered" if not expected else ("hash_verified_only" if matches else "hash_mismatch"),
        "note": "Hash verification does not establish license, architecture compatibility, safe loading, or inference correctness.",
    }
