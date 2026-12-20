"""Validated song-section planning; this module does not render audio."""
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class Section:
    name: str
    bars: int
    energy: int
    notes: str = ""
    def __post_init__(self):
        if not self.name.strip(): raise ValueError("section name is required")
        if not isinstance(self.bars, int) or self.bars < 1: raise ValueError("bars must be a positive integer")
        if not isinstance(self.energy, int) or not 1 <= self.energy <= 10: raise ValueError("energy must be 1 through 10")

@dataclass(frozen=True)
class Arrangement:
    sections: tuple[Section, ...]
    def __post_init__(self):
        if not self.sections: raise ValueError("arrangement needs at least one section")
        if any(not isinstance(section, Section) for section in self.sections): raise TypeError("sections must contain Section values")
    @property
    def total_bars(self) -> int:
        return sum(section.bars for section in self.sections)
    def to_dict(self) -> dict:
        return {"total_bars": self.total_bars, "sections": [
            {"name": s.name, "bars": s.bars, "energy": s.energy, "notes": s.notes}
            for s in self.sections
        ]}
