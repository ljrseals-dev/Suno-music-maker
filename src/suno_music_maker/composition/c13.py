"""C13 shared composition context and deterministic global event scheduler.

This module establishes the versioned coordination boundary for the C13
integration. It is intentionally standard-library-only and JSON-serializable.
It does not claim to train models or to replace the C12 ContinuousComposer.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
from typing import Any, Iterable

from .core import MODES, parse_key

C13_CONTEXT_SCHEMA = "smm.c13.composition-context.v1"
C13_GROOVE_SCHEMA = "smm.c13.groove.v1"
_MAX_EVENTS = 1_000_000
_MAX_HISTORY = 256
_INSTRUMENTS = {
    "piano": (0, 21, 108),
    "electric_piano": (4, 21, 108),
    "bass": (33, 28, 60),
    "drums": (0, 35, 81),
    "guitar": (27, 40, 96),
    "lead": (81, 48, 96),
    "pads": (89, 36, 96),
    "percussion": (0, 35, 81),
}


def _bounded_int(value: Any, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in [{low}, {high}]")
    return value


def _probability(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{name} must be finite and in [0, 1]")
    return result


@dataclass(frozen=True)
class GroovePattern:
    """Shared bar-relative groove; instruments interpret its accents separately."""

    name: str
    grid_ticks: int
    bar_ticks: int
    onsets: tuple[int, ...]
    accent: tuple[float, ...]
    swing: float = 0.0
    syncopation: float = 0.0
    microtiming_ticks: int = 0
    schema: str = C13_GROOVE_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != C13_GROOVE_SCHEMA or not self.name:
            raise ValueError("invalid groove schema or name")
        _bounded_int(self.grid_ticks, "grid_ticks", 1, 3840)
        _bounded_int(self.bar_ticks, "bar_ticks", self.grid_ticks, 15360)
        _bounded_int(self.microtiming_ticks, "microtiming_ticks", 0, self.grid_ticks // 2)
        if not self.onsets or len(self.onsets) != len(self.accent) or len(self.onsets) > 512:
            raise ValueError("groove requires matching bounded onset and accent arrays")
        if tuple(sorted(set(self.onsets))) != self.onsets:
            raise ValueError("groove onsets must be unique and sorted")
        if any(isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < self.bar_ticks
               for x in self.onsets):
            raise ValueError("groove onset outside bar")
        for value in self.accent:
            _probability(value, "groove accent")
        _probability(self.swing, "swing")
        _probability(self.syncopation, "syncopation")

    @property
    def fingerprint(self) -> str:
        raw = json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(raw).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GroovePattern":
        if not isinstance(data, dict):
            raise ValueError("groove must be an object")
        values = dict(data)
        values["onsets"] = tuple(values.get("onsets", ()))
        values["accent"] = tuple(values.get("accent", ()))
        return cls(**values)


@dataclass(frozen=True)
class InstrumentModelBinding:
    """A trained model binding; fingerprints identify artifacts, not training quality."""

    instrument: str
    rhythm_sha256: str | None = None
    duration_sha256: str | None = None
    velocity_sha256: str | None = None
    vocabulary_sha256: str | None = None

    def __post_init__(self) -> None:
        if self.instrument not in _INSTRUMENTS:
            raise ValueError(f"unsupported instrument model: {self.instrument}")
        for name in ("rhythm_sha256", "duration_sha256", "velocity_sha256", "vocabulary_sha256"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or len(value) != 64
                                      or any(c not in "0123456789abcdef" for c in value)):
                raise ValueError(f"{name} must be a lowercase SHA-256 digest or null")

    @property
    def trained_capabilities(self) -> tuple[str, ...]:
        return tuple(name for name in ("rhythm", "duration", "velocity", "vocabulary")
                     if getattr(self, name + "_sha256") is not None)


@dataclass
class C13CompositionContext:
    """Single authoritative musical state shared by every instrument generator."""

    seed: int
    tempo: int
    key: str
    mode: str
    ticks_per_bar: int
    current_tick: int = 0
    current_bar: int = 0
    current_section: str = "intro"
    section_energy: float = 0.25
    section_density: float = 0.25
    groove: GroovePattern | None = None
    current_chord: dict[str, Any] = field(default_factory=dict)
    modulation_history: list[dict[str, Any]] = field(default_factory=list)
    motif_history: list[dict[str, Any]] = field(default_factory=list)
    instrument_bindings: dict[str, InstrumentModelBinding] = field(default_factory=dict)
    schema: str = C13_CONTEXT_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != C13_CONTEXT_SCHEMA:
            raise ValueError("unsupported C13 context schema")
        _bounded_int(self.seed, "seed", 0, 2**63 - 1)
        _bounded_int(self.tempo, "tempo", 20, 300)
        _bounded_int(self.ticks_per_bar, "ticks_per_bar", 1, 15360)
        _bounded_int(self.current_tick, "current_tick", 0, 2**53)
        _bounded_int(self.current_bar, "current_bar", 0, 2**53)
        parse_key(self.key)
        if self.mode not in MODES:
            raise ValueError("unsupported mode")
        if not isinstance(self.current_section, str) or not self.current_section:
            raise ValueError("current_section is required")
        _probability(self.section_energy, "section_energy")
        _probability(self.section_density, "section_density")
        if self.groove is not None and self.groove.bar_ticks != self.ticks_per_bar:
            raise ValueError("groove bar length must match composition context")
        if len(self.modulation_history) > _MAX_HISTORY or len(self.motif_history) > _MAX_HISTORY:
            raise ValueError("composition history exceeds bounded capacity")
        for key, binding in self.instrument_bindings.items():
            if key != binding.instrument:
                raise ValueError("instrument binding key mismatch")

    def modulate(self, *, tick: int, key: str, mode: str, method: str,
                 transition_chords: Iterable[dict[str, Any]]) -> None:
        """Apply a global key/mode change; all generators observe it on next read."""
        _bounded_int(tick, "modulation tick", self.current_tick, 2**53)
        parse_key(key)
        if mode not in MODES:
            raise ValueError("unsupported target mode")
        if method not in {"direct", "pivot", "dominant", "relative", "parallel", "modal", "tonicization"}:
            raise ValueError("unsupported modulation method")
        chords = [dict(item) for item in transition_chords]
        if len(chords) > 16:
            raise ValueError("modulation transition exceeds 16 chords")
        record = {
            "tick": tick, "from_key": self.key, "from_mode": self.mode,
            "to_key": key, "to_mode": mode, "method": method,
            "transition_chords": chords,
        }
        self.modulation_history.append(record)
        self.modulation_history = self.modulation_history[-_MAX_HISTORY:]
        self.key, self.mode = key, mode

    def record_motif(self, event: dict[str, Any]) -> None:
        if not isinstance(event, dict) or not isinstance(event.get("motif_id"), str):
            raise ValueError("motif history events require motif_id")
        self.motif_history.append(dict(event))
        self.motif_history = self.motif_history[-_MAX_HISTORY:]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        return data

    def canonical_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False)

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(self.canonical_json().encode()).hexdigest()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "C13CompositionContext":
        if not isinstance(data, dict) or data.get("schema") != C13_CONTEXT_SCHEMA:
            raise ValueError("invalid C13 composition context")
        values = dict(data)
        groove = values.get("groove")
        values["groove"] = GroovePattern.from_dict(groove) if groove is not None else None
        bindings = values.get("instrument_bindings", {})
        if not isinstance(bindings, dict) or len(bindings) > len(_INSTRUMENTS):
            raise ValueError("invalid instrument bindings")
        values["instrument_bindings"] = {
            name: InstrumentModelBinding(**binding) for name, binding in bindings.items()
        }
        return cls(**values)


@dataclass(frozen=True)
class ScheduledEvent:
    tick: int
    priority: int
    track_id: str
    event_id: str
    kind: str
    payload: dict[str, Any]

    def __post_init__(self) -> None:
        _bounded_int(self.tick, "event tick", 0, 2**53)
        _bounded_int(self.priority, "event priority", 0, 255)
        for name in ("track_id", "event_id", "kind"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise ValueError(f"scheduled event {name} is required")
        if not isinstance(self.payload, dict):
            raise ValueError("scheduled event payload must be an object")
        json.dumps(self.payload, sort_keys=True, allow_nan=False)


class GlobalEventScheduler:
    """Stable, bounded, deterministic timeline shared by all instrument tracks."""

    def __init__(self, max_events: int = _MAX_EVENTS) -> None:
        self.max_events = _bounded_int(max_events, "max_events", 1, _MAX_EVENTS)
        self._events: list[ScheduledEvent] = []
        self._ids: set[str] = set()

    def add(self, event: ScheduledEvent) -> None:
        if len(self._events) >= self.max_events:
            raise ValueError("global event scheduler capacity exceeded")
        if event.event_id in self._ids:
            raise ValueError("duplicate global event_id")
        self._ids.add(event.event_id)
        self._events.append(event)

    def extend(self, events: Iterable[ScheduledEvent]) -> None:
        pending = list(events)
        if len(pending) > self.max_events - len(self._events):
            raise ValueError("global event scheduler capacity exceeded")
        ids = [item.event_id for item in pending]
        if len(set(ids)) != len(ids) or any(item in self._ids for item in ids):
            raise ValueError("duplicate global event_id")
        for item in pending:
            self.add(item)

    def cancel(self, event_id: str) -> bool:
        """Remove one pending event; return False when its ID is not present."""
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("event_id is required")
        for index, event in enumerate(self._events):
            if event.event_id == event_id:
                del self._events[index]
                self._ids.remove(event_id)
                return True
        return False

    def replace(self, event_id: str, event: ScheduledEvent) -> None:
        """Replace an event without changing its stable identity or queue size."""
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("event_id is required")
        if not isinstance(event, ScheduledEvent):
            raise ValueError("replacement must be a ScheduledEvent")
        if event.event_id != event_id:
            raise ValueError("replacement must preserve the original event_id")
        for index, current in enumerate(self._events):
            if current.event_id == event_id:
                self._events[index] = event
                return
        raise KeyError(f"unknown scheduled event_id: {event_id}")

    def ordered(self) -> tuple[ScheduledEvent, ...]:
        return tuple(sorted(self._events, key=lambda item: (
            item.tick, item.priority, item.track_id, item.event_id
        )))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "smm.c13.global-event-scheduler.v1",
            "max_events": self.max_events,
            "events": [asdict(item) for item in self.ordered()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GlobalEventScheduler":
        """Restore a bounded scheduler from its explicit versioned JSON schema."""
        if not isinstance(data, dict):
            raise ValueError("scheduler state must be an object")
        if set(data) != {"schema", "max_events", "events"}:
            raise ValueError("scheduler state has missing or unknown fields")
        if data["schema"] != "smm.c13.global-event-scheduler.v1":
            raise ValueError("unsupported scheduler schema")
        events = data["events"]
        if not isinstance(events, list):
            raise ValueError("scheduler events must be an array")
        scheduler = cls(max_events=data["max_events"])
        if len(events) > scheduler.max_events:
            raise ValueError("scheduler event count exceeds capacity")
        try:
            scheduler.extend(ScheduledEvent(**item) for item in events)
        except (TypeError, KeyError) as exc:
            raise ValueError(f"invalid scheduled event record: {exc}") from exc
        return scheduler
