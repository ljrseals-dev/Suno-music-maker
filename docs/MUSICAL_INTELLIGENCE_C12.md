# SMM-02-R2-C12 musical intelligence

## Scope and dependency

C12 is a dependent tranche. Its feature branch is based on the exact C11 PR #6 head
and its pull request must target the C11 feature branch, not `main`. C11 remains
open, draft and unmerged. Do not merge either tranche without explicit authorization.

## Current implementation in this tranche

- `composition.intelligence.RhythmTokenizer` maps note events to bar-relative
  integer-grid tokens. Tokens contain onset, duration, velocity bucket and
  articulation; MIDI byte encodings are not used as model vocabulary.
- `RhythmModel` trains a variable-order Markov model with additive smoothing,
  backoff and temperature sampling. The serialized representation is JSON.
- `DurationModel` trains bounded empirical duration histograms by instrument
  name and samples positive durations deterministically from an explicit seed.
- The continuous composer can consume both trained models. Model fingerprints are
  stored in composition state and mismatched model files are rejected on restore.
  Rhythm tokens determine lead onset/duration patterns; the duration model predicts
  lead-note lengths within the current bar boundary.
- `training_intelligence` adapts the existing MIDI corpus records to both
  models. Training reports retain the source-file SHA-256 hashes produced by
  the existing corpus reader.
- Harmonic helpers provide explicit substitution candidates, deterministic
  bounded voice-leading search and validated modulation-plan records.
- Motif helpers implement inversion, retrograde, augmentation, diminution
  and fragmentation.
- Objective event metrics explicitly disclaim subjective musical quality.
- CLI operations train and inspect rhythm and duration models.

## Model and security boundaries

Model files use `smm.rhythm-model.v1` and `smm.duration-model.v1`.
Files are bounded to 16 MiB, must be regular non-symlink files, and are parsed
as UTF-8 JSON. Model saves refuse to overwrite an existing file. Model
fingerprints are SHA-256 over canonical JSON.

No pickle, PyTorch archive or executable model deserialization is used.
Training data is untrusted input and passes through the existing bounded MIDI
reader. The rhythm model limits vocabulary and transition counts. Duration
bins, counts, instrument names and prediction ranges are validated.

## Explicit limitations

This tranche does not yet claim that the continuous composer consumes trained
rhythm or duration models. The training adapters currently train from the
corpus reader's bar-relative onset and duration sequences; they do not perform
expressive beat tracking, swing inference or polyphonic voice separation.

The harmonic helpers produce substitution candidates, deterministic voicing plans
and validated modulation plans, but the current continuous composition path has
not yet been changed to schedule modulation events, export key-signature changes
or use globally optimized voicings for every instrument. The modulation planner is
a deterministic planning utility, not evidence that a generated song has modulated.

The current motif transformation helpers are standalone and are not yet
connected to a persistent multi-motif identity graph in the segment scheduler.
Instrument-specific learned Markov models, macro-form training, complete
C11 checkpoint migration to a new schema, 128-bar uninterrupted-vs-resumed
parity, complete MIDI reconstruction after resume, and hardware performance
benchmarks remain outstanding gates.

## CLI

Train from a local MIDI directory:

```bash
suno-music-maker models train-rhythm --input training-midi/ --order 3 \
  --output models/neo-soul-rhythm.json --style neo_soul
suno-music-maker models train-duration --input training-midi/ \
  --output models/neo-soul-duration.json
```

Inspect a trained model:

```bash
suno-music-maker models inspect-rhythm --input models/neo-soul-rhythm.json
suno-music-maker models inspect-duration --input models/neo-soul-duration.json
```

Training output includes model fingerprints and source hashes. A model is
considered trained only when a real corpus has been ingested and the command
has successfully written the model. No bundled or synthetic model is described
as corpus-trained.

## Verification status

Latest C12 head: `dece90fb8fd24eb30b4cc4e808725634232213d1`.

GitHub Actions run `50673278572` completed successfully on Python 3.10 and
3.12. Both jobs passed compileall, all 74 unit tests, CLI compile smoke test,
audio DSP and music-analysis CLI smoke tests, toolchain/model-registry checks,
symbolic composition/MIDI corpus end-to-end tests including rhythm/duration
training and model-conditioned continuous generation, and wheel build.

The 128-bar uninterrupted-versus-32+32+64 checkpoint test and C11 additive
checkpoint migration test passed on both Python versions. Exact unit-test
summaries: Python 3.10 `Ran 74 tests in 6.071s`; Python 3.12
`Ran 74 tests in 3.283s`.

Local clone/test execution was NOT RUN because this execution environment could
not resolve github.com. No real external MIDI corpus was present or trained
during this tranche; CI used a generated MIDI fixture for CLI integration
smoke coverage only. External-corpus training, model quality evaluation,
subjective listening tests and hardware performance benchmarks remain NOT RUN.

## Research repository compatibility matrix

The following records were inspected for this tranche. Heads are the observed
`main` tree SHAs; source reuse is deliberately conservative.

| Repository | Observed head | Relevant capability | Compatibility / decision |
|---|---|---|---|
| `ljrseals-dev/Markov` | `66a3fa39adcaa3a396159b1a0461907ac3056c56` | Markov-chain theory manuscript and cover | Manuscript is all-rights-reserved; research reference only. No manuscript text or artwork reused. |
| `ljrseals-dev/midi-markov` | `3d1f24fb047ee53899e660e318370836bd207037` | Macro structure, micro pitch generation, separate rhythm layer, seeded generation, evaluation | MIT; service uses FastAPI/arq/Redis and NumPy in the inspected implementation. Concepts reviewed; no runtime dependency or code vendoring. |
| `ljrseals-dev/markov-music` | `dc2d6eab28c619297279c5713903757a87dbd538` | Standard-library Markov primitives, higher-order contexts, smoothing and analysis | MIT; strongest conceptual fit. Existing primary MarkovModel retained to avoid duplicate implementations; no wholesale source copied. |
| `ljrseals-dev/R-B-Neo-Soul-Markov-Generator` | `282a72b276c9cd56de2a64aefafd1bebd0bf2da8` | Separate pitch/duration chains, temperature, backoff and R&B scoring | MIT; implementation imports NumPy/SciPy and optional mido. Synthetic seed and reported scores are not treated as trained-style evidence. Concepts only. |
| `ljrseals-dev/gm-helpers` | `9ed099326b4d9950cd3d9d09a422412e08279ad8` | Pure-Python rhythm, voicing, voice-leading, harmony, GM drums and MIDI helpers | MIT; broad single-file catalogue. Relevant algorithms are independently implemented against the primary engine's 960-PPQ records; no wholesale vendoring. |
| `ljrseals-dev/endless-engine` | `9984f041fe3341102871755c278a0ff5ff435ee2` | Seeded continuous tick/song stream, forms and diatonic Markov harmony | Root LICENSE is MIT and is authoritative for repository-level reuse. The earlier C11 integration independently implemented concepts; this tranche does not copy upstream code. |

The current implementation is dependency-free and does not import any of the
research repositories. File-level notices and third-party assets remain subject
to review before any future source-level reuse.
