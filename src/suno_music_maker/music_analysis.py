"""Deterministic, dependency-free baseline music analysis.

Algorithms are transparent heuristics. Results are hypotheses, not authoritative
transcriptions; monophonic pitch tracking is not polyphonic transcription.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Any

from .audio_dsp import AudioBuffer, convert_channels, fft, window_values

ALGORITHM_VERSION = "0.1.0"
PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_MAJOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
_MINOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)


@dataclass(frozen=True)
class AnalysisFrame:
    time_seconds: float
    values: tuple[float, ...]


def _mono(audio: AudioBuffer) -> tuple[float, ...]:
    return convert_channels(audio, 1).samples


def _frames(samples: tuple[float, ...], size: int, hop: int) -> list[tuple[float, ...]]:
    if size < 8 or hop < 1:
        raise ValueError("frame_size must be >= 8 and hop_size must be positive")
    if len(samples) < size:
        raise ValueError("audio is shorter than the analysis frame")
    return [samples[start:start + size] for start in range(0, len(samples) - size + 1, hop)]


def _rms(frame: tuple[float, ...]) -> float:
    return math.sqrt(sum(x * x for x in frame) / len(frame)) if frame else 0.0


def _validate_audio(audio: AudioBuffer) -> None:
    if audio.frames < 8:
        raise ValueError("audio must contain at least 8 frames")


def onset_strength(audio: AudioBuffer, *, frame_size: int = 1024,
                   hop_size: int = 256, method: str = "energy") -> dict[str, Any]:
    """Compute positive frame-to-frame energy or spectral-flux novelty."""
    _validate_audio(audio)
    if method not in {"energy", "spectral_flux"}:
        raise ValueError("method must be energy or spectral_flux")
    samples = _mono(audio)
    frames = _frames(samples, frame_size, hop_size)
    if method == "energy":
        features = [_rms(frame) for frame in frames]
    else:
        window = window_values(frame_size, "hann")
        features = []
        for frame in frames:
            spectrum = fft(tuple(x * w for x, w in zip(frame, window)))
            features.append(tuple(abs(x) for x in spectrum[:frame_size // 2 + 1]))
    strengths = [0.0]
    if method == "energy":
        strengths.extend(max(0.0, b - a) for a, b in zip(features, features[1:]))
    else:
        for previous, current in zip(features, features[1:]):
            strengths.append(sum(max(0.0, b - a) for a, b in zip(previous, current)))
    peak = max(strengths, default=0.0)
    normalized = [x / peak for x in strengths] if peak > 0 else strengths
    return {
        "algorithm": method + "_onset_strength_v1",
        "algorithm_version": ALGORITHM_VERSION,
        "sample_rate": audio.sample_rate,
        "frame_size": frame_size,
        "hop_size": hop_size,
        "times_seconds": [i * hop_size / audio.sample_rate for i in range(len(strengths))],
        "strength": normalized,
        "confidence": None,
        "limitations": ["Onset novelty is not a beat grid.", "No learned percussion or source separation."],
    }


def detect_onsets(audio: AudioBuffer, *, frame_size: int = 1024,
                  hop_size: int = 256, method: str = "spectral_flux",
                  threshold: float = 0.25, min_interval_seconds: float = 0.08) -> dict[str, Any]:
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1")
    if not math.isfinite(min_interval_seconds) or min_interval_seconds < 0:
        raise ValueError("min_interval_seconds must be non-negative and finite")
    report = onset_strength(audio, frame_size=frame_size, hop_size=hop_size, method=method)
    values, times = report["strength"], report["times_seconds"]
    peaks = []
    for i in range(1, len(values) - 1):
        if values[i] >= threshold and values[i] >= values[i - 1] and values[i] > values[i + 1]:
            if not peaks or times[i] - times[peaks[-1]] >= min_interval_seconds:
                peaks.append(i)
            elif values[i] > values[peaks[-1]]:
                peaks[-1] = i
    return {**report, "onsets_seconds": [times[i] for i in peaks],
            "threshold": threshold, "min_interval_seconds": min_interval_seconds}


def estimate_tempo(audio: AudioBuffer, *, min_bpm: float = 50.0,
                   max_bpm: float = 200.0, frame_size: int = 1024,
                   hop_size: int = 256) -> dict[str, Any]:
    """Estimate tempo from onset-strength autocorrelation; report ambiguity explicitly."""
    if not (math.isfinite(min_bpm) and math.isfinite(max_bpm) and 0 < min_bpm < max_bpm):
        raise ValueError("BPM bounds must be finite, positive and min_bpm < max_bpm")
    onset = onset_strength(audio, frame_size=frame_size, hop_size=hop_size, method="spectral_flux")
    values = onset["strength"]
    if max(values, default=0.0) <= 1e-12 or len(values) < 4:
        return {"algorithm": "onset_autocorrelation_v1", "algorithm_version": ALGORITHM_VERSION,
                "estimated_bpm": None, "candidates_bpm": [], "confidence": None,
                "limitations": ["Insufficient rhythmic evidence; tempo not estimated."]}
    mean = sum(values) / len(values)
    centered = [x - mean for x in values]
    rate = audio.sample_rate / hop_size
    min_lag = max(1, math.floor(60.0 * rate / max_bpm))
    max_lag = min(len(values) - 1, math.ceil(60.0 * rate / min_bpm))
    scores = []
    for lag in range(min_lag, max_lag + 1):
        score = sum(centered[i] * centered[i - lag] for i in range(lag, len(centered)))
        scores.append((score, lag))
    if not scores or max(x[0] for x in scores) <= 1e-12:
        return {"algorithm": "onset_autocorrelation_v1", "algorithm_version": ALGORITHM_VERSION,
                "estimated_bpm": None, "candidates_bpm": [], "confidence": None,
                "limitations": ["No stable periodicity detected."]}
    scores.sort(reverse=True)
    candidates = []
    for score, lag in scores:
        bpm = 60.0 * rate / lag
        if all(abs(bpm - prior["bpm"]) > 3.0 for prior in candidates):
            candidates.append({"bpm": round(bpm, 3), "autocorrelation": score})
        if len(candidates) == 5:
            break
    top = candidates[0]
    second = candidates[1]["autocorrelation"] if len(candidates) > 1 else 0.0
    confidence = max(0.0, min(1.0, (top["autocorrelation"] - second) /
                              max(abs(top["autocorrelation"]), 1e-12)))
    return {"algorithm": "onset_autocorrelation_v1", "algorithm_version": ALGORITHM_VERSION,
            "estimated_bpm": top["bpm"], "candidates_bpm": candidates,
            "confidence": round(confidence, 4),
            "limitations": ["Half-time/double-time ambiguity is common.",
                            "Autocorrelation confidence is a peak-separation heuristic, not calibrated probability."]}


def track_beats(audio: AudioBuffer, *, min_bpm: float = 50.0,
                max_bpm: float = 200.0) -> dict[str, Any]:
    tempo = estimate_tempo(audio, min_bpm=min_bpm, max_bpm=max_bpm)
    if tempo["estimated_bpm"] is None:
        return {"algorithm": "uniform_grid_from_onset_autocorrelation_v1",
                "estimated_bpm": None, "beats_seconds": [], "confidence": None,
                "limitations": tempo["limitations"]}
    bpm = tempo["estimated_bpm"]
    period = 60.0 / bpm
    onsets = detect_onsets(audio, threshold=0.2)["onsets_seconds"]
    if not onsets:
        return {"algorithm": "uniform_grid_from_onset_autocorrelation_v1",
                "estimated_bpm": bpm, "beats_seconds": [], "confidence": None,
                "limitations": ["Tempo estimated but no onset anchors found."]}
    # Anchor at strongest detected onset; beat grid remains a hypothesis.
    start = onsets[0]
    beats = []
    while start < audio.duration_seconds:
        beats.append(round(start, 6))
        start += period
    intervals = [b - a for a, b in zip(beats, beats[1:])]
    return {"algorithm": "uniform_grid_from_onset_autocorrelation_v1",
            "estimated_bpm": bpm, "beats_seconds": beats,
            "mean_interbeat_seconds": sum(intervals) / len(intervals) if intervals else None,
            "confidence": None,
            "limitations": ["Uniform beat grid anchored to first detected onset; no expressive timing or downbeat inference."]}


def chroma_features(audio: AudioBuffer, *, frame_size: int = 4096,
                    hop_size: int = 2048) -> dict[str, Any]:
    _validate_audio(audio)
    frames = _frames(_mono(audio), frame_size, hop_size)
    window = window_values(frame_size, "hann")
    rows = []
    for frame in frames:
        spectrum = fft(tuple(x * w for x, w in zip(frame, window)))
        bins = [0.0] * 12
        for k, value in enumerate(spectrum[1:frame_size // 2], start=1):
            frequency = k * audio.sample_rate / frame_size
            if frequency < 30 or frequency > 5000:
                continue
            midi = 69 + 12 * math.log2(frequency / 440.0)
            pitch_class = round(midi) % 12
            bins[pitch_class] += abs(value)
        total = sum(bins)
        rows.append([x / total for x in bins] if total else bins)
    aggregate = [sum(row[i] for row in rows) / len(rows) for i in range(12)]
    return {"algorithm": "fft_chroma_energy_v1", "algorithm_version": ALGORITHM_VERSION,
            "sample_rate": audio.sample_rate, "pitch_classes": list(PITCH_NAMES),
            "chroma": aggregate, "frames": rows, "confidence": None,
            "limitations": ["Nearest-semitone FFT-bin folding; no harmonic/percussive separation.",
                            "Short or inharmonic material may yield unstable chroma."]}


def estimate_key(audio: AudioBuffer, *, frame_size: int = 4096) -> dict[str, Any]:
    chroma = chroma_features(audio, frame_size=frame_size)
    values = chroma["chroma"]
    if max(values, default=0.0) <= 1e-12:
        return {"algorithm": "krumhansl_profile_correlation_v1", "key": None,
                "candidates": [], "confidence": None,
                "limitations": ["No tonal energy detected."]}
    norm = math.sqrt(sum(x * x for x in values))
    candidates = []
    for root in range(12):
        for mode, profile in (("major", _MAJOR), ("minor", _MINOR)):
            rotated = profile[-root:] + profile[:-root] if root else profile
            mean = sum(rotated) / 12
            centered = [x - mean for x in rotated]
            profile_norm = math.sqrt(sum(x * x for x in centered))
            observed = [x - sum(values) / 12 for x in values]
            observed_norm = math.sqrt(sum(x * x for x in observed))
            corr = sum(a * b for a, b in zip(observed, centered)) / max(profile_norm * observed_norm, 1e-12)
            candidates.append({"key": PITCH_NAMES[root] + (" major" if mode == "major" else " minor"),
                               "correlation": round(corr, 6)})
    candidates.sort(key=lambda x: x["correlation"], reverse=True)
    return {"algorithm": "krumhansl_profile_correlation_v1", "key": candidates[0]["key"],
            "candidates": candidates[:5],
            "confidence": round(candidates[0]["correlation"], 6),
            "limitations": ["Key is a profile-correlation hypothesis, not verified ground truth.",
                            "Relative major/minor and modal ambiguity may remain."]}


def track_pitch(audio: AudioBuffer, *, frame_size: int = 2048,
                hop_size: int = 512, min_frequency: float = 65.0,
                max_frequency: float = 1000.0, silence_threshold: float = 1e-4) -> dict[str, Any]:
    """Monophonic autocorrelation F0 baseline. Confidence is normalized peak correlation."""
    if not (0 < min_frequency < max_frequency < audio.sample_rate / 2):
        raise ValueError("frequency bounds must satisfy 0 < min < max < Nyquist")
    if not math.isfinite(silence_threshold) or silence_threshold < 0:
        raise ValueError("silence_threshold must be finite and non-negative")
    frames = _frames(_mono(audio), frame_size, hop_size)
    min_lag = max(2, int(audio.sample_rate / max_frequency))
    max_lag = min(frame_size // 2, int(audio.sample_rate / min_frequency))
    output = []
    for index, frame in enumerate(frames):
        centered = [x - sum(frame) / len(frame) for x in frame]
        energy = sum(x * x for x in centered)
        timestamp = (index * hop_size + frame_size / 2) / audio.sample_rate
        if energy <= silence_threshold * silence_threshold * frame_size:
            output.append({"time_seconds": timestamp, "frequency_hz": None,
                           "midi_note": None, "cents_deviation": None,
                           "voiced": False, "confidence": None})
            continue
        scores = []
        for lag in range(min_lag, max_lag + 1):
            score = sum(centered[i] * centered[i - lag] for i in range(lag, frame_size))
            scores.append((score, lag))
        score, lag = max(scores)
        confidence = max(0.0, min(1.0, score / energy))
        if confidence < 0.35:
            output.append({"time_seconds": timestamp, "frequency_hz": None,
                           "midi_note": None, "cents_deviation": None,
                           "voiced": False, "confidence": round(confidence, 4)})
            continue
        frequency = audio.sample_rate / lag
        midi_float = 69 + 12 * math.log2(frequency / 440.0)
        midi = round(midi_float)
        output.append({"time_seconds": timestamp, "frequency_hz": round(frequency, 3),
                       "midi_note": midi, "cents_deviation": round((midi_float - midi) * 100, 2),
                       "voiced": True, "confidence": round(confidence, 4)})
    return {"algorithm": "frame_autocorrelation_f0_v1", "algorithm_version": ALGORITHM_VERSION,
            "sample_rate": audio.sample_rate, "frames": output,
            "limitations": ["Monophonic F0 estimate; polyphonic transcription is not supported.",
                            "Autocorrelation can select octave errors on harmonic-rich signals."]}


def extract_notes(pitch_report: dict[str, Any], *, min_duration_seconds: float = 0.08) -> dict[str, Any]:
    if not math.isfinite(min_duration_seconds) or min_duration_seconds < 0:
        raise ValueError("min_duration_seconds must be non-negative and finite")
    frames = pitch_report.get("frames", [])
    if not frames:
        return {"algorithm": "pitch_frame_run_length_v1", "notes": []}
    times = [f["time_seconds"] for f in frames]
    step = (times[1] - times[0]) if len(times) > 1 else 0.0
    runs, current = [], []
    for frame in frames:
        note = frame.get("midi_note") if frame.get("voiced") else None
        if note is None:
            if current:
                runs.append(current)
                current = []
        elif current and note == current[-1]["midi_note"]:
            current.append(frame)
        else:
            if current:
                runs.append(current)
            current = [frame]
    if current:
        runs.append(current)
    notes = []
    for run in runs:
        start, end = run[0]["time_seconds"] - step / 2, run[-1]["time_seconds"] + step / 2
        if end - start < min_duration_seconds:
            continue
        midi = run[0]["midi_note"]
        notes.append({"start_seconds": max(0.0, round(start, 6)),
                      "end_seconds": round(end, 6), "midi_note": midi,
                      "frequency_hz": round(440 * 2 ** ((midi - 69) / 12), 3),
                      "velocity": None})
    return {"algorithm": "pitch_frame_run_length_v1", "notes": notes,
            "limitations": ["Frame-quantized boundaries; no vibrato-aware segmentation.",
                            "Velocity is intentionally unset because no calibrated mapping is defined."]}


def analyze_music(audio: AudioBuffer) -> dict[str, Any]:
    return {"audio": {"sample_rate": audio.sample_rate, "channels": audio.channels,
                      "duration_seconds": audio.duration_seconds},
            "tempo": estimate_tempo(audio), "key": estimate_key(audio),
            "onsets": detect_onsets(audio),
            "provenance": {"engine": "suno_music_maker.music_analysis",
                           "algorithm_version": ALGORITHM_VERSION}}


_CHORDS = {
    "major": (0, 4, 7), "minor": (0, 3, 7), "diminished": (0, 3, 6),
    "augmented": (0, 4, 8), "sus2": (0, 2, 7), "sus4": (0, 5, 7),
    "dominant7": (0, 4, 7, 10), "major7": (0, 4, 7, 11),
    "minor7": (0, 3, 7, 10),
}


def _cosine(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    denominator = math.sqrt(sum(x * x for x in a) * sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / denominator if denominator else 0.0


def estimate_chords(audio: AudioBuffer, *, frame_size: int = 4096,
                    hop_size: int = 2048) -> dict[str, Any]:
    """Framewise chroma-template chord hypotheses, merged into contiguous segments."""
    chroma = chroma_features(audio, frame_size=frame_size, hop_size=hop_size)
    rows = chroma["frames"]
    labels = []
    templates = []
    for root in range(12):
        for quality, intervals in _CHORDS.items():
            vector = [0.0] * 12
            for interval in intervals:
                vector[(root + interval) % 12] = 1.0
            templates.append((root, quality, vector))
    for row in rows:
        if max(row, default=0.0) <= 1e-12:
            labels.append(None)
            continue
        ranked = sorted(((_cosine(row, vector), root, quality)
                         for root, quality, vector in templates), reverse=True)
        score, root, quality = ranked[0]
        labels.append((root, quality, score))
    frame_seconds = hop_size / audio.sample_rate
    chords = []
    start = 0
    while start < len(labels):
        current = labels[start]
        end = start + 1
        while end < len(labels) and (
            (current is None and labels[end] is None) or
            (current is not None and labels[end] is not None and
             current[:2] == labels[end][:2])
        ):
            end += 1
        if current is not None:
            root, quality, score = current
            symbol = PITCH_NAMES[root] + {
                "major": "", "minor": "m", "diminished": "dim",
                "augmented": "aug", "sus2": "sus2", "sus4": "sus4",
                "dominant7": "7", "major7": "maj7", "minor7": "m7",
            }[quality]
            chords.append({"start_seconds": round(start * frame_seconds, 6),
                           "end_seconds": round(min(audio.duration_seconds, end * frame_seconds), 6),
                           "root": PITCH_NAMES[root], "quality": quality, "symbol": symbol,
                           "template_similarity": round(score, 5),
                           "algorithm": "chroma_template_v1"})
        start = end
    return {"algorithm": "chroma_template_v1", "algorithm_version": ALGORITHM_VERSION,
            "chords": chords,
            "limitations": ["Template match is a heuristic, not verified harmony.",
                            "Inversions are not distinguished; bass note is not estimated.",
                            "Framewise nearest-template decisions can be unstable on mixtures."]}


def analyze_melody(audio: AudioBuffer, *, frame_size: int = 2048,
                   hop_size: int = 512) -> dict[str, Any]:
    pitch = track_pitch(audio, frame_size=frame_size, hop_size=hop_size)
    frames = pitch["frames"]
    voiced = [frame for frame in frames if frame["voiced"]]
    intervals = []
    for left, right in zip(voiced, voiced[1:]):
        intervals.append({"from_midi": left["midi_note"], "to_midi": right["midi_note"],
                          "semitones": right["midi_note"] - left["midi_note"],
                          "direction": "same" if right["midi_note"] == left["midi_note"]
                          else ("ascending" if right["midi_note"] > left["midi_note"] else "descending")})
    notes = extract_notes(pitch)["notes"]
    midi_values = [n["midi_note"] for n in notes]
    return {"algorithm": "monophonic_pitch_contour_v1", "notes": notes,
            "intervals": intervals,
            "pitch_range_midi": [min(midi_values), max(midi_values)] if midi_values else None,
            "note_density_per_second": len(notes) / audio.duration_seconds if audio.duration_seconds else 0.0,
            "limitations": pitch["limitations"] + ["Contour follows monophonic F0 estimates only."]}


def audio_features(audio: AudioBuffer, *, frame_size: int = 1024,
                   hop_size: int = 256) -> dict[str, Any]:
    samples = _mono(audio)
    frames = _frames(samples, frame_size, hop_size)
    window = window_values(frame_size, "hann")
    features = []
    for index, frame in enumerate(frames):
        spectrum = fft(tuple(x * w for x, w in zip(frame, window)))
        mags = [abs(x) for x in spectrum[:frame_size // 2 + 1]]
        total = sum(mags)
        frequencies = [i * audio.sample_rate / frame_size for i in range(len(mags))]
        centroid = sum(f * m for f, m in zip(frequencies, mags)) / total if total else 0.0
        cumulative = 0.0
        rolloff = 0.0
        for f, magnitude in zip(frequencies, mags):
            cumulative += magnitude
            if cumulative >= total * 0.85:
                rolloff = f
                break
        zcr = sum((frame[i] >= 0) != (frame[i - 1] >= 0)
                  for i in range(1, len(frame))) / max(1, len(frame) - 1)
        features.append({"time_seconds": round(index * hop_size / audio.sample_rate, 6),
                         "rms": _rms(frame), "spectral_centroid_hz": centroid,
                         "spectral_rolloff_85_hz": rolloff, "zero_crossing_rate": zcr})
    chroma = chroma_features(audio, frame_size=max(1024, 2 ** int(math.log2(frame_size))),
                             hop_size=hop_size)
    return {"algorithm": "frame_spectral_features_v1", "algorithm_version": ALGORITHM_VERSION,
            "sample_rate": audio.sample_rate, "frame_size": frame_size, "hop_size": hop_size,
            "frames": features, "mean_rms": sum(x["rms"] for x in features) / len(features),
            "mean_spectral_centroid_hz": sum(x["spectral_centroid_hz"] for x in features) / len(features),
            "chroma": chroma["chroma"],
            "limitations": ["Features are signal descriptors, not perceptual quality scores."]}


def analyze_structure(audio: AudioBuffer, *, frame_size: int = 4096,
                      hop_size: int = 2048, similarity_threshold: float = 0.92) -> dict[str, Any]:
    """Neutral repeated-window hypotheses based on cosine similarity of chroma vectors."""
    if not 0 <= similarity_threshold <= 1:
        raise ValueError("similarity_threshold must be between 0 and 1")
    chroma = chroma_features(audio, frame_size=frame_size, hop_size=hop_size)
    rows = chroma["frames"]
    frame_seconds = hop_size / audio.sample_rate
    window = max(1, round(4.0 / frame_seconds))
    segments = []
    for start in range(0, len(rows), window):
        part = rows[start:start + window]
        if not part:
            continue
        vector = [sum(row[i] for row in part) / len(part) for i in range(12)]
        segments.append({"start_seconds": start * frame_seconds,
                         "end_seconds": min(audio.duration_seconds, (start + len(part)) * frame_seconds),
                         "feature": vector})
    repeated = []
    for i in range(len(segments)):
        for j in range(i + 2, len(segments)):
            score = _cosine(segments[i]["feature"], segments[j]["feature"])
            if score >= similarity_threshold:
                repeated.append({"first_start_seconds": round(segments[i]["start_seconds"], 3),
                                 "second_start_seconds": round(segments[j]["start_seconds"], 3),
                                 "similarity": round(score, 5)})
    boundaries = []
    for left, right in zip(segments, segments[1:]):
        if _cosine(left["feature"], right["feature"]) < 0.5:
            boundaries.append(round(right["start_seconds"], 3))
    return {"algorithm": "fixed_window_chroma_recurrence_v1",
            "algorithm_version": ALGORITHM_VERSION, "section_windows": [
                {"start_seconds": round(s["start_seconds"], 3),
                 "end_seconds": round(s["end_seconds"], 3),
                 "label": "unclassified_section"} for s in segments],
            "candidate_boundaries_seconds": boundaries, "repeated_windows": repeated,
            "limitations": ["Fixed four-second windows; boundaries are coarse.",
                            "Repeated chroma is not proof of verse/chorus identity.",
                            "No learned embeddings or self-similarity matrix is computed."]}


def compare_audio_features(reference: AudioBuffer, target: AudioBuffer) -> dict[str, Any]:
    """Compare aggregate chroma with cosine similarity; score is not a perceptual percentage."""
    left = chroma_features(reference)["chroma"]
    right = chroma_features(target)["chroma"]
    score = _cosine(left, right)
    return {"algorithm": "aggregate_chroma_cosine_v1",
            "similarity_score": round(score, 6),
            "score_interpretation": "Cosine similarity of normalized aggregate chroma; not a perceptual percentage.",
            "limitations": ["Ignores timing, arrangement, timbre and production differences."]}
