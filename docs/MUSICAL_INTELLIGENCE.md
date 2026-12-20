# Musical intelligence architecture (C12)

C12 builds on C11's segment-oriented deterministic composer. Executable additions are learned rhythm and duration models, model fingerprints in checkpoints, substitution/voicing/modulation utilities, motif transforms and objective symbolic metrics.

## Data flow

MIDI corpus → bounded MIDI reader → normalized note records → rhythm/duration model training → JSON model + SHA-256 fingerprint → ContinuousComposer → global tick scheduler → multi-track MIDI.

The existing MarkovModel remains the transition engine. Rhythm tokens are bar-relative integer-grid symbols, not MIDI bytes. Duration predictions are positive tick counts and are clipped to the available bar remainder.

## Shared context

The composer shares tempo, key, mode, chord, section, energy, density and global tick position across all tracks. C12 currently conditions lead rhythm/duration on trained models; other instrument parts remain procedural.

## Status

IMPLEMENTED: learned rhythm/duration training and optional lead integration; JSON model loading; fingerprint checks; utility algorithms.

PARTIALLY IMPLEMENTED: harmonic substitution, voice-leading, modulation planning and motif transforms are standalone utilities, not yet fully connected to the continuous scheduler.

NOT RUN: real-corpus training, 512/1,024-bar resource benchmarks, subjective listening evaluation.
