# C13 Harmonic Evolution — Implemented Slice

## Scope

This document describes the first live C13 harmonic integration in `ContinuousComposer`. It is not a claim that all C13 harmonic acceptance criteria are complete.

## Generation path

1. The continuous composer selects a functional scale degree using its existing C12 harmony Markov model.
2. When `harmonic_substitution_probability` is nonzero, one seeded random draw decides whether the chord is eligible for substitution.
3. A fixed, bounded rule vocabulary is sampled using the same checkpointed RNG: tritone, secondary dominant, backdoor dominant, diminished passing, modal interchange, and chromatic approach.
4. The selected candidate replaces the chord root/quality before the `ChordEvent` is constructed.
5. The resulting chord is consumed by piano/electric-piano voicing, bass root movement, and lead chord-tone targeting.
6. A bounded record is stored in `CompositionState.arrangement_state.harmonic_substitution_history` and copied to Song provenance.

The current substitutions are deterministic for a fixed seed, configuration and checkpoint. The rules are adapted from C12's `substitute_chord` utility. Rule selection is not yet context-scored by phrase resolution, bass motion or harmonic function; that is a remaining integration gate.

## Voice-leading path

When `enable_voice_leading` is true, the chord's voicing is selected by `optimize_voice_leading` over the previous and current chord. The chosen voicing is used for all harmonic accompaniment layers in that bar. The previous chord identity and last piano voicing are retained in checkpoint state. This first implementation uses a two-chord optimization window; a longer phrase-wide optimizer remains future work.

## CLI

```bash
suno-music-maker compose continuous \
  --style neo_soul --tempo 82 --key C --mode natural_minor \
  --seed 20261220 --segment-bars 8 --segments 4 \
  --harmonic-substitution-probability 0.35 \
  --enable-voice-leading --output c13-harmony.mid
```

For resume, the CLI restores both harmonic settings from checkpoint metadata by default. An explicit override must match the checkpoint configuration fingerprint.

## Compatibility

- Both features are opt-in by default, preserving the existing C11/C12 default generation path.
- When disabled, the historical configuration digest calculation is preserved, including the historical digest shape for C12 rhythm/duration model users.
- When enabled, both settings participate in the configuration digest, preventing restoration under a different harmonic configuration.
- No pickle loading is used; all state remains JSON-compatible.

## Verification status

- Implementation: IMPLEMENTED.
- Focused test cases: WRITTEN, NOT RUN in this execution environment.
- GitHub CI for initial C13 commit `42cd7ca9fa0a4257a189204d19d4efa6782bfb62`: run `50682342510` passed.
- GitHub CI for the subsequent harmonic integration commits: no run was returned for their latest SHA at the time of this report; latest integration test outcome is therefore NOT VERIFIED.
- Generated MIDI artifact and independent MIDI reopening for this harmonic feature: NOT RUN.


## C13-02 global modulation integration

The current branch additionally derives each diatonic triad from the active
scale in CompositionState, so chord roots and qualities follow scheduled
global key/mode changes. Piano/electric-piano voicings, bass root/fifth,
lead chord-tone and scale candidates, guitar stabs, and pads are generated
from the resulting chord/scale. Existing C13 substitutions remain available
and their source/result details are retained in bounded history.

## Remaining gaps

- Context-scored substitution ranking across all tension, phrase, and section
  features is not complete.
- Full extended-jazz/neo-soul voicing optimization across modulation boundaries
  is not complete.
- Exhaustive voice-leading and resolution-quality tests for every supported
  mode are not complete.
- Final-head CI and long-form continuation evidence are pending.
