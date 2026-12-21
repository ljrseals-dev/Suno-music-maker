"""Stateful, segment-oriented symbolic composition.

The coordinator is independent of Endless Engine's private generator. It applies
its section-stream and Markov-harmony ideas using Suno Music Maker's canonical
960-PPQ events and JSON checkpoint state.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import random
from typing import Iterable, Sequence

from .core import (
    CHORDS, MODES, TICKS_PER_QUARTER, ChordEvent, CompositionConfig, Composer,
    MarkovModel, NoteEvent, Section, Song, TempoEvent, TimeSignatureEvent,
    Track, KeySignatureEvent, parse_key, scale_pitches,
)
from .state import CompositionState
from .intelligence import (DurationModel, RhythmModel, optimize_voice_leading, substitute_chord)
from .c13 import C13CompositionContext, GlobalEventScheduler, ScheduledEvent
from .modulation import ModulationEngine

_SECTION_BARS = {
    "intro": 4, "verse": 8, "pre_chorus": 4, "chorus": 8,
    "bridge": 4, "final_chorus": 8, "outro": 4, "vamp": 8,
}
_SECTION_LEVELS = {
    "intro": (.28, .28), "verse": (.48, .44), "pre_chorus": (.68, .58),
    "chorus": (.88, .76), "bridge": (.60, .50), "final_chorus": (1.0, .88),
    "outro": (.25, .22), "vamp": (.72, .64),
}
_TRACKS = (
    ("Lead", 0, 81), ("Bass", 1, 33), ("Piano", 2, 0),
    ("Electric Piano", 3, 4), ("Guitar", 4, 27), ("Pads", 5, 89),
    ("Percussion", 6, 0), ("Drums", 9, 0),
)
_TRACK_CHANNELS = {name: channel for name, channel, _ in _TRACKS}


@dataclass(frozen=True)
class CompositionSegment:
    start_tick: int
    end_tick: int
    notes: tuple[NoteEvent, ...]
    chords: tuple[ChordEvent, ...]
    sections: tuple[Section, ...]
    tempo_events: tuple[TempoEvent, ...]
    def event_fingerprint(self) -> str:
        payload = {
            "notes": [asdict(n) for n in self.notes],
            "chords": [asdict(c) for c in self.chords],
            "sections": [asdict(s) for s in self.sections],
            "tempos": [asdict(t) for t in self.tempo_events],
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


class ContinuousComposer:
    """Generate bounded segments with exact JSON checkpoint/resume continuity."""

    def __init__(
        self,
        config: CompositionConfig,
        *,
        segment_bars: int = 8,
        max_events_per_segment: int = 100_000,
        rhythm_model: RhythmModel | None = None,
        duration_model: DurationModel | None = None,
        harmonic_substitution_probability: float = 0.0,
        enable_voice_leading: bool = False,
        modulation_schedule: Sequence[dict] = (),
        state: CompositionState | None = None,
    ) -> None:
        if isinstance(segment_bars, bool) or not isinstance(segment_bars, int) or not 1 <= segment_bars <= 256:
            raise ValueError("segment_bars must be an integer in [1, 256]")
        if isinstance(max_events_per_segment, bool) or not isinstance(max_events_per_segment, int) or not 1 <= max_events_per_segment <= 1_000_000:
            raise ValueError("max_events_per_segment must be in [1, 1000000]")
        self.config = config
        self.segment_bars = segment_bars
        self.max_events_per_segment = max_events_per_segment
        self.ticks_per_bar = config.ticks_per_bar
        self.rhythm_model = rhythm_model
        self.duration_model = duration_model
        if (isinstance(harmonic_substitution_probability, bool)
                or not isinstance(harmonic_substitution_probability, (int, float))
                or not 0.0 <= float(harmonic_substitution_probability) <= 1.0):
            raise ValueError("harmonic_substitution_probability must be in [0, 1]")
        if not isinstance(enable_voice_leading, bool):
            raise ValueError("enable_voice_leading must be boolean")
        self.harmonic_substitution_probability = float(harmonic_substitution_probability)
        self.enable_voice_leading = enable_voice_leading
        if not isinstance(modulation_schedule, (list, tuple)) or len(modulation_schedule) > 128:
            raise ValueError("modulation_schedule must be a bounded list of at most 128 transitions")
        normalized_schedule = []
        previous_bar = -1
        for item in modulation_schedule:
            if not isinstance(item, dict) or set(item) - {"bar", "key", "mode", "phrase_position", "desired_tension", "decision_seed"}:
                raise ValueError("each modulation schedule item must be an object with supported fields")
            bar = item.get("bar")
            if isinstance(bar, bool) or not isinstance(bar, int) or bar < 4 or bar <= previous_bar:
                raise ValueError("modulation bars must be strictly increasing integers >= 4")
            if not isinstance(item.get("key"), str) or item.get("mode") not in MODES:
                raise ValueError("each modulation requires a valid key and mode")
            phrase_position = item.get("phrase_position", bar % 4)
            desired_tension = item.get("desired_tension", 0.5)
            decision_seed = item.get("decision_seed")
            if isinstance(phrase_position, bool) or not isinstance(phrase_position, int) or phrase_position < 0:
                raise ValueError("phrase_position must be a non-negative integer")
            if isinstance(desired_tension, bool) or not isinstance(desired_tension, (int, float)) or not 0 <= desired_tension <= 1:
                raise ValueError("desired_tension must be in [0, 1]")
            if decision_seed is not None and (isinstance(decision_seed, bool) or not isinstance(decision_seed, int)):
                raise ValueError("decision_seed must be an integer or null")
            normalized_schedule.append({
                "bar": bar, "key": item["key"], "mode": item["mode"],
                "phrase_position": phrase_position, "desired_tension": float(desired_tension),
                "decision_seed": decision_seed,
            })
            previous_bar = bar
        self.modulation_schedule = tuple(normalized_schedule)
        self.modulation_engine = ModulationEngine()
        if rhythm_model is not None and rhythm_model.tokenizer.bar_ticks != self.ticks_per_bar:
            raise ValueError("rhythm model bar_ticks must match the composition time signature")
        self.model_fingerprints = {
            "rhythm": rhythm_model.fingerprint if rhythm_model is not None else None,
            "duration": duration_model.fingerprint if duration_model is not None else None,
        }
        self.root = Composer(config)
        self.scale = self.root.scale
        self._macro = MarkovModel(order=2, alpha=0.15).train([
            ["intro", "verse", "pre_chorus", "chorus", "verse", "pre_chorus", "chorus", "bridge", "final_chorus", "outro"],
            ["intro", "verse", "chorus", "verse", "chorus", "bridge", "chorus", "outro"],
            ["intro", "verse", "pre_chorus", "chorus", "bridge", "final_chorus", "outro"],
        ])
        self._harmony = MarkovModel(order=2, alpha=0.2).train([
            [0, 5, 3, 4, 0, 5, 3, 4, 0],
            [0, 3, 5, 4, 0, 5, 1, 4, 0],
            [5, 3, 0, 4, 5, 3, 1, 4, 0],
            [0, 4, 5, 3, 0, 5, 4, 0],
        ])
        self.rng = random.Random(config.seed)
        config_payload = asdict(config)
        if self.harmonic_substitution_probability == 0.0 and not self.enable_voice_leading:
            # Preserve exact legacy digests when no C13 harmonic behavior is enabled.
            digest_payload = (config_payload if rhythm_model is None and duration_model is None
                              else {"config": config_payload, "models": self.model_fingerprints})
        else:
            digest_payload = {
                "config": config_payload, "models": self.model_fingerprints,
                "c13": {
                    "harmonic_substitution_probability": self.harmonic_substitution_probability,
                    "enable_voice_leading": self.enable_voice_leading,
                },
            }
        if self.modulation_schedule:
            digest_payload = {"base": digest_payload, "modulation_schedule": list(self.modulation_schedule)}
        self._config_digest = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        if state is None:
            self.state = CompositionState.capture_rng(
                config.seed,
                self.rng,
                current_key=config.key,
                current_mode=config.mode,
                current_tempo=round(config.tempo),
                current_section="intro",
                arrangement_state={
                    "config_sha256": self._config_digest,
                    "config": asdict(config),
                    "section_bars_remaining": _SECTION_BARS["intro"],
                    "degree_history": [0],
                    "last_tempo": round(config.tempo),
                    "bars_generated": 0,
                    "rhythm_model_sha256": self.model_fingerprints["rhythm"],
                    "duration_model_sha256": self.model_fingerprints["duration"],
                    "harmonic_substitution_probability": self.harmonic_substitution_probability,
                    "enable_voice_leading": self.enable_voice_leading,
                    "modulation_schedule": list(self.modulation_schedule),
                    "harmonic_substitution_history": [],
                },
                instrument_states={"last_lead": 72, "last_bass": 36, "motif_cursor": 0},
                active_motifs=[],
                markov_model_ids=["smm-macro-form-v1", "smm-functional-harmony-v1"] + (["smm-rhythm-markov-v1"] if rhythm_model else []) + (["smm-duration-distribution-v1"] if duration_model else []),
            )
        else:
            state.validate_state()
            if state.master_seed != config.seed or state.arrangement_state.get("config_sha256") != self._config_digest:
                raise ValueError("checkpoint configuration or model fingerprints do not match composer configuration")
            if state.arrangement_state.get("rhythm_model_sha256") != self.model_fingerprints["rhythm"]:
                raise ValueError("checkpoint rhythm-model fingerprint mismatch")
            if state.arrangement_state.get("duration_model_sha256") != self.model_fingerprints["duration"]:
                raise ValueError("checkpoint duration-model fingerprint mismatch")
            self.state = state
            self.rng = state.resume()
        if self.state.arrangement_state.get("modulation_schedule", list(self.modulation_schedule)) != list(self.modulation_schedule):
            raise ValueError("checkpoint modulation schedule does not match composer configuration")
        saved_context = self.state.arrangement_state.get("c13_context")
        if saved_context is None:
            self.c13_context = C13CompositionContext(
                seed=config.seed, tempo=round(config.tempo), key=self.state.current_key,
                mode=self.state.current_mode, ticks_per_bar=self.ticks_per_bar,
                current_tick=self.state.current_tick, current_bar=self.state.current_bar,
                current_section=self.state.current_section,
                modulation_history=list(self.state.arrangement_state.get("modulation_history", [])),
            )
        else:
            self.c13_context = C13CompositionContext.from_dict(saved_context)
            if (self.c13_context.current_tick != self.state.current_tick
                    or self.c13_context.current_bar != self.state.current_bar):
                raise ValueError("checkpoint C13 context position does not match composition state")
        self.scale = scale_pitches(parse_key(self.state.current_key), self.state.current_mode)
        self.state.arrangement_state["modulation_schedule"] = list(self.modulation_schedule)
        self.state.arrangement_state["c13_context"] = self.c13_context.to_dict()
        saved_scheduler = self.state.arrangement_state.get("scheduler_state")
        self.scheduler = GlobalEventScheduler.from_dict(saved_scheduler) if saved_scheduler else GlobalEventScheduler(max_events=self.max_events_per_segment * 2 + 2048)

    def _apply_due_modulation(self) -> None:
        for item in self.modulation_schedule:
            if item["bar"] == self.state.current_bar:
                event = self.modulation_engine.plan(
                    self.c13_context, destination_key=item["key"],
                    destination_mode=item["mode"], phrase_position=item["phrase_position"],
                    desired_tension=item["desired_tension"], decision_seed=item["decision_seed"],
                )
                self.modulation_engine.apply(self.c13_context, event)
                self.state.current_key = event.destination_key
                self.state.current_mode = event.destination_mode
                self.scale = scale_pitches(parse_key(self.state.current_key), self.state.current_mode)
                self.state.arrangement_state.setdefault("modulation_events", []).append(event.to_dict())
                self.state.arrangement_state["modulation_events"] = self.state.arrangement_state["modulation_events"][-256:]
                self.state.arrangement_state["modulation_history"] = list(self.c13_context.modulation_history)
                self.state.transition_history.append({"kind": "modulation", "value": [event.destination_key, event.destination_mode]})
                self.state.transition_history = self.state.transition_history[-32:]
        self.c13_context.current_tick = self.state.current_tick
        self.c13_context.current_bar = self.state.current_bar
        self.c13_context.current_section = self.state.current_section
        self.state.arrangement_state["c13_context"] = self.c13_context.to_dict()

    def _next_section(self) -> str:
        history = [
            item["value"] for item in self.state.transition_history[-16:]
            if item.get("kind") == "section"
        ]
        if not history:
            history = [self.state.current_section]
        chosen = self._macro.sample(history, self.rng)
        if chosen == self.state.current_section:
            # Avoid a same-section loop while preserving deterministic sampling.
            alternatives = [name for name in self._macro.vocabulary if name != chosen]
            chosen = alternatives[self.rng.randrange(len(alternatives))]
        self.state.transition_history.append({"kind": "section", "value": chosen})
        self.state.transition_history = self.state.transition_history[-32:]
        return chosen

    def _section_for_bar(self) -> tuple[str, float, float]:
        arrangement = self.state.arrangement_state
        remaining = arrangement.get("section_bars_remaining", 0)
        if remaining <= 0:
            section = self._next_section()
            arrangement["section_bars_remaining"] = _SECTION_BARS.get(section, 8)
            old_tempo = self.state.current_tempo
            # Slow, bounded tempo evolution only at section boundaries.
            delta = self.rng.choice((-2, -1, 0, 0, 1, 2))
            self.state.current_tempo = max(40, min(220, old_tempo + delta))
        section = self.state.current_section
        if arrangement.get("bars_generated", 0) == 0:
            section = "intro"
        else:
            section = self.state.current_section
        arrangement["section_bars_remaining"] -= 1
        energy, density = _SECTION_LEVELS.get(section, _SECTION_LEVELS["vamp"])
        return section, energy, density

    def _next_chord(self, section: str, start: int) -> ChordEvent:
        history = self.state.arrangement_state.get("degree_history", [0])
        degree = self._harmony.sample(history, self.rng)
        if section in ("chorus", "final_chorus", "outro") and self.state.arrangement_state.get("section_bars_remaining") == 0:
            degree = 0
        self.state.arrangement_state["degree_history"] = (history + [degree])[-16:]
        scale_degree = self.scale[degree % len(self.scale)]
        root_pc = scale_degree
        third = self.scale[(degree + 2) % len(self.scale)]
        fifth = self.scale[(degree + 4) % len(self.scale)]
        intervals = ((third - root_pc) % 12, (fifth - root_pc) % 12)
        quality = ("maj" if intervals == (4, 7) else "min" if intervals == (3, 7)
                   else "dim" if intervals == (3, 6) else "aug" if intervals == (4, 8) else "maj")
        source_quality = quality
        substitution = None
        if (self.harmonic_substitution_probability > 0.0
                and self.rng.random() < self.harmonic_substitution_probability):
            rules = (
                "tritone", "secondary_dominant", "backdoor",
                "diminished_passing", "modal_interchange", "chromatic_approach",
            )
            for rule in self.rng.sample(rules, len(rules)):
                candidate_root, candidate_quality = substitute_chord(root_pc, quality, rule)
                if candidate_quality in CHORDS:
                    root_pc, quality = candidate_root, candidate_quality
                    substitution = rule
                    break
        if substitution:
            history = self.state.arrangement_state.setdefault("harmonic_substitution_history", [])
            history.append({
                "tick": start, "section": section, "degree": degree,
                "source_root_pc": scale_degree, "source_quality": source_quality,
                "result_root_pc": root_pc, "result_quality": quality, "rule": substitution,
            })
            del history[:-256]
        symbol = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")[root_pc] + quality
        chord = ChordEvent(start, self.ticks_per_bar, root_pc, quality, symbol, section)
        self.state.current_chord = {"degree": degree, "root_pc": root_pc, "quality": quality, "symbol": symbol}
        self.state.transition_history.append({"kind": "degree", "value": degree})
        self.state.transition_history = self.state.transition_history[-32:]
        return chord

    def _make_bar(self, start: int, section: str, energy: float, density: float) -> tuple[list[NoteEvent], ChordEvent]:
        c = self.config
        beat = TICKS_PER_QUARTER * 4 // c.denominator
        chord = self._next_chord(section, start)
        notes: list[NoteEvent] = []
        channel = _TRACK_CHANNELS

        # Piano / electric piano: stable chord voicing and syncopated comping.
        voicing = self.root._voice(chord, 48, 79)
        if self.enable_voice_leading:
            previous = self.state.arrangement_state.get("last_chord_for_voice_leading")
            sequence = ([tuple(previous)] if isinstance(previous, list) and previous else [])
            sequence.append((chord.root_pc, chord.quality))
            optimized = optimize_voice_leading(sequence, low=48, high=79, max_leap=12)
            if optimized:
                voicing = optimized[-1]
            self.state.arrangement_state["last_chord_for_voice_leading"] = [
                chord.root_pc, chord.quality
            ]
            self.state.instrument_states["last_piano_voicing"] = list(voicing)
        for pitch in voicing:
            notes.append(NoteEvent(start, min(self.ticks_per_bar, beat * 2), pitch, 62 + round(energy * 24), channel["Piano"], "piano", section=section))
        if c.style in ("neo_soul", "rnb", "jazz"):
            for pitch in voicing[1:]:
                offset = min(self.ticks_per_bar - 1, beat + beat // 2)
                notes.append(NoteEvent(start + offset, max(1, beat // 3), pitch, 54 + round(energy * 22), channel["Electric Piano"], "electric_piano", section=section))

        # Bass: root/fifth motion with bounded register and anticipation.
        bass_root = 36 + chord.root_pc
        if bass_root > 48:
            bass_root -= 12
        bass_positions = [0, 2 * beat]
        if c.style in ("neo_soul", "rnb") and c.syncopation >= .35:
            bass_positions = [0, beat + beat // 2, 2 * beat, min(self.ticks_per_bar - 1, 3 * beat + beat // 2)]
        for index, offset in enumerate(bass_positions):
            pitch = bass_root if index % 2 == 0 else bass_root + 7
            onset = start + min(offset, self.ticks_per_bar - 1)
            notes.append(NoteEvent(onset, max(1, min(beat, start + self.ticks_per_bar - onset)), pitch, 82 + self.rng.randint(-6, 8), channel["Bass"], "bass", section=section))
            self.state.instrument_states["last_bass"] = pitch

        # Lead: bounded motif walk. The motif and cursor live in checkpoint state.
        if not self.state.active_motifs:
            intervals = [self.rng.choice((-3, -2, -1, 1, 2, 3)) for _ in range(4)]
            self.state.active_motifs = [{"id": "motif-1", "intervals": intervals}]
        motif = self.state.active_motifs[0]["intervals"]
        cursor = self.state.instrument_states.get("motif_cursor", 0)
        last = self.state.instrument_states.get("last_lead", 72)
        subdivisions = max(2, c.numerator * 2)
        grid = self.ticks_per_bar // subdivisions
        if self.rhythm_model is not None:
            rhythm_seed = (c.seed ^ (self.state.current_bar * 0x9E3779B1)) & 0x7FFFFFFF
            rhythm_tokens = self.rhythm_model.generate(seed=rhythm_seed, max_events=min(32, subdivisions * 2))
            rhythm_events = [(token.onset * self.rhythm_model.tokenizer.grid_ticks,
                              token.duration * self.rhythm_model.tokenizer.grid_ticks)
                             for token in rhythm_tokens]
        else:
            rhythm_events = [(step * grid, grid * self.rng.choice((1, 1, 2)))
                             for step in range(subdivisions)]
        for event_index, (relative_onset, predicted_duration) in enumerate(rhythm_events):
            if self.rng.random() > min(.95, density * c.melody_density * 1.8):
                continue
            target_interval = motif[cursor % len(motif)]
            proposed = max(60, min(84, last + target_interval))
            chord_pcs = {(chord.root_pc + value) % 12 for value in CHORDS[chord.quality]}
            candidates = [p for p in range(60, 85) if p % 12 in chord_pcs and abs(p - proposed) <= 7]
            if not candidates:
                candidates = [p for p in range(60, 85) if p % 12 in self.scale]
            pitch = min(candidates, key=lambda p: (abs(p - proposed), p))
            onset = start + relative_onset
            if onset >= start + self.ticks_per_bar:
                continue
            duration = predicted_duration
            if self.duration_model is not None:
                available_units = max(1, (start + self.ticks_per_bar - onset) // self.duration_model.grid_ticks)
                duration = self.duration_model.predict(
                    instrument="lead",
                    seed=(c.seed ^ (self.state.current_bar * 0x85EBCA6B) ^ event_index) & 0x7FFFFFFF,
                    context=section, max_units=available_units,
                )
            duration = min(max(1, duration), start + self.ticks_per_bar - onset)
            notes.append(NoteEvent(onset, duration, pitch, max(48, min(112, 72 + round(energy * 24) + self.rng.randint(-6, 6))), channel["Lead"], "lead", section=section))
            last = pitch
            cursor += 1
        self.state.instrument_states["last_lead"] = last
        self.state.instrument_states["motif_cursor"] = cursor

        # Guitar stabs and sustained pads provide section-dependent arrangement.
        if section in ("pre_chorus", "chorus", "final_chorus", "bridge") and c.style != "ambient":
            for pitch in voicing[::2]:
                offset = min(self.ticks_per_bar - 1, beat * 3 // 2)
                notes.append(NoteEvent(start + offset, max(1, beat // 3), pitch + 12 if pitch <= 72 else pitch, 48 + round(energy * 22), channel["Guitar"], "guitar", section=section))
        if section in ("chorus", "final_chorus", "bridge", "vamp"):
            for pitch in voicing:
                notes.append(NoteEvent(start, self.ticks_per_bar, pitch + 12 if pitch <= 67 else pitch, 42 + round(energy * 24), channel["Pads"], "pad", section=section))

        # Drum and percussion patterns use the same section energy and global RNG.
        for beat_index in range(c.numerator):
            offset = beat_index * beat
            if beat_index == 0 or (beat_index % 2 == 0 and self.rng.random() < .62):
                notes.append(NoteEvent(start + offset, max(1, beat // 2), 36, 78 + round(energy * 20), channel["Drums"], "drums", section=section))
            if (c.numerator == 4 and beat_index in (1, 3)) or (section in ("chorus", "final_chorus") and beat_index % 2 == 1):
                notes.append(NoteEvent(start + offset, max(1, beat // 2), 38, 68 + round(energy * 18), channel["Drums"], "drums", section=section))
        for index in range(c.numerator * 2):
            if self.rng.random() < density:
                offset = index * (beat // 2)
                shift = round((beat // 2) * c.swing) if index % 2 else 0
                onset = start + offset + shift
                if onset < start + self.ticks_per_bar:
                    notes.append(NoteEvent(onset, max(1, beat // 4), 42, 50 + round(energy * 24), channel["Percussion"], "percussion", section=section))

        return notes, chord

    def generate_segment(self, bars: int | None = None) -> CompositionSegment:
        count = self.segment_bars if bars is None else bars
        if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 256:
            raise ValueError("segment bars must be in [1, 256]")
        start_tick = self.state.current_tick
        modulation_event_start = len(self.state.arrangement_state.get("modulation_events", []))
        all_notes: list[NoteEvent] = []
        chords: list[ChordEvent] = []
        sections: list[Section] = []
        tempos: list[TempoEvent] = []
        for _ in range(count):
            self._apply_due_modulation()
            arrangement = self.state.arrangement_state
            if arrangement.get("section_bars_remaining", 0) <= 0:
                next_section = self._next_section() if arrangement.get("bars_generated", 0) else "intro"
                if arrangement.get("bars_generated", 0):
                    old_tempo = self.state.current_tempo
                    self.state.current_tempo = max(40, min(220, old_tempo + self.rng.choice((-2, -1, 0, 0, 1, 2))))
                self.state.current_section = next_section
                arrangement["section_bars_remaining"] = _SECTION_BARS.get(next_section, 8)
                arrangement["last_tempo"] = arrangement.get("last_tempo", round(self.config.tempo))
                if self.state.current_tempo != arrangement["last_tempo"]:
                    tempos.append(TempoEvent(self.state.current_tick, float(self.state.current_tempo)))
                    arrangement["last_tempo"] = self.state.current_tempo
            section = self.state.current_section
            energy, density = _SECTION_LEVELS.get(section, _SECTION_LEVELS["vamp"])
            bar_notes, chord = self._make_bar(self.state.current_tick, section, energy, density)
            if len(all_notes) + len(bar_notes) > self.max_events_per_segment:
                raise ValueError("segment event count exceeds configured limit")
            all_notes.extend(bar_notes)
            chords.append(chord)
            if not sections or sections[-1].name != section:
                sections.append(Section(section, self.state.current_bar, 1, energy, density))
            else:
                previous = sections[-1]
                sections[-1] = Section(section, previous.start_bar, previous.bars + 1, energy, density)
            self.state.current_tick += self.ticks_per_bar
            self.state.current_bar += 1
            self.c13_context.current_tick = self.state.current_tick
            self.c13_context.current_bar = self.state.current_bar
            self.c13_context.current_section = self.state.current_section
            self.c13_context.tempo = self.state.current_tempo
            self.state.arrangement_state["c13_context"] = self.c13_context.to_dict()
            arrangement["section_bars_remaining"] -= 1
            arrangement["bars_generated"] = arrangement.get("bars_generated", 0) + 1
        if not tempos and self.state.current_tick == start_tick + self.ticks_per_bar * count:
            tempos.append(TempoEvent(start_tick, float(self.state.current_tempo)))
        # One shared scheduler is the ordering authority for every instrument,
        # chord, section and tempo event in this generated segment.
        self.scheduler = GlobalEventScheduler(max_events=self.max_events_per_segment * 2 + 2048)
        for index, note in enumerate(sorted(all_notes, key=lambda n: (
                n.start, n.channel, n.pitch, n.duration, n.instrument, n.velocity))):
            identity = f"{start_tick}:{index}:{note.start}:{note.channel}:{note.pitch}:{note.duration}:{note.instrument}"
            event_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
            payload = {
                "pitch": note.pitch, "velocity": note.velocity, "channel": note.channel,
                "instrument": note.instrument, "duration": note.duration,
                "section": note.section,
            }
            self.scheduler.add(ScheduledEvent(
                tick=note.start, priority=2, track_id=f"channel-{note.channel}",
                event_id=event_id + "-on", kind="NOTE_ON", payload=payload,
            ))
            self.scheduler.add(ScheduledEvent(
                tick=note.start + note.duration, priority=0, track_id=f"channel-{note.channel}",
                event_id=event_id + "-off", kind="NOTE_OFF",
                payload={"pitch": note.pitch, "channel": note.channel, "instrument": note.instrument},
            ))
        for index, chord in enumerate(chords):
            self.scheduler.add(ScheduledEvent(
                tick=chord.start, priority=1, track_id="harmony",
                event_id=hashlib.sha256(f"{start_tick}:chord:{index}:{chord.start}".encode()).hexdigest()[:24],
                kind="CHORD_CHANGE", payload=asdict(chord),
            ))
        for index, section in enumerate(sections):
            tick = section.start_bar * self.ticks_per_bar
            self.scheduler.add(ScheduledEvent(
                tick=tick, priority=1, track_id="arrangement",
                event_id=hashlib.sha256(f"{start_tick}:section:{index}:{section.start_bar}".encode()).hexdigest()[:24],
                kind="SECTION_CHANGE", payload=asdict(section),
            ))
        for index, tempo in enumerate(tempos):
            self.scheduler.add(ScheduledEvent(
                tick=tempo.tick, priority=1, track_id="conductor",
                event_id=hashlib.sha256(f"{start_tick}:tempo:{index}:{tempo.tick}".encode()).hexdigest()[:24],
                kind="TEMPO_CHANGE", payload=asdict(tempo),
            ))
        new_modulations = self.state.arrangement_state.get("modulation_events", [])[modulation_event_start:]
        for item in new_modulations:
            self.scheduler.add(ScheduledEvent(
                tick=item["bar_position"] * self.ticks_per_bar, priority=1,
                track_id="conductor", event_id=item["event_id"],
                kind="MODULATION", payload=item,
            ))
        ordered_events = self.scheduler.ordered()
        scheduled_notes = tuple(sorted((
            NoteEvent(
                event.tick, event.payload["duration"], event.payload["pitch"],
                event.payload["velocity"], event.payload["channel"],
                event.payload["instrument"], section=event.payload["section"],
            )
            for event in ordered_events if event.kind == "NOTE_ON"
        ), key=lambda n: (n.start, n.channel, n.pitch)))
        # The segment has been fully drained into CompositionSegment. Persist
        # an empty, versioned pending queue so checkpoints remain independent
        # of the caller's segment size while still validating scheduler restore.
        self.state.arrangement_state["scheduler_state"] = {
            "schema": "smm.c13.global-event-scheduler.v1",
            "max_events": self.scheduler.max_events,
            "events": [],
        }
        self.state.rng_state = list(self.rng.getstate())
        self.state.validate_state()
        return CompositionSegment(start_tick, self.state.current_tick,
                                  scheduled_notes, tuple(chords), tuple(sections), tuple(tempos))

    def checkpoint(self, path: str) -> None:
        self.state.checkpoint(path)

    @classmethod
    def resume_from_checkpoint(
        cls, config: CompositionConfig, path: str, *, segment_bars: int = 8,
        max_events_per_segment: int = 100_000,
        rhythm_model: RhythmModel | None = None,
        duration_model: DurationModel | None = None,
        harmonic_substitution_probability: float = 0.0,
        enable_voice_leading: bool = False,
        modulation_schedule: Sequence[dict] = (),
    ) -> "ContinuousComposer":
        state = CompositionState.load_state(path)
        return cls(config, segment_bars=segment_bars,
                   max_events_per_segment=max_events_per_segment,
                   rhythm_model=rhythm_model, duration_model=duration_model,
                   harmonic_substitution_probability=harmonic_substitution_probability,
                   enable_voice_leading=enable_voice_leading,
                   modulation_schedule=modulation_schedule, state=state)

    def generate_finite(self, bars: int | None = None) -> Song:
        total = self.config.bars if bars is None else bars
        if isinstance(total, bool) or not isinstance(total, int) or not 1 <= total <= 512:
            raise ValueError("finite composition bars must be in [1, 512]")
        segments: list[CompositionSegment] = []
        remaining = total
        while remaining:
            take = min(self.segment_bars, remaining)
            segments.append(self.generate_segment(take))
            remaining -= take
        notes = [note for segment in segments for note in segment.notes]
        chords = tuple(chord for segment in segments for chord in segment.chords)
        sections: list[Section] = []
        for segment in segments:
            for section in segment.sections:
                if sections and sections[-1].name == section.name and sections[-1].start_bar + sections[-1].bars == section.start_bar:
                    previous = sections[-1]
                    sections[-1] = Section(previous.name, previous.start_bar, previous.bars + section.bars, section.energy, section.density)
                else:
                    sections.append(section)
        tempo_events = tuple(event for segment in segments for event in segment.tempo_events)
        if not tempo_events or tempo_events[0].tick != 0:
            tempo_events = (TempoEvent(0, float(self.config.tempo)),) + tempo_events
        tracks = []
        for name, channel, program in _TRACKS:
            part = tuple(sorted((note for note in notes if note.channel == channel), key=lambda n: (n.start, n.pitch)))
            if part:
                tracks.append(Track(name, channel, program, part))
        key_signatures = [KeySignatureEvent(0, self.config.key, self.config.mode)]
        key_signatures.extend(
            KeySignatureEvent(item["tick"], item["to_key"], item["to_mode"])
            for item in self.c13_context.modulation_history
        )
        key_signatures.sort(key=lambda event: event.tick)
        return Song(
            "Continuous composition", TICKS_PER_QUARTER, tempo_events,
            (TimeSignatureEvent(0, self.config.numerator, self.config.denominator),),
            self.config.key, self.config.mode, tuple(sections), chords, tuple(tracks),
            self.config.seed,
            provenance={
                "engine": "Suno Music Maker ContinuousComposer",
                "engine_version": "smm-c12.0",
                "seed": self.config.seed,
                "style": self.config.style,
                "macro_model_id": "smm-macro-form-v1",
                "harmony_model_id": "smm-functional-harmony-v1",
                "rhythm_model_sha256": self.model_fingerprints["rhythm"],
                "duration_model_sha256": self.model_fingerprints["duration"],
                "model_fingerprints": dict(self.model_fingerprints),
                "harmonic_substitution_probability": self.harmonic_substitution_probability,
                "harmonic_substitution_history": list(self.state.arrangement_state.get("harmonic_substitution_history", [])),
                "modulation_history": list(self.c13_context.modulation_history),
                "modulation_events": list(self.state.arrangement_state.get("modulation_events", [])),
                "final_key": self.state.current_key,
                "final_mode": self.state.current_mode,
                "voice_leading_optimization": self.enable_voice_leading,
                "config_sha256": self._config_digest,
                "segments": len(segments),
                "note": "Procedural Markov-conditioned symbolic generation; not a claim of trained artist imitation.",
            },
            key_signatures=tuple(key_signatures),
        )
