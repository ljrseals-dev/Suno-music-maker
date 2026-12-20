"""Adapters from the bounded MIDI corpus reader to learned C12 models."""
from __future__ import annotations
from typing import Any

from .intelligence import DurationModel, RhythmModel, RhythmToken


def train_rhythm_model(records: list[dict[str, Any]], *, order: int = 3,
                       alpha: float = 0.1, grid_ticks: int = 120,
                       bar_ticks: int = 3840, style: str = "general") -> RhythmModel:
    model = RhythmModel(order=order, alpha=alpha, grid_ticks=grid_ticks,
                        bar_ticks=bar_ticks, style=style)
    tokenizer = model.tokenizer
    sequences = []
    for record in records:
        for sequence in record.get("sequences", []):
            onsets = sequence.get("onsets", [])
            durations = sequence.get("durations", [])
            tokens = []
            for onset, duration in zip(onsets, durations):
                if (isinstance(onset, bool) or not isinstance(onset, int) or
                    isinstance(duration, bool) or not isinstance(duration, int) or duration <= 0):
                    continue
                onset_unit = int(round((onset % bar_ticks) / grid_ticks))
                duration_unit = max(1, int(round(duration / grid_ticks)))
                if onset_unit < tokenizer.units_per_bar:
                    tokens.append(RhythmToken(onset_unit, min(duration_unit, tokenizer.units_per_bar-onset_unit)))
            if tokens:
                sequences.append(tuple(tokens))
    return model.train(sequences)


def train_duration_model(records: list[dict[str, Any]], *, grid_ticks: int = 120,
                         alpha: float = 1.0) -> DurationModel:
    return DurationModel(grid_ticks=grid_ticks, alpha=alpha).train(records)
