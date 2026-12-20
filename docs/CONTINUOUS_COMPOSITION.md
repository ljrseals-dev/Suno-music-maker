# Continuous symbolic composition (SMM-02-R2-C11)

## Overview

`ContinuousComposer` generates bounded musical segments while preserving the state needed for the next segment. It uses the primary symbolic composition model at 960 ticks per quarter note and the existing `MarkovModel` implementation for section and harmonic decisions.

The generator is deterministic for a fixed configuration, engine implementation and Python random-state implementation. A checkpoint captures the generator state after a segment so a restored instance can generate the same next events as an uninterrupted instance.

## CLI

Generate a continuous composition in bounded segments:

```bash
suno-music-maker compose continuous \
  --style neo_soul --tempo 82 --key C --mode natural_minor \
  --seed 20261220 --segment-bars 8 --segments 8 \
  --output continuous.mid
```

The command writes a JSON sidecar checkpoint by default:

```
continuous.mid.state.json
```

Override the sidecar path with `--state composition-state.json`.

Validate and rewrite a checkpoint atomically:

```bash
suno-music-maker compose checkpoint --state composition-state.json
```

Resume and generate another bounded group of segments:

```bash
suno-music-maker compose resume \
  --state composition-state.json --segments 16 \
  --segment-bars 8 --output resumed.mid
```

Inspect checkpoint metadata without printing the RNG's internal state:

```bash
suno-music-maker compose inspect-state --state composition-state.json
```

Evaluate or inspect the exported MIDI using the existing commands:

```bash
suno-music-maker compose evaluate --input continuous.mid
suno-music-maker compose inspect --input continuous.mid
```

## Current generator model

- Macro level: a Markov section-transition model selects intro, verse, pre-chorus, chorus, bridge, final chorus, outro and vamp sections.
- Harmony level: a Markov model selects scale degrees; the selected key/mode and existing style profile determine chord quality.
- Motif level: a bounded motif interval sequence is transformed through a register-constrained melodic walk.
- Arrangement level: the same global composition state coordinates piano, electric piano, bass, guitar, pads, lead, drums and percussion.
- Section energy and density influence note activity and velocity.
- Tempo may evolve in small bounded steps at section boundaries.
- Each segment has a configurable event limit. The engine does not retain the full historical MIDI event list in memory.

The current macro and harmony transition tables are built-in authored sequences. The current lead motif generator is not yet a corpus-trained micro-Markov model for note durations, rhythm and instrumental patterns. These are explicit future integration gates, not hidden capabilities.

## State and checkpoint format

Schema: `smm.composition-state.v1`.

The JSON checkpoint stores:
- Master seed and current global tick/bar.
- Current section, chord, key, mode, tempo and groove context.
- Active motifs and instrument state.
- Markov model identifiers and bounded transition history.
- Arrangement configuration and configuration hash.
- Random generator state needed for exact continuation.
- Pending-event field reserved for event schedulers.

The checkpoint is data-only JSON. No pickle or executable object deserialization is used. Validation enforces:
- Maximum checkpoint size: 8 MiB.
- Maximum nested collection size: 100,000 entries.
- Maximum nesting depth: 32.
- Exact schema field set and schema version.
- Finite numeric values.
- Regular non-symlink checkpoint files.
- Atomic replacement when writing a checkpoint.

A restored checkpoint must use the same composition configuration. Configuration mismatch is rejected.

## Deterministic continuation test

The test suite generates 64 bars in 8-bar segments. It compares:
1. An uninterrupted eight-segment generation.
2. Four segments (32 bars), JSON checkpoint, state reload, then four more segments (32 bars).

It compares segment fingerprints and actual note, chord, section and tempo event records, then compares the final random-generator state. The test does not compare only MIDI file sizes.

## MIDI continuation semantics

A checkpoint stores the continuation state, not all MIDI events already emitted. A resumed MIDI file therefore contains only newly generated continuation events at their original global tick positions. It is not a reconstruction of the complete earlier arrangement. To produce one complete historical MIDI file, the earlier segment MIDI data must be retained and combined with the continuation output.

## Limits and boundaries

- One generated segment: 1–256 bars.
- Finite assembly: 1–512 bars.
- Default segment size: 8 bars.
- Default per-segment event limit: 100,000.
- Default style: neo-soul, but style is configurable.
- Current key and mode remain fixed for a composition. Key/mode modulation is not yet implemented.
- The current generator accepts one time signature per composition. The timing module supports mapping and conversion across signature changes, but multi-meter generation/export is not yet integrated.
- The current Markov hierarchy covers macro section transitions and harmony. Trained micro-models for rhythm, duration, chord substitutions and instrument patterns remain future work.
- No performance or memory benchmark is claimed until measured with hardware, OS, Python version, commands and raw output recorded.
