"""Deterministic, provider-neutral prompt compilation."""
from __future__ import annotations

import hashlib
import json
from .models import ProjectSpec, PromptBundle


def canonical_project_json(project: ProjectSpec) -> str:
    return json.dumps(project.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def compile_prompt(project: ProjectSpec) -> PromptBundle:
    """Compile explicit project facts; never infer unsupported provider controls."""
    style_parts = [
        project.genre.strip(),
        project.mood.strip(),
        f"{project.bpm} BPM",
        f"Key: {project.key.strip()}",
        f"Meter: {project.time_signature}",
        f"Vocal: {project.vocal.strip()}",
    ]
    if project.instruments:
        style_parts.append("Instrumentation: " + ", ".join(x.strip() for x in project.instruments))
    if project.concept.strip():
        style_parts.append("Concept: " + project.concept.strip())
    digest = hashlib.sha256(canonical_project_json(project).encode("utf-8")).hexdigest()
    return PromptBundle(
        style="; ".join(style_parts),
        lyrics=project.lyrics,
        exclude=", ".join(x.strip() for x in project.exclude),
        project_sha256=digest,
    )
