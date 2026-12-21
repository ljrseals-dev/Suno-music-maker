"""SMM-02-R2-C11 symbolic composition interfaces."""
from .core import (
    CHORDS, MODES, TICKS_PER_QUARTER, ChordEvent, KeySignatureEvent, CompositionConfig,
    Composer, MarkovModel, NoteEvent, ProgramEvent, Section, Song,
    TempoEvent, TimeSignatureEvent, Track, evaluate_song, midi_to_hz,
    parse_key, scale_pitches,
)
from .continuous import CompositionSegment, ContinuousComposer
from .midi import MidiFile, midi_notes, read_midi, validate_midi, write_midi
from .state import CompositionState
from .timing import (
    BeatPosition, BarPosition, MusicalDuration, TempoChange, TempoMap,
    Tick, TickRange, TimeSignatureChange, TimeSignatureMap,
)
from .training import ingest_midi_directory, train_interval_model, train_pitch_model
from .intelligence import (
    DurationModel, RhythmModel, RhythmToken, RhythmTokenizer, chord_pitch_classes,
    evaluate_symbolic_events, optimize_voice_leading, plan_modulation,
    substitute_chord, transform_motif,
)
from .training_intelligence import train_duration_model, train_rhythm_model
from .c13 import (C13CompositionContext, GlobalEventScheduler, GroovePattern, InstrumentModelBinding, ScheduledEvent)
from .modulation import ModulationEngine, ModulationEvent

__all__ = [
    "CHORDS", "MODES", "TICKS_PER_QUARTER", "ChordEvent", "KeySignatureEvent", "CompositionConfig",
    "Composer", "MarkovModel", "MidiFile", "NoteEvent", "ProgramEvent",
    "Section", "Song", "TempoEvent", "TimeSignatureEvent", "Track",
    "CompositionState", "CompositionSegment", "ContinuousComposer", "Tick", "BeatPosition", "BarPosition", "MusicalDuration",
    "TickRange", "TempoChange", "TempoMap", "TimeSignatureChange", "TimeSignatureMap",
    "evaluate_song", "ingest_midi_directory", "midi_notes", "midi_to_hz",
    "parse_key", "read_midi", "scale_pitches", "train_interval_model",
    "train_pitch_model", "validate_midi", "write_midi",
    "DurationModel", "RhythmModel", "RhythmToken", "RhythmTokenizer",
    "chord_pitch_classes", "evaluate_symbolic_events", "optimize_voice_leading",
    "plan_modulation", "substitute_chord", "transform_motif",
    "train_duration_model", "train_rhythm_model",
    "C13CompositionContext", "GlobalEventScheduler", "GroovePattern",
    "InstrumentModelBinding", "ScheduledEvent", "ModulationEngine", "ModulationEvent",
]
