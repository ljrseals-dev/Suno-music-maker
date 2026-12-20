"""Fail-closed checkpoint verification and tensor-only loading helpers."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

MSD_MUSICNN_SHA256 = "17f79e34e075c2b9b94d394b5f1d82819db28e8887a7e2a6d0618e33540d81db"


def sha256_file(path: str | Path) -> str:
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("checkpoint must be a regular, non-symlink file")
    digest = hashlib.sha256()
    with target.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_msd_musicnn_checkpoint(path: str | Path, expected_sha256: str = MSD_MUSICNN_SHA256) -> dict[str, Any]:
    actual = sha256_file(path)
    return {
        "path": str(Path(path)),
        "expected_sha256": expected_sha256.lower(),
        "actual_sha256": actual,
        "verified": actual.lower() == expected_sha256.lower(),
    }


def load_tensor_state_dict(path: str | Path, *, expected_sha256: str = MSD_MUSICNN_SHA256) -> Any:
    """Load only weights-only PyTorch payloads; never fall back to unrestricted pickle."""
    result = verify_msd_musicnn_checkpoint(path, expected_sha256)
    if not result["verified"]:
        raise ValueError("checkpoint SHA-256 mismatch")
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("PyTorch is required to load the checkpoint; install it explicitly") from exc
    try:
        payload = torch.load(str(path), map_location="cpu", weights_only=True)
    except TypeError as exc:
        raise RuntimeError("installed PyTorch lacks weights_only loading; refusing unsafe pickle fallback") from exc
    if not isinstance(payload, dict) or not payload:
        raise ValueError("checkpoint payload must be a non-empty state-dict mapping")
    if any(not isinstance(key, str) or not isinstance(value, torch.Tensor) for key, value in payload.items()):
        raise ValueError("checkpoint contains non-tensor or invalid state-dict entries")
    return payload


def load_into_model(model: Any, path: str | Path, *, expected_sha256: str = MSD_MUSICNN_SHA256) -> Any:
    state = load_tensor_state_dict(path, expected_sha256=expected_sha256)
    return model.load_state_dict(state, strict=True)
