"""Transparent, deliberately approximate lyric diagnostics."""
from __future__ import annotations
import re

_VOWEL_GROUPS = re.compile(r"[aeiouy]+", re.IGNORECASE)

def estimate_syllables(word: str) -> int:
    """Heuristic estimate only; dialect, stress and sung elision are not modeled."""
    cleaned = re.sub(r"[^a-z]", "", word.lower())
    if not cleaned:
        return 0
    groups = len(_VOWEL_GROUPS.findall(cleaned))
    if cleaned.endswith("e") and not cleaned.endswith(("le", "ye")) and groups > 1:
        groups -= 1
    return max(1, groups)

def rhyme_key(word: str, tail_chars: int = 3) -> str:
    if tail_chars < 1:
        raise ValueError("tail_chars must be positive")
    cleaned = re.sub(r"[^a-z]", "", word.lower())
    return cleaned[-tail_chars:] if cleaned else ""

def analyze_lyrics(text: str) -> dict:
    lines = text.splitlines()
    line_reports = []
    for number, line in enumerate(lines, 1):
        words = re.findall(r"[A-Za-z']+", line)
        syllables = sum(estimate_syllables(word) for word in words)
        line_reports.append({"line": number, "words": len(words), "estimated_syllables": syllables})
    return {
        "line_count": len(lines),
        "word_count": sum(item["words"] for item in line_reports),
        "estimated_syllables": sum(item["estimated_syllables"] for item in line_reports),
        "confidence": "low",
        "limitations": "Heuristic spelling-based estimate; not phonetic scansion or dialect-aware.",
        "lines": line_reports,
    }
