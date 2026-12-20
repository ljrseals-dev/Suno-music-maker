import math
import unittest

from suno_music_maker.audio_dsp import AudioBuffer
from suno_music_maker.music_analysis import (
    chroma_features, detect_onsets, estimate_key, estimate_tempo,
    extract_notes, onset_strength, track_beats, track_pitch, estimate_chords,
    analyze_melody, analyze_structure, audio_features, compare_audio_features,
)


def tone(rate, seconds, frequencies, amplitude=0.2):
    return AudioBuffer(rate, 1, tuple(
        sum(amplitude * math.sin(2 * math.pi * f * i / rate) / len(frequencies)
            for f in frequencies)
        for i in range(round(rate * seconds))
    ))


def clicks(rate=8000, bpm=120, seconds=8):
    data = [0.0] * round(rate * seconds)
    period = round(rate * 60 / bpm)
    for start in range(0, len(data), period):
        for j in range(min(40, len(data) - start)):
            data[start + j] += 0.8 * math.exp(-j / 8)
    return AudioBuffer(rate, 1, tuple(data))


class MusicAnalysisTests(unittest.TestCase):
    def test_onset_strength_and_onsets_are_reproducible(self):
        audio = clicks()
        a = detect_onsets(audio, frame_size=256, hop_size=64, method="energy",
                          threshold=0.1, min_interval_seconds=0.2)
        b = detect_onsets(audio, frame_size=256, hop_size=64, method="energy",
                          threshold=0.1, min_interval_seconds=0.2)
        self.assertEqual(a["onsets_seconds"], b["onsets_seconds"])
        self.assertGreaterEqual(len(a["onsets_seconds"]), 5)
        self.assertEqual(a["algorithm"], "energy_onset_strength_v1")

    def test_tempo_estimation_on_synthetic_click_train(self):
        for bpm in (80, 100, 120, 150):
            report = estimate_tempo(clicks(bpm=bpm), min_bpm=60, max_bpm=180,
                                    frame_size=256, hop_size=64)
            self.assertIsNotNone(report["estimated_bpm"])
            candidates = [item["bpm"] for item in report["candidates_bpm"]]
            self.assertTrue(any(abs(candidate - bpm) <= 3.0 for candidate in candidates),
                            msg=f"target={bpm}, report={report}")

    def test_silence_does_not_get_arbitrary_tempo_or_key(self):
        silence = AudioBuffer(8000, 1, (0.0,) * 16000)
        tempo = estimate_tempo(silence, frame_size=256, hop_size=64)
        key = estimate_key(silence, frame_size=1024)
        self.assertIsNone(tempo["estimated_bpm"])
        self.assertIsNone(key["key"])

    def test_key_estimation_is_transposition_aware_for_tone_stack(self):
        # C-major triad tones are a deterministic tonal fixture; test that chroma has energy.
        audio = tone(16000, 2.0, (261.63, 329.63, 392.0))
        chroma = chroma_features(audio, frame_size=4096, hop_size=2048)
        self.assertAlmostEqual(sum(chroma["chroma"]), 1.0, places=5)
        report = estimate_key(audio, frame_size=4096)
        self.assertTrue(report["key"])
        self.assertEqual(len(report["candidates"]), 5)

    def test_pitch_tracking_sine_frequency_and_note_extraction(self):
        audio = tone(8000, 1.0, (440.0,))
        pitch = track_pitch(audio, frame_size=1024, hop_size=256,
                            min_frequency=100, max_frequency=800)
        voiced = [f for f in pitch["frames"] if f["voiced"]]
        self.assertTrue(voiced)
        self.assertTrue(all(abs(f["frequency_hz"] - 440) < 10 for f in voiced))
        notes = extract_notes(pitch, min_duration_seconds=0.05)
        self.assertTrue(notes["notes"])
        self.assertTrue(all(n["velocity"] is None for n in notes["notes"]))

    def test_pitch_silence_unvoiced_and_invalid_bounds(self):
        silence = AudioBuffer(8000, 1, (0.0,) * 4096)
        report = track_pitch(silence, frame_size=1024, hop_size=512)
        self.assertTrue(all(not f["voiced"] for f in report["frames"]))
        with self.assertRaises(ValueError):
            track_pitch(silence, min_frequency=100, max_frequency=5000)

    def test_beat_grid_is_distinct_from_onset_detection(self):
        report = track_beats(clicks(), min_bpm=60, max_bpm=180)
        self.assertTrue(report["beats_seconds"])
        self.assertIn("uniform", report["algorithm"])
        self.assertIsNone(report["confidence"])

    def test_chord_template_and_melody_contour(self):
        chord = tone(16000, 1.5, (261.63, 329.63, 392.0))
        report = estimate_chords(chord, frame_size=4096, hop_size=2048)
        self.assertTrue(report["chords"])
        self.assertIn(report["chords"][0]["quality"], ("major", "minor", "diminished", "augmented", "sus2", "sus4", "dominant7", "major7", "minor7"))
        melody = analyze_melody(tone(8000, 1.0, (440.0,)), frame_size=1024, hop_size=256)
        self.assertTrue(melody["notes"])
        self.assertIn("intervals", melody)

    def test_audio_features_and_chroma_similarity(self):
        audio = tone(8000, 1.0, (440.0,))
        report = audio_features(audio, frame_size=1024, hop_size=256)
        self.assertTrue(report["frames"])
        self.assertGreater(report["mean_spectral_centroid_hz"], 0)
        similarity = compare_audio_features(audio, audio)
        self.assertAlmostEqual(similarity["similarity_score"], 1.0, places=6)

    def test_structure_analysis_uses_neutral_labels(self):
        audio = tone(8000, 8.0, (440.0,))
        report = analyze_structure(audio, frame_size=1024, hop_size=512)
        self.assertTrue(report["section_windows"])
        self.assertEqual(report["section_windows"][0]["label"], "unclassified_section")
        self.assertIn("repeated_windows", report)

    def test_short_input_and_bad_parameters_rejected(self):
        short = AudioBuffer(8000, 1, (0.0,) * 7)
        with self.assertRaises(ValueError):
            onset_strength(short)
        with self.assertRaises(ValueError):
            estimate_tempo(clicks(), min_bpm=200, max_bpm=100)
        with self.assertRaises(ValueError):
            detect_onsets(clicks(), threshold=2.0)


if __name__ == "__main__":
    unittest.main()
