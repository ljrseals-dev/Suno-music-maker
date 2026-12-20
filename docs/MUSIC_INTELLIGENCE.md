# Music intelligence baseline

This milestone adds a dependency-free deterministic analysis baseline in
`suno_music_maker.music_analysis`. It consumes the existing `AudioBuffer` and
WAV decoder; it does not introduce a second audio representation.

## CLI

```bash
suno-music-maker music analyze input.wav
suno-music-maker music tempo input.wav --min-bpm 50 --max-bpm 200
suno-music-maker music beats input.wav
suno-music-maker music key input.wav
suno-music-maker music pitch input.wav --frame-size 2048 --hop-size 512
suno-music-maker music notes input.wav
suno-music-maker music chords input.wav
suno-music-maker music melody input.wav
suno-music-maker music structure input.wav
suno-music-maker music features input.wav
suno-music-maker music similarity reference.wav target.wav
```

Commands emit JSON with algorithm identity, parameters/provenance and limitations.
They read PCM WAV through the existing audio DSP module.

## Algorithms currently implemented

- Energy-rise and positive spectral-flux onset strength with local-peak selection.
- Onset-strength autocorrelation tempo candidates, with explicit half/double-time caveat.
- Uniform beat-grid hypothesis anchored to a detected onset; it is not expressive beat tracking.
- FFT-bin chroma aggregation and major/minor key-profile correlation.
- Frame autocorrelation monophonic fundamental-frequency estimate.
- Frame-quantized note-run extraction from pitch estimates.
- Chroma-template chord hypotheses for common triad, suspended and seventh qualities.
- Monophonic melody interval/contour summaries.
- Frame-level RMS, spectral centroid, spectral rolloff and zero-crossing descriptors.
- Fixed-window chroma recurrence and neutral section windows.
- Aggregate chroma cosine comparison for two audio files.

## Interpretation and limitations

These are transparent signal-processing baselines, not a trained music understanding model.
Tempo confidence is a peak-separation heuristic, not a calibrated probability. Key output
is a profile-correlation hypothesis and can be ambiguous, especially for relative keys,
modal music, percussion-heavy material and short clips. Chroma folds FFT energy to the
nearest pitch class without harmonic/percussive separation. Pitch tracking is monophonic,
can make octave errors on harmonic-rich audio, and is not polyphonic transcription.
Note boundaries are quantized to analysis frames; velocity is left unset because no
calibrated amplitude-to-MIDI mapping is defined.

Chord labels are nearest-template hypotheses; inversions are not distinguished and bass notes are not estimated. Melody analysis follows the monophonic pitch tracker. Feature vectors are signal descriptors. Section analysis uses fixed four-second chroma windows and recurrence; it does not calculate a full self-similarity matrix or infer formal labels. Similarity is aggregate chroma cosine and ignores timing, arrangement, timbre and production.

The beat grid is uniform and does not infer downbeats, meter or expressive timing.
Instrument, genre and tag classification, learned embeddings, chord transcription,
polyphonic note transcription, section labelling and model-based predictions are not
implemented by this baseline. No MusicNN checkpoint is loaded. The registry's MusicNN
entry remains disabled pending license, safe-format, architecture, preprocessing,
forward-pass and labelled-evaluation verification.

## Reproducibility

All algorithms are deterministic for the same decoded samples and parameters. Tests
use generated fixtures with known signal properties; synthetic fixture results do not
establish accuracy on arbitrary commercial recordings. Human-verified annotations must
remain separate from algorithmic hypotheses.

## MSD MusicNN integration reconnaissance

The configured upstream `ljrseals-dev/MSD_musicnn_optimized` README describes a
PyTorch `torch.save` state-dict archive containing a pickle metadata stream and
tensor storages. It documents a 75-key, 50-tag standard MusicNN architecture,
96-bin log-mel input, 16 kHz mono preprocessing, 512-point STFT, 256-sample hop,
and approximately three-second patches. These are upstream self-reported
specifications, not independently reproduced inference results.

The upstream README explicitly says forward-pass/reference parity has not been
run. Its `musicnn_msd.py` loader calls `torch.load(path, map_location="cpu")`
without an explicit restricted `weights_only=True` policy. Its `check_keys.py`
uses a custom pickle unpickler for structural inspection. Neither script is
executed by this project against an untrusted checkpoint. Do not use ordinary
pickle deserialization as a model verification shortcut.

The upstream repository contains an MIT LICENSE for its repository code, but
its README states that original upstream code and weight license terms apply
and that it does not grant or assert a license for those weights. Therefore
the checkpoint's redistribution/usage rights remain unresolved. The local
registry entry remains disabled. No checkpoint was downloaded, loaded, or
forward-run; tensor parity, labelled evaluation and benchmark status remain
unverified.
