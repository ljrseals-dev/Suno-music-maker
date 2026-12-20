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

The harmonic helpers produce candidates and voicing plans, but the current
continuous composition path has not yet been changed to schedule modulation
events, export key-signature changes or use globally optimized voicings for
every instrument. The modulation planner is a deterministic planning utility,
not evidence that a generated song has modulated.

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

The C12 tests added in `tests/test_musical_intelligence.py` are written but
have not been run in this execution. Python 3.10/3.12 CI for the C12 head is
therefore NOT RUN until GitHub Actions reports a run for the C12 head. No real
MIDI corpus was present in the repository tree inspected for this tranche, so
corpus training and model quality evaluation are NOT RUN.
