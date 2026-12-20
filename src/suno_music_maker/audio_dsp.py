"""Deterministic, dependency-free PCM WAV processing primitives.

Samples are normalized floating-point values in interleaved channel order.
The module deliberately supports uncompressed integer PCM WAV only.
"""
from __future__ import annotations

from dataclasses import dataclass
import cmath
import math
import os
from pathlib import Path
import struct
import wave
from typing import Iterable

MAX_AUDIO_BYTES = 512 * 1024 * 1024
MAX_CHANNELS = 32
SUPPORTED_WIDTHS = (1, 2, 3, 4)


@dataclass(frozen=True)
class AudioBuffer:
    sample_rate: int
    channels: int
    samples: tuple[float, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.sample_rate, int) or self.sample_rate <= 0:
            raise ValueError("sample_rate must be a positive integer")
        if not isinstance(self.channels, int) or not 1 <= self.channels <= MAX_CHANNELS:
            raise ValueError(f"channels must be between 1 and {MAX_CHANNELS}")
        if len(self.samples) % self.channels:
            raise ValueError("interleaved sample count must be divisible by channels")
        if any(not math.isfinite(x) for x in self.samples):
            raise ValueError("audio samples must be finite")

    @property
    def frames(self) -> int:
        return len(self.samples) // self.channels

    @property
    def duration_seconds(self) -> float:
        return self.frames / self.sample_rate


def _regular_file(path: str | Path) -> Path:
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("audio path must be a regular, non-symlink file")
    if target.stat().st_size > MAX_AUDIO_BYTES:
        raise ValueError("audio file exceeds the 512 MiB safety limit")
    return target


def _decode_pcm(raw: bytes, width: int) -> tuple[float, ...]:
    if width == 1:
        return tuple((value - 128) / 128.0 for value in raw)
    if width == 2:
        count = len(raw) // 2
        return tuple(value / 32768.0 for (value,) in struct.iter_unpack("<h", raw[:count * 2]))
    if width == 3:
        values = []
        for offset in range(0, len(raw), 3):
            value = int.from_bytes(raw[offset:offset + 3], "little", signed=False)
            if value & 0x800000:
                value -= 1 << 24
            values.append(value / 8388608.0)
        return tuple(values)
    if width == 4:
        count = len(raw) // 4
        return tuple(value / 2147483648.0 for (value,) in struct.iter_unpack("<i", raw[:count * 4]))
    raise ValueError("unsupported PCM sample width")


def read_wav(path: str | Path) -> AudioBuffer:
    target = _regular_file(path)
    try:
        with wave.open(str(target), "rb") as wav:
            if wav.getcomptype() != "NONE":
                raise ValueError("only uncompressed PCM WAV is supported")
            channels, rate, frames, width = (wav.getnchannels(), wav.getframerate(),
                                               wav.getnframes(), wav.getsampwidth())
            if not 1 <= channels <= MAX_CHANNELS or rate <= 0 or frames <= 0:
                raise ValueError("invalid or unsupported WAV metadata")
            if width not in SUPPORTED_WIDTHS:
                raise ValueError("PCM WAV sample width must be 8, 16, 24 or 32 bits")
            raw = wav.readframes(frames)
            expected = frames * channels * width
            if len(raw) != expected:
                raise ValueError("truncated WAV frame data")
            return AudioBuffer(rate, channels, _decode_pcm(raw, width))
    except (wave.Error, EOFError, OSError) as exc:
        raise ValueError(f"invalid WAV file: {exc}") from exc


def inspect_audio(audio: AudioBuffer) -> dict:
    return {
        "format": "pcm-f32-in-memory",
        "sample_rate": audio.sample_rate,
        "channels": audio.channels,
        "frames": audio.frames,
        "duration_seconds": audio.duration_seconds,
        "peak": peak_level(audio),
        "rms": rms_level(audio),
        "clipped_samples": clipping_count(audio),
    }


def peak_level(audio: AudioBuffer) -> float:
    return max((abs(x) for x in audio.samples), default=0.0)


def rms_level(audio: AudioBuffer) -> float:
    if not audio.samples:
        return 0.0
    return math.sqrt(sum(x * x for x in audio.samples) / len(audio.samples))


def clipping_count(audio: AudioBuffer, threshold: float = 1.0) -> int:
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("threshold must be positive and finite")
    return sum(abs(x) >= threshold for x in audio.samples)


def gain(audio: AudioBuffer, decibels: float) -> AudioBuffer:
    if not math.isfinite(decibels):
        raise ValueError("gain must be finite")
    factor = 10.0 ** (decibels / 20.0)
    return AudioBuffer(audio.sample_rate, audio.channels, tuple(x * factor for x in audio.samples))


def normalize_peak(audio: AudioBuffer, target_dbfs: float = -1.0) -> AudioBuffer:
    if not math.isfinite(target_dbfs) or target_dbfs > 0:
        raise ValueError("target_dbfs must be finite and no greater than 0")
    current = peak_level(audio)
    if current == 0:
        return audio
    target = 10.0 ** (target_dbfs / 20.0)
    factor = target / current
    return AudioBuffer(audio.sample_rate, audio.channels, tuple(x * factor for x in audio.samples))


def convert_channels(audio: AudioBuffer, channels: int) -> AudioBuffer:
    if channels not in (1, 2):
        raise ValueError("output channels must be mono (1) or stereo (2)")
    if audio.channels == channels:
        return audio
    frames = []
    for index in range(audio.frames):
        frame = audio.samples[index * audio.channels:(index + 1) * audio.channels]
        if channels == 1:
            frames.append(sum(frame) / len(frame))
        elif audio.channels == 1:
            frames.extend((frame[0], frame[0]))
        else:
            frames.extend((sum(frame[0::2]) / len(frame[0::2]),
                           sum(frame[1::2]) / len(frame[1::2])))
    return AudioBuffer(audio.sample_rate, channels, tuple(frames))


def resample(audio: AudioBuffer, sample_rate: int) -> AudioBuffer:
    if not isinstance(sample_rate, int) or sample_rate <= 0:
        raise ValueError("sample_rate must be a positive integer")
    if sample_rate == audio.sample_rate:
        return audio
    output_frames = max(1, round(audio.frames * sample_rate / audio.sample_rate))
    output = []
    for out_index in range(output_frames):
        position = out_index * audio.sample_rate / sample_rate
        left = min(int(position), audio.frames - 1)
        right = min(left + 1, audio.frames - 1)
        fraction = position - left
        for channel in range(audio.channels):
            a = audio.samples[left * audio.channels + channel]
            b = audio.samples[right * audio.channels + channel]
            output.append(a + (b - a) * fraction)
    return AudioBuffer(sample_rate, audio.channels, tuple(output))


def trim(audio: AudioBuffer, start_seconds: float = 0.0,
         end_seconds: float | None = None) -> AudioBuffer:
    end = audio.duration_seconds if end_seconds is None else end_seconds
    if not math.isfinite(start_seconds) or not math.isfinite(end):
        raise ValueError("trim boundaries must be finite")
    if start_seconds < 0 or end <= start_seconds or end > audio.duration_seconds:
        raise ValueError("trim range must satisfy 0 <= start < end <= duration")
    first = min(audio.frames, round(start_seconds * audio.sample_rate))
    last = min(audio.frames, round(end * audio.sample_rate))
    if last <= first:
        raise ValueError("trim range contains no complete frames")
    return AudioBuffer(audio.sample_rate, audio.channels,
                       audio.samples[first * audio.channels:last * audio.channels])


def fade(audio: AudioBuffer, *, fade_in_seconds: float = 0.0,
         fade_out_seconds: float = 0.0) -> AudioBuffer:
    for value in (fade_in_seconds, fade_out_seconds):
        if not math.isfinite(value) or value < 0 or value > audio.duration_seconds:
            raise ValueError("fade durations must be within the audio duration")
    in_frames = round(fade_in_seconds * audio.sample_rate)
    out_frames = round(fade_out_seconds * audio.sample_rate)
    if in_frames + out_frames > audio.frames:
        raise ValueError("fade-in and fade-out regions overlap")
    result = list(audio.samples)
    for frame in range(in_frames):
        factor = (frame / max(1, in_frames - 1)) if in_frames > 1 else 0.0
        for channel in range(audio.channels):
            result[frame * audio.channels + channel] *= factor
    for offset in range(out_frames):
        frame = audio.frames - out_frames + offset
        factor = ((out_frames - 1 - offset) / max(1, out_frames - 1)) if out_frames > 1 else 0.0
        for channel in range(audio.channels):
            result[frame * audio.channels + channel] *= factor
    return AudioBuffer(audio.sample_rate, audio.channels, tuple(result))


def crossfade(first: AudioBuffer, second: AudioBuffer, duration_seconds: float) -> AudioBuffer:
    if first.sample_rate != second.sample_rate or first.channels != second.channels:
        raise ValueError("crossfade inputs must have matching sample rates and channels")
    if not math.isfinite(duration_seconds) or duration_seconds <= 0:
        raise ValueError("crossfade duration must be positive and finite")
    frames = round(duration_seconds * first.sample_rate)
    if frames < 1 or frames > min(first.frames, second.frames):
        raise ValueError("crossfade duration exceeds an input")
    output = list(first.samples[:-frames * first.channels])
    for frame in range(frames):
        t = (frame + 1) / (frames + 1)
        for channel in range(first.channels):
            a = first.samples[(first.frames - frames + frame) * first.channels + channel]
            b = second.samples[frame * second.channels + channel]
            output.append(a * (1.0 - t) + b * t)
    output.extend(second.samples[frames * second.channels:])
    return AudioBuffer(first.sample_rate, first.channels, tuple(output))


def segment(audio: AudioBuffer, segment_seconds: float, *,
            overlap_seconds: float = 0.0) -> tuple[AudioBuffer, ...]:
    """Split audio into deterministic fixed-duration chunks, retaining a final partial chunk."""
    if not math.isfinite(segment_seconds) or segment_seconds <= 0:
        raise ValueError("segment_seconds must be positive and finite")
    if not math.isfinite(overlap_seconds) or overlap_seconds < 0:
        raise ValueError("overlap_seconds must be non-negative and finite")
    segment_frames = round(segment_seconds * audio.sample_rate)
    overlap_frames = round(overlap_seconds * audio.sample_rate)
    if segment_frames < 1 or overlap_frames >= segment_frames:
        raise ValueError("segment must contain frames and overlap must be shorter than segment")
    hop_frames = segment_frames - overlap_frames
    chunks = []
    for start in range(0, audio.frames, hop_frames):
        end = min(audio.frames, start + segment_frames)
        samples = audio.samples[start * audio.channels:end * audio.channels]
        if samples:
            chunks.append(AudioBuffer(audio.sample_rate, audio.channels, samples))
        if end == audio.frames:
            break
    return tuple(chunks)


def detect_silence(audio: AudioBuffer, *, threshold_dbfs: float = -60.0,
                   min_duration_seconds: float = 0.1) -> list[dict[str, float]]:
    if not math.isfinite(threshold_dbfs) or threshold_dbfs > 0:
        raise ValueError("threshold_dbfs must be finite and <= 0")
    if not math.isfinite(min_duration_seconds) or min_duration_seconds < 0:
        raise ValueError("min_duration_seconds must be non-negative and finite")
    threshold = 10.0 ** (threshold_dbfs / 20.0)
    minimum = math.ceil(min_duration_seconds * audio.sample_rate)
    regions, start = [], None
    for frame in range(audio.frames):
        values = audio.samples[frame * audio.channels:(frame + 1) * audio.channels]
        silent = max(map(abs, values), default=0.0) <= threshold
        if silent and start is None:
            start = frame
        elif not silent and start is not None:
            if frame - start >= minimum:
                regions.append({"start_seconds": start / audio.sample_rate,
                                "end_seconds": frame / audio.sample_rate})
            start = None
    if start is not None and audio.frames - start >= minimum:
        regions.append({"start_seconds": start / audio.sample_rate,
                        "end_seconds": audio.duration_seconds})
    return regions


def window_values(size: int, kind: str = "hann") -> tuple[float, ...]:
    if size < 1:
        raise ValueError("window size must be positive")
    if kind == "rectangular":
        return (1.0,) * size
    if kind not in {"hann", "hamming"}:
        raise ValueError("window must be rectangular, hann or hamming")
    if size == 1:
        return (1.0,)
    if kind == "hann":
        return tuple(0.5 - 0.5 * math.cos(2 * math.pi * i / (size - 1)) for i in range(size))
    return tuple(0.54 - 0.46 * math.cos(2 * math.pi * i / (size - 1)) for i in range(size))


def fft(samples: Iterable[float]) -> tuple[complex, ...]:
    values = [complex(x) for x in samples]
    size = len(values)
    if size < 1 or size & (size - 1):
        raise ValueError("FFT input length must be a positive power of two")
    j = 0
    for i in range(1, size):
        bit = size >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            values[i], values[j] = values[j], values[i]
    length = 2
    while length <= size:
        root = cmath.exp(-2j * math.pi / length)
        for start in range(0, size, length):
            factor = 1 + 0j
            half = length // 2
            for offset in range(half):
                even = values[start + offset]
                odd = factor * values[start + offset + half]
                values[start + offset] = even + odd
                values[start + offset + half] = even - odd
                factor *= root
        length *= 2
    return tuple(values)


def frequency_analysis(audio: AudioBuffer, *, frame_size: int = 2048) -> dict:
    if frame_size < 2 or frame_size & (frame_size - 1):
        raise ValueError("frame_size must be a power of two >= 2")
    if audio.frames < frame_size:
        raise ValueError("audio is shorter than frame_size")
    mono = convert_channels(audio, 1)
    start = (mono.frames - frame_size) // 2
    window = window_values(frame_size, "hann")
    spectrum = fft(mono.samples[start:start + frame_size][i] * window[i]
                   for i in range(frame_size))
    magnitudes = [abs(value) for value in spectrum[:frame_size // 2 + 1]]
    peak_bin = max(range(1, len(magnitudes)), key=magnitudes.__getitem__)
    return {
        "frame_size": frame_size,
        "peak_frequency_hz": peak_bin * audio.sample_rate / frame_size,
        "bins": [{"frequency_hz": i * audio.sample_rate / frame_size,
                  "magnitude": magnitudes[i]} for i in range(len(magnitudes))],
        "algorithm": "radix2-cooley-tukey-fft+hann",
        "confidence": None,
        "limitations": "Single centered frame; peak-bin estimate is not pitch tracking.",
    }


def spectrogram(audio: AudioBuffer, *, frame_size: int = 1024,
                hop_size: int = 256) -> dict:
    if frame_size < 2 or frame_size & (frame_size - 1):
        raise ValueError("frame_size must be a power of two >= 2")
    if not isinstance(hop_size, int) or hop_size < 1:
        raise ValueError("hop_size must be positive")
    if audio.frames < frame_size:
        raise ValueError("audio is shorter than frame_size")
    mono = convert_channels(audio, 1)
    window = window_values(frame_size, "hann")
    frames = []
    for start in range(0, mono.frames - frame_size + 1, hop_size):
        spectrum = fft(mono.samples[start + i] * window[i] for i in range(frame_size))
        frames.append([abs(value) for value in spectrum[:frame_size // 2 + 1]])
    return {"sample_rate": audio.sample_rate, "frame_size": frame_size,
            "hop_size": hop_size, "frames": frames,
            "algorithm": "radix2-cooley-tukey-fft+hann"}


def equalize_one_pole(audio: AudioBuffer, *, cutoff_hz: float,
                      mode: str = "lowpass") -> AudioBuffer:
    if not math.isfinite(cutoff_hz) or not 0 < cutoff_hz < audio.sample_rate / 2:
        raise ValueError("cutoff_hz must be between 0 and Nyquist")
    if mode not in {"lowpass", "highpass"}:
        raise ValueError("mode must be lowpass or highpass")
    alpha = math.exp(-2.0 * math.pi * cutoff_hz / audio.sample_rate)
    output = []
    previous_x = [0.0] * audio.channels
    previous_y = [0.0] * audio.channels
    for frame in range(audio.frames):
        for channel in range(audio.channels):
            x = audio.samples[frame * audio.channels + channel]
            low = (1.0 - alpha) * x + alpha * previous_y[channel]
            y = low if mode == "lowpass" else x - low
            previous_x[channel], previous_y[channel] = x, low
            output.append(y)
    return AudioBuffer(audio.sample_rate, audio.channels, tuple(output))


def dynamic_range_db(audio: AudioBuffer, *, window_seconds: float = 0.05) -> dict:
    if not math.isfinite(window_seconds) or window_seconds <= 0:
        raise ValueError("window_seconds must be positive and finite")
    window_frames = max(1, round(window_seconds * audio.sample_rate))
    levels = []
    for start in range(0, audio.frames, window_frames):
        chunk = audio.samples[start * audio.channels:
                              min(audio.frames, start + window_frames) * audio.channels]
        level = math.sqrt(sum(x * x for x in chunk) / len(chunk)) if chunk else 0.0
        if level > 0:
            levels.append(20.0 * math.log10(level))
    return {"window_seconds": window_seconds,
            "max_window_rms_dbfs": max(levels) if levels else None,
            "min_nonzero_window_rms_dbfs": min(levels) if levels else None,
            "range_db": max(levels) - min(levels) if levels else None,
            "algorithm": "windowed-rms-range",
            "limitations": "Not a standardized loudness or crest-factor measurement."}


def write_wav(audio: AudioBuffer, path: str | Path, *, sample_width: int = 2) -> Path:
    if sample_width not in SUPPORTED_WIDTHS:
        raise ValueError("sample_width must be 1, 2, 3 or 4 bytes")
    target = Path(path)
    if target.exists() and target.is_symlink():
        raise ValueError("refusing to overwrite a symlink")
    target.parent.mkdir(parents=True, exist_ok=True)
    scale = 1 << (8 * sample_width - 1)
    encoded = bytearray()
    for sample in audio.samples:
        value = max(-1.0, min(1.0, sample))
        integer = max(-scale, min(scale - 1, round(value * scale)))
        if sample_width == 1:
            encoded.append(max(0, min(255, integer + 128)))
        else:
            encoded.extend(integer.to_bytes(sample_width, "little", signed=True))
    temp = target.with_name(target.name + ".tmp")
    try:
        with wave.open(str(temp), "wb") as wav:
            wav.setnchannels(audio.channels)
            wav.setsampwidth(sample_width)
            wav.setframerate(audio.sample_rate)
            wav.writeframes(bytes(encoded))
        os.replace(temp, target)
    finally:
        if temp.exists():
            temp.unlink()
    return target
