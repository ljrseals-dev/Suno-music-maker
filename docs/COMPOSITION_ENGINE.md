# SMM-02-R2-C — Symbolic composition foundation

## Current scope

This tranche adds a dependency-free symbolic composition package with integer
PPQ ticks, typed note/chord/tempo/time-signature/program/track/section/song
records, a variable-order Markov model, a seeded multi-track composer, bounded
SMF format 0/1 parsing, deterministic format-1 MIDI writing, corpus ingestion,
and descriptive evaluation metrics.

The built-in composer currently generates lead, bass, piano and drum tracks.
Its section labels and groove rules are procedural arrangement intent, not
human-verified song-form classification. Built-in harmony and groove models
are not trained on third-party recordings.

## Time and MIDI

Internal resolution is 960 ticks per quarter note. MIDI parsing accepts PPQ
files with bounded file, track and event counts. SMPTE division and SMF format 2
are rejected. Note-on with zero velocity is interpreted as note-off. Tempo and
time-signature metadata are retained in parsed event records.

## Reproducibility

Every composition accepts an integer seed. Independent per-part random streams
are derived from that seed so melody, bass, harmony and drums do not share a
global RNG. Same configuration and engine version produce the same symbolic
events. Provenance timestamps are metadata and therefore differ between runs;
compare the musical payload rather than the full provenance dictionary.

## Corpus rights and training

Corpus ingestion is explicit and local. It records SHA-256 hashes and warnings,
and does not redistribute source MIDI. Only completed notes are extracted.
Training functions currently build pitch and interval transition models; richer
duration, chord, groove and section model extraction remains future work.
No pickle deserialization, network downloads, or automatic dependency installs
are used.

## Limitations

The first composer is a deterministic procedural baseline, not yet a corpus-
conditioned Markov song model. Chord voicing, section transitions, drum
articulation, tempo maps and model-driven generation require further work.
MIDI reader/writer round-trip tests must pass in CI before this tranche can be
called verified. No performance benchmark is claimed.

## Corpus-conditioned generation

Train local pitch and interval models from an explicitly supplied MIDI directory:

    suno-music-maker compose train --input ./midi_corpus --output ./models/neo_soul

Generate with the saved models:

    suno-music-maker compose generate --style neo_soul --tempo 82 --key C \
      --mode natural_minor --bars 32 --seed 20261220 \
      --pitch-model ./models/neo_soul/pitch-model.json \
      --interval-model ./models/neo_soul/interval-model.json \
      --output generated_song.mid

The current composer uses a supplied interval model first, or a pitch model
when no interval model is supplied. Candidate notes remain constrained to the
selected chord/scale candidate set and melody register. Model SHA-256 hashes
are recorded in generation provenance. This is a first-order integration of
trained pitch/interval distributions; duration, chord, rhythm and macro-form
models are not yet consumed by generation.
