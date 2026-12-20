"""Deterministic, context-aware global key and mode modulation.

This module plans explicit tonal transitions against the C13 shared context.
It is deliberately pure with respect to global state: callers supply the
context and receive a reproducible plan; applying the plan updates that same
context through its versioned modulation API.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import random
from typing import Any

from .c13 import C13CompositionContext
from .core import MODES, PITCH_NAMES, parse_key, scale_pitches

_STRATEGIES = (
    "pivot_chord", "dominant_preparation", "relative", "parallel",
    "modal_mixture", "chromatic", "controlled_abrupt",
)


@dataclass(frozen=True)
class ModulationEvent:
    event_id: str
    previous_key: str
    previous_mode: str
    destination_key: str
    destination_mode: str
    strategy: str
    pivot_chord: dict[str, Any] | None
    preparation_chord: dict[str, Any] | None
    resolution_chord: dict[str, Any]
    bar_position: int
    phrase_position: int
    decision_seed: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _stable_seed(context: C13CompositionContext, requested_seed: int | None) -> int:
    if requested_seed is not None:
        if isinstance(requested_seed, bool) or not isinstance(requested_seed, int):
            raise ValueError("decision_seed must be an integer")
        return requested_seed & 0x7FFFFFFF
    raw = f"{context.seed}:{context.current_tick}:{context.key}:{context.mode}".encode()
    return int.from_bytes(hashlib.sha256(raw).digest()[:4], "big")


def _triad(root: int, quality: str) -> dict[str, Any]:
    intervals = {"maj": (0, 4, 7), "min": (0, 3, 7), "dim": (0, 3, 6), "7": (0, 4, 7, 10)}
    return {"root_pc": root % 12, "quality": quality,
            "pitch_classes": [(root + step) % 12 for step in intervals[quality]]}


class ModulationEngine:
    """Plan and apply reproducible, phrase-aware tonal transitions."""

    def __init__(self, *, minimum_bar: int = 4, phrase_bars: int = 4) -> None:
        if isinstance(minimum_bar, bool) or not isinstance(minimum_bar, int) or minimum_bar < 0:
            raise ValueError("minimum_bar must be a non-negative integer")
        if isinstance(phrase_bars, bool) or not isinstance(phrase_bars, int) or phrase_bars < 1:
            raise ValueError("phrase_bars must be a positive integer")
        self.minimum_bar = minimum_bar
        self.phrase_bars = phrase_bars

    @staticmethod
    def _candidate_strategies(source_key: str, source_mode: str,
                              target_key: str, target_mode: str) -> list[str]:
        source_pc, target_pc = parse_key(source_key), parse_key(target_key)
        result = []
        if source_pc == target_pc and source_mode != target_mode:
            result.extend(("parallel", "modal_mixture"))
        if source_pc != target_pc:
            if target_pc in ((source_pc + 9) % 12, (source_pc + 3) % 12):
                result.append("relative")
            if len(set(scale_pitches(source_pc, source_mode)) &
                   set(scale_pitches(target_pc, target_mode))) >= 3:
                result.append("pivot_chord")
            result.extend(("dominant_preparation", "chromatic", "controlled_abrupt"))
        return result or ["controlled_abrupt"]

    def plan(self, context: C13CompositionContext, *, destination_key: str,
             destination_mode: str, phrase_position: int = 0,
             desired_tension: float = 0.5, decision_seed: int | None = None) -> ModulationEvent:
        if not isinstance(context, C13CompositionContext):
            raise TypeError("context must be the authoritative C13CompositionContext")
        target_pc = parse_key(destination_key)
        if destination_mode not in MODES:
            raise ValueError("unsupported destination mode")
        if isinstance(phrase_position, bool) or not isinstance(phrase_position, int) or phrase_position < 0:
            raise ValueError("phrase_position must be a non-negative integer")
        if isinstance(desired_tension, bool) or not isinstance(desired_tension, (int, float)) or not 0 <= desired_tension <= 1:
            raise ValueError("desired_tension must be in [0, 1]")
        if context.current_bar < self.minimum_bar:
            raise ValueError("modulation requested before minimum composition bar")
        seed = _stable_seed(context, decision_seed)
        rng = random.Random(seed)
        candidates = self._candidate_strategies(context.key, context.mode,
                                                PITCH_NAMES[target_pc], destination_mode)
        # Higher tension favors chromatic or direct transitions; phrase boundaries
        # favor pivot/relative motion. Sorting makes tie-breaking reproducible.
        if phrase_position % self.phrase_bars == self.phrase_bars - 1:
            preferred = [s for s in candidates if s in ("pivot_chord", "relative", "parallel")]
        elif desired_tension >= 0.7:
            preferred = [s for s in candidates if s in ("chromatic", "dominant_preparation", "controlled_abrupt")]
        else:
            preferred = [s for s in candidates if s in ("pivot_chord", "relative", "dominant_preparation")]
        pool = sorted(preferred or candidates)
        strategy = pool[rng.randrange(len(pool))]
        source_pc = parse_key(context.key)
        pivot = None
        preparation = None
        if strategy == "pivot_chord":
            common = sorted(set(scale_pitches(source_pc, context.mode)) &
                            set(scale_pitches(target_pc, destination_mode)))
            root = common[0] if common else source_pc
            pivot = _triad(root, "min" if (root - source_pc) % 12 in (2, 5, 9) else "maj")
        if strategy == "dominant_preparation":
            preparation = _triad((target_pc + 7) % 12, "7")
        resolution = _triad(target_pc, "min" if destination_mode in
                            ("natural_minor", "harmonic_minor", "melodic_minor", "dorian", "phrygian") else "maj")
        identity = {
            "from": [context.key, context.mode], "to": [PITCH_NAMES[target_pc], destination_mode],
            "strategy": strategy, "tick": context.current_tick, "seed": seed,
        }
        event_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
        return ModulationEvent(
            event_id, context.key, context.mode, PITCH_NAMES[target_pc],
            destination_mode, strategy, pivot, preparation, resolution,
            context.current_bar, phrase_position, seed,
        )

    def apply(self, context: C13CompositionContext, event: ModulationEvent) -> None:
        if (event.previous_key, event.previous_mode) != (context.key, context.mode):
            raise ValueError("stale modulation plan: source tonal center no longer matches context")
        chords = [chord for chord in
                  (event.pivot_chord, event.preparation_chord, event.resolution_chord)
                  if chord is not None]
        context_method = {
            "pivot_chord": "pivot",
            "dominant_preparation": "dominant",
            "relative": "relative",
            "parallel": "parallel",
            "modal_mixture": "modal",
            "chromatic": "tonicization",
            "controlled_abrupt": "direct",
        }[event.strategy]
        context.modulate(
            tick=context.current_tick, key=event.destination_key,
            mode=event.destination_mode, method=context_method,
            transition_chords=chords,
        )
        context.modulation_history[-1]["event_id"] = event.event_id
        context.modulation_history[-1]["phrase_position"] = event.phrase_position
        context.modulation_history[-1]["decision_seed"] = event.decision_seed
