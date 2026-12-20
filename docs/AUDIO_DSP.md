# Audio DSP workbench

The core audio module is dependency-free and works offline. It reads uncompressed integer PCM WAV files (8-, 16-, 24- and 32-bit), converts samples to normalized floating-point values in memory, and exports WAV without modifying the input.

## Commands

```bash
suno-music-maker audio inspect input.wav
suno-music-maker audio analyze input.wav --frame-size 2048
suno-music-maker audio process input.wav output.wav \
  --trim-start 1.0 --trim-end 12.0 \
  --channels 2 --sample-rate 48000 \
  --gain-db -2 --normalize-peak-dbfs -1 \
  --fade-in 0.05 --fade-out 0.25
suno-music-maker audio process input.wav filtered.wav \
  --eq-mode lowpass --eq-cutoff-hz 12000
```

Use `suno-music-maker audio --help` and the subcommand help for all flags. Processing writes to a separate output path; it does not edit the source.

## Python API

The reusable functions are in `suno_music_maker.audio_dsp`:

- `read_wav`, `write_wav`, `inspect_audio`
- `peak_level`, `rms_level`, `clipping_count`
- `gain`, `normalize_peak`, `convert_channels`, `resample`
- `trim`, `segment`, `fade`, `crossfade`, `detect_silence`
- `window_values`, `fft`, `frequency_analysis`, `spectrogram`
- `equalize_one_pole`, `dynamic_range_db`

Example:

```python
from suno_music_maker.audio_dsp import read_wav, normalize_peak, fade, write_wav

audio = read_wav("input.wav")
processed = normalize_peak(audio, -1.0)
processed = fade(processed, fade_in_seconds=0.05, fade_out_seconds=0.2)
write_wav(processed, "output.wav", sample_width=2)
```

## Algorithms and limits

- Resampling uses deterministic linear interpolation. It is not a high-quality band-limited sample-rate converter and may alias when downsampling.
- FFT uses a radix-2 Cooley–Tukey transform; transform lengths must be powers of two.
- Frequency analysis uses one centered Hann-windowed frame and reports a peak-bin estimate, not a pitch track or a model prediction.
- Spectrogram output is a linear magnitude matrix, not a display-ready logarithmic/mel spectrogram.
- Equalization currently provides first-order one-pole low-pass and high-pass filters, not a parametric EQ.
- Dynamic range is a windowed RMS range estimate, not EBU R128, LUFS, crest factor, or a mastering-grade loudness measurement.
- Silence detection uses a peak threshold per frame; it is not voice activity detection.
- WAV support is limited to uncompressed integer PCM. Floating-point WAV, compressed WAV codecs, MP3, FLAC and other containers are not decoded by this core module.
- Output is clipped to the representable PCM range during encoding. Inspect clipping before export if preserving over-range intermediate samples matters.

All DSP operations are deterministic for identical inputs and parameters. The tests use synthetic PCM fixtures and verify numerical/boundary behavior; they do not establish subjective audio quality or performance on every recording.
