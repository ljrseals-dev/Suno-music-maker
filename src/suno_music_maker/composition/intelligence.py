"""Learned rhythm, duration, harmony, voice-leading and motif utilities.

All models are bounded, deterministic, JSON-only data structures. Training
consumes normalized symbolic MIDI records produced by composition.training.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import itertools
import json
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

from .core import CHORDS, MarkovModel, NoteEvent, PITCH_NAMES, TICKS_PER_QUARTER

RHYTHM_SCHEMA = "smm.rhythm-model.v1"
DURATION_SCHEMA = "smm.duration-model.v1"
MAX_MODEL_BYTES = 16 * 1024 * 1024
MAX_VOCABULARY = 100_000
MAX_TRANSITIONS = 1_000_000


def _finite(value: Any, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    result = float(value)
    if not math.isfinite(result) or not low <= result <= high:
        raise ValueError(f"{name} must be finite and in [{low}, {high}]")
    return result


def _safe_model_write(data: dict[str, Any], path: str | Path) -> Path:
    target = Path(path)
    if target.exists() or target.is_symlink():
        raise FileExistsError("refusing to overwrite an existing model")
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_MODEL_BYTES:
        raise ValueError("model exceeds maximum serialized size")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encoded)
    return target


def _safe_model_read(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    if target.is_symlink() or not target.is_file() or target.stat().st_size > MAX_MODEL_BYTES:
        raise ValueError("model must be a bounded regular non-symlink file")
    try:
        value = json.loads(target.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("model must contain valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise ValueError("model root must be an object")
    return value


def model_fingerprint(data: dict[str, Any]) -> str:
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True, order=True)
class RhythmToken:
    onset: int
    duration: int
    velocity_bin: int = 2
    articulation: str = "normal"

    def __post_init__(self) -> None:
        if isinstance(self.onset, bool) or not isinstance(self.onset, int) or self.onset < 0:
            raise ValueError("rhythm onset must be a non-negative integer grid unit")
        if isinstance(self.duration, bool) or not isinstance(self.duration, int) or self.duration < 1:
            raise ValueError("rhythm duration must be a positive integer grid unit")
        if isinstance(self.velocity_bin, bool) or not isinstance(self.velocity_bin, int) or not 0 <= self.velocity_bin <= 4:
            raise ValueError("velocity_bin must be in [0, 4]")
        if self.articulation not in ("staccato", "normal", "legato", "sustain", "grace"):
            raise ValueError("unsupported articulation")

    def encode(self) -> str:
        return f"{self.onset}:{self.duration}:{self.velocity_bin}:{self.articulation}"

    @classmethod
    def decode(cls, value: str) -> "RhythmToken":
        if not isinstance(value, str) or len(value) > 64:
            raise ValueError("invalid rhythm token")
        parts = value.split(":")
        if len(parts) != 4:
            raise ValueError("invalid rhythm token")
        try:
            return cls(int(parts[0]), int(parts[1]), int(parts[2]), parts[3])
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid rhythm token") from exc


class RhythmTokenizer:
    """Convert note events to bar-relative integer-grid symbolic tokens."""

    def __init__(self, ticks_per_quarter: int = TICKS_PER_QUARTER, grid_ticks: int = 120,
                 bar_ticks: int = TICKS_PER_QUARTER * 4) -> None:
        for name, value in (("ticks_per_quarter", ticks_per_quarter), ("grid_ticks", grid_ticks),
                            ("bar_ticks", bar_ticks)):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if bar_ticks % grid_ticks:
            raise ValueError("grid_ticks must divide bar_ticks exactly")
        self.ticks_per_quarter = ticks_per_quarter
        self.grid_ticks = grid_ticks
        self.bar_ticks = bar_ticks
        self.units_per_bar = bar_ticks // grid_ticks

    def tokenize(self, notes: Iterable[NoteEvent], *, bar_start: int = 0) -> tuple[RhythmToken, ...]:
        result = []
        for note in sorted(notes, key=lambda item: (item.start, item.pitch, item.channel)):
            if note.start < bar_start or note.start >= bar_start + self.bar_ticks:
                continue
            relative = note.start - bar_start
            onset = int(round(relative / self.grid_ticks))
            duration = max(1, int(round(note.duration / self.grid_ticks)))
            if onset >= self.units_per_bar:
                continue
            velocity_bin = min(4, max(0, (note.velocity - 1) // 26))
            articulation = "staccato" if duration <= 2 else "legato" if duration >= self.units_per_bar // 2 else "normal"
            result.append(RhythmToken(onset, min(duration, self.units_per_bar), velocity_bin, articulation))
        return tuple(result)

    def fit_to_bar(self, tokens: Sequence[RhythmToken]) -> tuple[RhythmToken, ...]:
        """Clip invalid overflow and deterministically retain non-overflowing onsets."""
        accepted = []
        for token in sorted(tokens, key=lambda item: (item.onset, item.duration, item.velocity_bin)):
            if token.onset >= self.units_per_bar:
                continue
            duration = min(token.duration, self.units_per_bar - token.onset)
            if duration > 0:
                accepted.append(RhythmToken(token.onset, duration, token.velocity_bin, token.articulation))
        return tuple(accepted)


class RhythmModel:
    def __init__(self, order: int = 3, alpha: float = 0.1, *, grid_ticks: int = 120,
                 bar_ticks: int = TICKS_PER_QUARTER * 4, style: str = "general") -> None:
        self.order = order
        self.alpha = _finite(alpha, "alpha", 0.0, 100.0)
        self.tokenizer = RhythmTokenizer(grid_ticks=grid_ticks, bar_ticks=bar_ticks)
        self.style = style
        self.markov = MarkovModel(order=order, alpha=self.alpha)
        self.training_bars = 0

    def train(self, bar_sequences: Iterable[Sequence[RhythmToken]]) -> "RhythmModel":
        sequences = []
        count = 0
        for bar in bar_sequences:
            tokens = tuple(token.encode() for token in self.tokenizer.fit_to_bar(bar))
            if tokens:
                sequences.append(tokens)
                count += 1
        if not sequences:
            raise ValueError("no non-empty rhythm bars available for training")
        self.markov.train(sequences)
        if len(self.markov.vocabulary) > MAX_VOCABULARY:
            raise ValueError("rhythm vocabulary exceeds limit")
        if len(self.markov.counts) > MAX_TRANSITIONS:
            raise ValueError("rhythm transition table exceeds limit")
        self.training_bars = count
        return self

    def generate(self, *, seed: int, context: Sequence[RhythmToken] = (),
                 max_events: int = 64, temperature: float = 1.0) -> tuple[RhythmToken, ...]:
        import random
        if isinstance(max_events, bool) or not isinstance(max_events, int) or not 1 <= max_events <= 4096:
            raise ValueError("max_events must be in [1, 4096]")
        temperature = _finite(temperature, "temperature", 0.05, 8.0)
        rng = random.Random(seed)
        history = [token.encode() for token in context[-self.order:]]
        output = []
        for _ in range(max_events):
            encoded = self.markov.sample(history, rng, temperature=temperature)
            token = RhythmToken.decode(encoded)
            if token.onset >= self.tokenizer.units_per_bar:
                continue
            output.append(token)
            history.append(encoded)
            history = history[-self.order:]
        return self.tokenizer.fit_to_bar(output)

    def to_dict(self) -> dict[str, Any]:
        return {"schema": RHYTHM_SCHEMA, "order": self.order, "alpha": self.alpha,
                "grid_ticks": self.tokenizer.grid_ticks, "bar_ticks": self.tokenizer.bar_ticks,
                "style": self.style, "training_bars": self.training_bars,
                "markov": self.markov.to_dict()}

    def save(self, path: str | Path) -> Path:
        return _safe_model_write(self.to_dict(), path)

    @classmethod
    def load(cls, path: str | Path) -> "RhythmModel":
        data = _safe_model_read(path)
        if data.get("schema") != RHYTHM_SCHEMA:
            raise ValueError("unsupported rhythm model schema")
        model = cls(data["order"], data["alpha"], grid_ticks=data["grid_ticks"],
                    bar_ticks=data["bar_ticks"], style=data["style"])
        model.markov = MarkovModel.from_dict(data["markov"])
        model.training_bars = data["training_bars"]
        if isinstance(model.training_bars, bool) or not isinstance(model.training_bars, int) or model.training_bars < 1:
            raise ValueError("invalid rhythm training count")
        return model

    @property
    def fingerprint(self) -> str:
        return model_fingerprint(self.to_dict())


class DurationModel:
    """Smoothed empirical duration distributions keyed by instrument and context."""

    def __init__(self, *, grid_ticks: int = 120, alpha: float = 1.0) -> None:
        if isinstance(grid_ticks, bool) or not isinstance(grid_ticks, int) or grid_ticks < 1:
            raise ValueError("grid_ticks must be positive")
        self.grid_ticks = grid_ticks
        self.alpha = _finite(alpha, "alpha", 0.0, 1000.0)
        self.counts: dict[str, dict[str, int]] = {}
        self.training_notes = 0

    def train(self, records: Iterable[dict[str, Any]]) -> "DurationModel":
        counts: dict[str, dict[str, int]] = {}
        total = 0
        for record in records:
            for sequence in record.get("sequences", []):
                instrument = str(sequence.get("track") or "unknown")[:64].lower()
                for raw in sequence.get("durations", []):
                    if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
                        continue
                    units = max(1, min(4096, int(round(raw / self.grid_ticks))))
                    key = str(units)
                    row = counts.setdefault(instrument, {})
                    row[key] = row.get(key, 0) + 1
                    total += 1
        if not total:
            raise ValueError("no valid note durations available for training")
        self.counts = counts
        self.training_notes = total
        return self

    def predict(self, *, instrument: str, seed: int, context: str = "default",
                max_units: int = 128, temperature: float = 1.0) -> int:
        import random
        if isinstance(max_units, bool) or not isinstance(max_units, int) or not 1 <= max_units <= 4096:
            raise ValueError("max_units must be in [1, 4096]")
        temperature = _finite(temperature, "temperature", 0.05, 8.0)
        name = str(instrument).lower()[:64]
        row = self.counts.get(name) or self.counts.get("unknown")
        if not row:
            raise ValueError(f"no duration distribution for instrument {name!r}")
        choices = sorted((int(key), count) for key, count in row.items()
                         if 1 <= int(key) <= max_units and count > 0)
        if not choices:
            choices = [(min(max_units, 1), 1)]
        weights = [((count + self.alpha) ** (1.0 / temperature)) for _, count in choices]
        total = math.fsum(weights)
        rng = random.Random(seed)
        draw = rng.random() * total
        for (units, _), weight in zip(choices, weights):
            draw -= weight
            if draw < 0:
                return max(1, min(max_units, units)) * self.grid_ticks
        return max(1, min(max_units, choices[-1][0])) * self.grid_ticks

    def to_dict(self) -> dict[str, Any]:
        return {"schema": DURATION_SCHEMA, "grid_ticks": self.grid_ticks,
                "alpha": self.alpha, "training_notes": self.training_notes,
                "counts": self.counts}

    def save(self, path: str | Path) -> Path:
        return _safe_model_write(self.to_dict(), path)

    @classmethod
    def load(cls, path: str | Path) -> "DurationModel":
        data = _safe_model_read(path)
        if data.get("schema") != DURATION_SCHEMA or not isinstance(data.get("counts"), dict):
            raise ValueError("unsupported duration model schema")
        model = cls(grid_ticks=data["grid_ticks"], alpha=data["alpha"])
        if len(data["counts"]) > 4096:
            raise ValueError("duration instrument vocabulary exceeds limit")
        for instrument, row in data["counts"].items():
            if not isinstance(instrument, str) or len(instrument) > 64 or not isinstance(row, dict) or len(row) > 4096:
                raise ValueError("invalid duration distribution")
            clean = {}
            for units, count in row.items():
                if not str(units).isdigit() or not 1 <= int(units) <= 4096:
                    raise ValueError("invalid duration bin")
                if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 2**31:
                    raise ValueError("invalid duration count")
                clean[str(int(units))] = count
            model.counts[instrument] = clean
        model.training_notes = data["training_notes"]
        if isinstance(model.training_notes, bool) or not isinstance(model.training_notes, int) or model.training_notes < 1:
            raise ValueError("invalid duration training count")
        return model

    @property
    def fingerprint(self) -> str:
        return model_fingerprint(self.to_dict())


def chord_pitch_classes(root_pc: int, quality: str) -> tuple[int, ...]:
    if isinstance(root_pc, bool) or not isinstance(root_pc, int) or not 0 <= root_pc <= 11:
        raise ValueError("root_pc must be in [0, 11]")
    if quality not in CHORDS:
        raise ValueError("unsupported chord quality")
    return tuple((root_pc + interval) % 12 for interval in CHORDS[quality])


def substitute_chord(root_pc: int, quality: str, rule: str) -> tuple[int, str]:
    """Return a context-bounded deterministic substitution candidate."""
    if quality not in CHORDS or not 0 <= root_pc <= 11:
        raise ValueError("invalid source chord")
    rules = {
        "tritone": ((root_pc + 6) % 12, "7"),
        "secondary_dominant": ((root_pc + 7) % 12, "7"),
        "diminished_passing": ((root_pc + 1) % 12, "dim7"),
        "backdoor": ((root_pc + 10) % 12, "7"),
        "relative_minor": ((root_pc + 9) % 12, "min7"),
        "relative_major": ((root_pc + 3) % 12, "maj7"),
        "modal_interchange": (root_pc, "min7" if quality.startswith("maj") else "maj7"),
        "chromatic_approach": ((root_pc + 1) % 12, "maj7"),
    }
    if rule not in rules:
        raise ValueError(f"unsupported substitution rule: {rule}")
    return rules[rule]


def optimize_voice_leading(chords: Sequence[tuple[int, str]], *, low: int = 48,
                           high: int = 84, max_leap: int = 12) -> tuple[tuple[int, ...], ...]:
    """Find a globally smooth sequence of deterministic chord voicings."""
    if not chords:
        return ()
    if not 0 <= low < high <= 127 or not 1 <= max_leap <= 48:
        raise ValueError("invalid voicing register or maximum leap")
    candidates: list[tuple[tuple[int, ...], ...]] = []
    for root, quality in chords:
        pcs = chord_pitch_classes(root, quality)
        options = []
        for size in range(3, min(6, len(pcs)) + 1):
            for subset in itertools.combinations(pcs, size):
                for pitches in itertools.product(*(range(low, high + 1) for _ in subset)):
                    if all(p % 12 == pc for p, pc in zip(pitches, subset)) and all(a < b for a, b in zip(pitches, pitches[1:])):
                        options.append(tuple(pitches))
                    if len(options) >= 512:
                        break
                if len(options) >= 512:
                    break
            if len(options) >= 512:
                break
        if not options:
            options = [tuple(p for p in range(low, high + 1) if p % 12 in pcs)[:3]]
        candidates.append(tuple(sorted(set(options))))
    # Dynamic programming minimizes total motion, then common-tone loss, then lexicographic voicing.
    costs = [{v: (sum(v), v) for v in candidates[0]}]
    parents: list[dict[tuple[int, ...], tuple[int, ...] | None]] = [{v: None for v in candidates[0]}]
    for layer in range(1, len(candidates)):
        layer_costs = {}
        layer_parents = {}
        for current in candidates[layer]:
            best = None
            for previous, (previous_cost, _) in costs[-1].items():
                movement = sum(min(abs(a - b) for b in current) for a in previous)
                movement += sum(min(abs(a - b) for a in previous) for b in current)
                if movement > max_leap * max(len(previous), len(current)):
                    continue
                common = len(set(previous) & set(current))
                score = (previous_cost + movement - common * 2, current)
                if best is None or score < best[0]:
                    best = (score, previous)
            if best is not None:
                layer_costs[current] = best[0]
                layer_parents[current] = best[1]
        if not layer_costs:
            # Relax only the transition cap, never register or ordering constraints.
            for current in candidates[layer]:
                previous = min(costs[-1], key=lambda v: (sum(abs(a - b) for a, b in zip(v, current)), v))
                movement = sum(min(abs(a - b) for b in current) for a in previous)
                layer_costs[current] = (costs[-1][previous][0] + movement, current)
                layer_parents[current] = previous
        costs.append(layer_costs)
        parents.append(layer_parents)
    current = min(costs[-1], key=lambda v: (costs[-1][v][0], v))
    result = [current]
    for layer in range(len(candidates) - 1, 0, -1):
        current = parents[layer][current]
        result.append(current)
    return tuple(reversed(result))


def plan_modulation(current_key_pc: int, target_key_pc: int, *, method: str = "pivot",
                    current_mode: str = "major", target_mode: str = "major") -> dict[str, Any]:
    if not 0 <= current_key_pc <= 11 or not 0 <= target_key_pc <= 11:
        raise ValueError("key pitch classes must be in [0, 11]")
    methods = {"direct", "pivot", "dominant", "relative", "parallel", "modal"}
    if method not in methods:
        raise ValueError("unsupported modulation method")
    if method == "relative" and (target_key_pc - current_key_pc) % 12 not in (3, 9):
        raise ValueError("relative modulation requires a minor/major third relationship")
    if method == "parallel" and target_key_pc != current_key_pc:
        raise ValueError("parallel modulation retains the tonic pitch class")
    return {"from_key_pc": current_key_pc, "to_key_pc": target_key_pc,
            "from_mode": current_mode, "to_mode": target_mode, "method": method,
            "semitone_distance": min((target_key_pc-current_key_pc) % 12,
                                     (current_key_pc-target_key_pc) % 12),
            "requires_pivot": method == "pivot", "requires_dominant": method == "dominant"}


def transform_motif(intervals: Sequence[int], operation: str) -> tuple[int, ...]:
    if not intervals or len(intervals) > 256 or any(isinstance(x, bool) or not isinstance(x, int) or not -24 <= x <= 24 for x in intervals):
        raise ValueError("motif intervals must contain 1..256 integers in [-24, 24]")
    operations = {
        "transpose": tuple(intervals),
        "invert": tuple(-x for x in intervals),
        "retrograde": tuple(reversed(intervals)),
        "augment": tuple(x * 2 for x in intervals),
        "diminish": tuple(int(x / 2) for x in intervals),
        "fragment": tuple(intervals[:max(1, len(intervals) // 2)]),
    }
    if operation not in operations:
        raise ValueError(f"unsupported motif transformation: {operation}")
    if any(not -48 <= x <= 48 for x in operations[operation]):
        raise ValueError("transformed motif exceeds interval bounds")
    return operations[operation]


def evaluate_symbolic_events(notes: Sequence[NoteEvent], chords: Sequence[Any],
                             sections: Sequence[Any], *, ticks_per_bar: int) -> dict[str, Any]:
    if ticks_per_bar <= 0:
        raise ValueError("ticks_per_bar must be positive")
    pitches = [n.pitch for n in notes]
    pitch_classes = {p % 12 for p in pitches}
    intervals = [b - a for a, b in zip(pitches, pitches[1:])]
    onsets = [n.start % ticks_per_bar for n in notes]
    rhythm_bins = {str(x): onsets.count(x) for x in sorted(set(onsets))}
    return {
        "schema": "smm.musical-intelligence-metrics.v1",
        "note_count": len(notes), "chord_count": len(chords), "section_count": len(sections),
        "pitch_class_diversity": len(pitch_classes) / 12.0,
        "melodic_interval_diversity": len(set(intervals)) / max(1, len(intervals)),
        "rhythmic_onset_diversity": len(set(onsets)) / max(1, len(onsets)),
        "mean_absolute_interval": math.fsum(abs(x) for x in intervals) / max(1, len(intervals)),
        "mean_voice_leading_distance": None,
        "instrument_density": len(notes) / max(1, len({n.channel for n in notes})),
        "section_contrast": (max((s.energy for s in sections), default=0.0) -
                             min((s.energy for s in sections), default=0.0)),
        "rhythm_onset_histogram": rhythm_bins,
        "interpretation": "Objective symbolic descriptors; not a subjective musical-quality score."
    }
