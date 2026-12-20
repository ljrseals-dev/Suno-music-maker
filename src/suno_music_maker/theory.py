"""Small, deterministic music-theory utilities with explicit limits."""
from __future__ import annotations
import re

_NOTE = re.compile(r"^([A-Ga-g])([#b]?)(-?\d+)?$")
_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_MAJOR = (0, 2, 4, 5, 7, 9, 11)
_NATURAL_MINOR = (0, 2, 3, 5, 7, 8, 10)

def note_to_midi(note: str) -> int:
    match = _NOTE.fullmatch(note.strip())
    if not match:
        raise ValueError(f"invalid note: {note}")
    letter, accidental, octave_text = match.groups()
    pitch = {"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}[letter.upper()]
    pitch += 1 if accidental == "#" else -1 if accidental == "b" else 0
    octave = int(octave_text) if octave_text is not None else 4
    return (octave + 1) * 12 + pitch

def midi_to_note(midi: int) -> str:
    if not isinstance(midi, int) or not 0 <= midi <= 127:
        raise ValueError("MIDI note must be an integer from 0 through 127")
    return f"{_NAMES[midi % 12]}{midi // 12 - 1}"

def transpose_note(note: str, semitones: int) -> str:
    if not isinstance(semitones, int):
        raise TypeError("semitones must be an integer")
    return midi_to_note(note_to_midi(note) + semitones)

def scale_notes(root: str, mode: str = "major", octave: int = 4) -> tuple[str, ...]:
    root_midi = note_to_midi(f"{root}{octave}" if not re.search(r"-?\d+$", root) else root)
    intervals = {"major": _MAJOR, "natural_minor": _NATURAL_MINOR}.get(mode)
    if intervals is None:
        raise ValueError("supported modes: major, natural_minor")
    return tuple(midi_to_note(root_midi + interval) for interval in intervals)

def triad(root: str, quality: str = "major", octave: int = 4) -> tuple[str, ...]:
    root_midi = note_to_midi(f"{root}{octave}" if not re.search(r"-?\d+$", root) else root)
    intervals = {"major":(0,4,7),"minor":(0,3,7),"diminished":(0,3,6),"augmented":(0,4,8)}.get(quality)
    if intervals is None:
        raise ValueError("quality must be major, minor, diminished or augmented")
    return tuple(midi_to_note(root_midi + interval) for interval in intervals)
