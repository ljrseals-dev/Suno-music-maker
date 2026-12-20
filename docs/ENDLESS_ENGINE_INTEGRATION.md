# SMM-02-R2-C11 — Endless Engine integration audit

**Audit target:** `ljrseals-dev/endless-engine`  
**Observed upstream default-branch head:** `9984f041fe3341102871755c278a0ff5ff435ee2`  
**Primary integration base:** PR #5 head `0fcb1cf5f4438cc801029e168a515e8b456b5329`  
**Primary timing resolution:** 960 ticks per quarter note

## 1. License and provenance

The repository-level `LICENSE` is the authoritative license record for this integration. Its text is MIT and identifies:

```
Copyright (c) 2026 Lewis James Seals Jr
```

The MIT permission notice requires retaining the copyright and permission notice in copies or substantial portions of the Software.

The repository also contains `LICENSE_1.1`, another MIT text with a different copyright line (`Copyright © 2026 Lewis Seals and Sexyy Redd`). The README has a top-level “All rights reserved” notice and a footer that calls the project “Public domain / CC0.” Those README statements conflict with one another and with the root LICENSE. The Technical Manual separately states that the engine has no persistence. This tranche follows the root LICENSE for repository-level licensing, preserves the upstream notice in this audit, and does not infer that the conflicting README language overrides it. File-level notices and third-party materials must still be checked before any future direct reuse.

**Reuse classification in the current implementation:**

- Directly reused upstream source: none.
- Modified upstream source: none.
- Independently implemented: timing primitives, JSON checkpoint state, segment composer, macro/harmony Markov coordination, arrangement event generation and CLI operations.
- Research-derived concepts: immutable tick/event records, seeded stream generation, section streams, weighted Markov harmony, pitch-class set ideas and the separation of generation from output sinks.

No upstream Python file was copied or vendored in this tranche. The current implementation uses the primary repository's existing `MarkovModel`, `CompositionConfig`, `NoteEvent`, `ChordEvent`, `Section`, `Track`, `Song` and MIDI writer interfaces.

## 2. Upstream source inventory

| Path | Role | Audit finding |
|---|---|---|
| `Endless_Engine.py` | Main engine | Standard-library-only deterministic section stream |
| `Full Song Example.py` | MIDI arranger example | Five-track bass/drums/pad/lead/arp example and standalone SMF writer |
| `README.md` | Public API and usage | Documents 480 ticks/quarter, Markov harmony and CC0 wording |
| `Technical Manual.md` | Internal architecture reference | Documents state machine, RNG draw order, no persistence and performance claims |
| `LICENSE` | Root license | MIT; authoritative for repository-level licensing |
| `LICENSE_1.1` | Additional license text | MIT text with a different copyright line; retained as a provenance discrepancy |

### Dependencies

The engine imports only Python standard-library modules: `math`, `random`, `dataclasses`, `enum` and `typing`. The example uses standard-library `random`, `struct`, `sys`, `dataclasses` and `typing`, plus the local engine module. No third-party runtime dependency is required by the inspected source.

### Timing and event model

- Upstream constants: 480 ticks per beat, four beats per bar, 1,920 ticks per 4/4 bar.
- Primary Suno Music Maker representation: 960 ticks per quarter note.
- The integration preserves the primary 960-PPQ representation; it does not change the existing symbolic or MIDI resolution.
- Upstream `Tick` is an immutable section/rest/fade record. It contains song ID, section name, bar start, bar count, tempo, key, mode, chord pitch classes, interval vector, pitch-class histogram, energy, density, notes and a feature vector.
- Upstream `Note` is an immutable onset/duration/pitch/velocity/channel record.
- The example derives five MIDI parts from the upstream stream, but reads private song fields such as `_song_chords`; it is an example arranger, not a stable public serialization interface.

### Composition and randomness

- Six fixed forms (A–F) define section names, lengths and sway values.
- Harmony uses a weighted first-order Markov chain over seven diatonic scale degrees.
- Chords are composed once per song and sliced into sections.
- One `random.Random` instance drives form, key, mode, tempo and chord choices.
- The Technical Manual documents RNG draw order as part of reproducibility.
- The upstream engine keeps a Python section generator, RNG, mutable state and per-song chord tuple in memory.

### Source-level limitations found

1. The upstream public `resume()` starts a fresh song after dormancy; it does not restore an interrupted generator or serialize the in-progress song.
2. No public save/load/checkpoint format exists. The Technical Manual explicitly says there is no persistence and exact replay requires replaying from the seed.
3. The `_pick_form()` method filters `state.last_form`, but the inspected `_begin_next_song()` path does not call `_note_form()`. Therefore the documented form non-repetition guard is not established by that path.
4. The upstream form and meter assumptions are fixed in the engine; the example MIDI writer emits 4/4 metadata.
5. The README's stated “same seed ⇒ identical infinite stream” is a design claim; it is not a checkpoint/restore guarantee.
6. The Technical Manual's throughput and memory statements are upstream claims. They are not accepted as measurements for this integration because the inspected material does not provide reproducible hardware, Python version, command and raw output for the claimed figures.

## 3. Primary repository compatibility

PR #5 already established:

- `TICKS_PER_QUARTER = 960`.
- Typed symbolic `Song`, `Track`, `NoteEvent`, `ChordEvent`, `TempoEvent`, `TimeSignatureEvent` and `Section` records.
- Variable-order `MarkovModel` with additive smoothing, temperature and backoff.
- Independent seeded RNG streams in the finite `Composer`.
- Four-track finite composition and bounded SMF format 0/1 reading/writing.
- Existing `compose generate`, `progression`, `melody`, `bass`, `drums`, `arrangement`, `inspect`, `evaluate`, `train` and `models` commands.

The existing `checkpoint.py` is for verifying/loading the optional MSD MusicNN tensor checkpoint. It is not a composition checkpoint and is not reused for musical state.

## 4. C11 implementation currently on the feature branch

- `composition/timing.py`: integer tick/beat/bar/duration/range values, piecewise tempo conversion and variable time-signature conversion using rational arithmetic.
- `composition/state.py`: versioned JSON state, bounded schema validation, random.Random state restoration, symlink rejection and atomic file replacement. It does not use pickle.
- `composition/continuous.py`: bounded segment generation, macro section transitions, Markov harmony, persistent motif/instrument context, section-aware multi-instrument events and finite assembly.
- `cli.py`: `compose continuous`, `compose checkpoint`, `compose resume` and `compose inspect-state`.
- Tests: timing conversions, checkpoint validation, random-stream restoration, exact 64-bar split/resume event comparison, MIDI export/reopen and CLI checkpoint/resume workflow.

The segment generator keeps bounded transition history and returns each segment to the caller. It does not accumulate an unbounded in-memory song. Checkpoints preserve the state needed to generate the next segment; they do not store all earlier MIDI events. A resumed MIDI output therefore represents the continuation segment at its original global tick positions, not a reconstructed complete file containing all earlier segments.

## 5. Remaining work and evidence gates

The current implementation is an initial engineering tranche, not completion of SMM-02-R2-C11. The following remain open until implemented and verified:

- Complete the hierarchical macro/micro Markov model integration, including learned or explicitly supplied duration, rhythm and instrument-pattern models.
- Verify 64-bar uninterrupted versus 32+checkpoint+32 continuation on the final branch head and compare all symbolic event fields and final RNG state.
- Expand arrangement evolution, instrument entry/exit, key/mode changes and tempo-map MIDI export.
- Add resource-bound and malformed-state adversarial tests.
- Run all tests on Python 3.10 and 3.12 and retain exact final-head CI run IDs.
- Record reproducible performance and memory measurements with hardware, OS, Python version, commands and raw output.
- Re-audit every reused file and file-level notice before any future upstream code copying.

Do not treat upstream benchmark claims as this project's measured performance. Do not describe the C11 milestone as complete until all acceptance gates pass.
