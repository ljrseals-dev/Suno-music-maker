"""Bounded JSON project persistence with atomic replacement."""
from __future__ import annotations
import json, os, tempfile
from pathlib import Path
from .models import ProjectSpec

MAX_PROJECT_BYTES = 2 * 1024 * 1024

def save_project(project: ProjectSpec, path: str | Path) -> Path:
    target = Path(path)
    if target.is_symlink():
        raise ValueError("refusing to replace a symlink")
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(project.to_dict(), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if len(payload) > MAX_PROJECT_BYTES:
        raise ValueError("project exceeds maximum file size")
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        os.replace(temp_name, target)
        try:
            dir_fd = os.open(target.parent, os.O_RDONLY)
            try: os.fsync(dir_fd)
            finally: os.close(dir_fd)
        except OSError:
            pass
    except Exception:
        try: os.unlink(temp_name)
        except FileNotFoundError: pass
        raise
    return target

def load_project(path: str | Path) -> ProjectSpec:
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("project path must be a regular, non-symlink file")
    if target.stat().st_size > MAX_PROJECT_BYTES:
        raise ValueError("project exceeds maximum file size")
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid project JSON: {exc}") from exc
    return ProjectSpec.from_dict(data)
