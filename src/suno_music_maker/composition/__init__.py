"""SMM-02-R2-C11 symbolic composition interfaces."""
from .core import (
    CHORDS, MODES, TICKS_PER_QUARTER, ChordEvent, CompositionConfig,
    Composer, MarkovModel, NoteEvent, ProgramEvent, Section, Song,
    TempoEvent, TimeSignatureEvent, Track, evaluate_song, midi_to_hz,
    parse_key, scale_pitches,
)
from .continuous import CompositionSegment, ContinuousComposer\nfrom .midi import MidiFile, midi_notes, read_midi, validate_midi, write_midi
from .state import CompositionState
from .timing import (
    BeatPosition, BarPosition, MusicalDuration, TempoChange, TempoMap,
    Tick, TickRange, TimeSignatureChange, TimeSignatureMap,
)
from .training import ingest_midi_directory, train_interval_model, train_pitch_model

__all__ = [
    "CHORDS", "MODES", "TICKS_PER_QUARTER", "ChordEvent", "CompositionConfig",
    "Composer", "MarkovModel", "MidiFile", "NoteEvent", "ProgramEvent",
    "Section", "Song", "TempoEvent", "TimeSignatureEvent", "Track",
    "CompositionState", "CompositionSegment", "ContinuousComposer", "Tick", "BeatPosition", "BarPosition", "MusicalDuration",
    "TickRange", "TempoChange", "TempoMap", "TimeSignatureChange", "TimeSignatureMap",
    "evaluate_song", "ingest_midi_directory", "midi_notes", "midi_to_hz",
    "parse_key", "read_midi", "scale_pitches", "train_interval_model",
    "train_pitch_model", "validate_midi", "write_midi",
]
