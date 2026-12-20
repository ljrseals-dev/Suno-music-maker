"""Validated, provider-neutral music project data contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any


@dataclass(frozen=True)
class ProjectSpec:
    title: str
    concept: str
    genre: str
    mood: str
    bpm: int = 100
    key: str = "C"
    time_signature: str = "4/4"
    vocal: str = "instrumental"
    instruments: tuple[str, ...] = field(default_factory=tuple)
    exclude: tuple[str, ...] = field(default_factory=tuple)
    lyrics: str = ""
    seed: int = 0

    def __post_init__(self) -> None:
        for name in ("title", "concept", "genre", "mood", "key", "time_signature", "vocal"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not 40 <= self.bpm <= 240:
            raise ValueError("bpm must be between 40 and 240")
        if not re.fullmatch(r"\d{1,2}/\d{1,2}", self.time_signature):
            raise ValueError("time_signature must look like 4/4 or 6/8")
        if not isinstance(self.seed, int) or self.seed < 0:
            raise ValueError("seed must be a non-negative integer")
        for name in ("instruments", "exclude"):
            value = getattr(self, name)
            if not isinstance(value, tuple) or any(not isinstance(x, str) or not x.strip() for x in value):
                raise ValueError(f"{name} must be a tuple of non-empty strings")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProjectSpec":
        if not isinstance(data, dict):
            raise TypeError("project input must be a JSON object")
        values = dict(data)
        for key in ("instruments", "exclude"):
            if key in values:
                if not isinstance(values[key], (list, tuple)):
                    raise TypeError(f"{key} must be a JSON array")
                values[key] = tuple(values[key])
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["instruments"] = list(self.instruments)
        result["exclude"] = list(self.exclude)
        return result


@dataclass(frozen=True)
class PromptBundle:
    style: str
    lyrics: str
    exclude: str
    project_sha256: str

    def to_dict(self) -> dict[str, str]:
        return {
            "style": self.style,
            "lyrics": self.lyrics,
            "exclude": self.exclude,
            "project_sha256": self.project_sha256,
        }
