import math
import tempfile
import unittest
import wave
from pathlib import Path

from suno_music_maker.audio_dsp import (
    AudioBuffer, clipping_count, convert_channels, crossfade, detect_silence,
    dynamic_range_db, equalize_one_pole, fade, fft, frequency_analysis, gain,
    normalize_peak, read_wav, resample, rms_level, segment, spectrogram, trim, write_wav,
)


class AudioDSPTests(unittest.TestCase):
    def test_pcm_round_trip_and_metadata(self):
        audio = AudioBuffer(8000, 1, (0.0, 0.25, -0.5, 0.9))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "tone.wav"
            write_wav(audio, path, sample_width=2)
            decoded = read_wav(path)
            self.assertEqual(decoded.sample_rate, 8000)
            self.assertEqual(decoded.channels, 1)
            self.assertEqual(decoded.frames, 4)
            for actual, expected in zip(decoded.samples, audio.samples):
                self.assertAlmostEqual(actual, expected, delta=1 / 32768)

    def test_24_bit_pcm_round_trip(self):
        audio = AudioBuffer(44100, 2, (0.1, -0.1, 0.75, -0.75))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "stereo24.wav"
            write_wav(audio, path, sample_width=3)
            decoded = read_wav(path)
            self.assertEqual(decoded.channels, 2)
            for actual, expected in zip(decoded.samples, audio.samples):
                self.assertAlmostEqual(actual, expected, delta=1 / 8388608)

    def test_gain_normalization_and_measurements(self):
        audio = AudioBuffer(100, 1, (0.0, 0.25, -0.5, 1.2))
        louder = gain(audio, 6.020599913)
        self.assertAlmostEqual(louder.samples[1], 0.5, places=6)
        normalized = normalize_peak(audio, -6.0)
        self.assertAlmostEqual(max(map(abs, normalized.samples)), 10 ** (-6 / 20))
        self.assertEqual(clipping_count(audio), 1)
        self.assertGreater(rms_level(audio), 0)

    def test_channel_conversion_and_linear_resampling(self):
        stereo = AudioBuffer(4, 2, (1.0, 0.0, 0.5, 0.5))
        mono = convert_channels(stereo, 1)
        self.assertEqual(mono.samples, (0.5, 0.5))
        self.assertEqual(convert_channels(mono, 2).samples, (0.5, 0.5, 0.5, 0.5))
        doubled = resample(AudioBuffer(2, 1, (0.0, 1.0)), 4)
        self.assertEqual(doubled.frames, 4)
        self.assertAlmostEqual(doubled.samples[1], 0.5)

    def test_trim_fades_and_crossfade_boundaries(self):
        audio = AudioBuffer(4, 1, (1.0,) * 8)
        self.assertEqual(trim(audio, 0.5, 1.5).frames, 4)
        shaped = fade(audio, fade_in_seconds=0.5, fade_out_seconds=0.5)
        self.assertEqual(shaped.samples[0], 0.0)
        self.assertEqual(shaped.samples[-1], 0.0)
        joined = crossfade(audio, AudioBuffer(4, 1, (0.0,) * 8), 0.5)
        self.assertEqual(joined.frames, 14)
        with self.assertRaises(ValueError):
            trim(audio, 2.0, 3.0)
        with self.assertRaises(ValueError):
            crossfade(audio, audio, 3.0)

    def test_deterministic_segmentation_with_overlap_and_final_partial(self):
        audio = AudioBuffer(4, 1, tuple(float(i) for i in range(10)))
        chunks = segment(audio, 1.0, overlap_seconds=0.25)
        self.assertEqual([chunk.frames for chunk in chunks], [4, 4, 4])
        self.assertEqual(chunks[0].samples, (0.0, 1.0, 2.0, 3.0))
        self.assertEqual(chunks[1].samples, (3.0, 4.0, 5.0, 6.0))
        partial = segment(audio, 1.0)
        self.assertEqual([chunk.frames for chunk in partial], [4, 4, 2])
        with self.assertRaises(ValueError):
            segment(audio, 0.0)
        with self.assertRaises(ValueError):
            segment(audio, 1.0, overlap_seconds=1.0)

    def test_silence_detection_and_windowed_dynamic_range(self):
        audio = AudioBuffer(10, 1, (0.0,) * 5 + (0.5,) * 5)
        regions = detect_silence(audio, threshold_dbfs=-50, min_duration_seconds=0.2)
        self.assertEqual(regions, [{"start_seconds": 0.0, "end_seconds": 0.5}])
        self.assertIsNotNone(dynamic_range_db(audio, window_seconds=0.5)["range_db"])

    def test_fft_frequency_analysis_and_spectrogram(self):
        rate, size = 8000, 256
        tone = tuple(math.sin(2 * math.pi * 1000 * i / rate) for i in range(size * 2))
        audio = AudioBuffer(rate, 1, tone)
        self.assertEqual(len(fft((1.0, 0.0, 0.0, 0.0))), 4)
        with self.assertRaises(ValueError):
            fft((1.0, 2.0, 3.0))
        report = frequency_analysis(audio, frame_size=size)
        self.assertAlmostEqual(report["peak_frequency_hz"], 1000, delta=rate / size)
        spec = spectrogram(audio, frame_size=size, hop_size=128)
        self.assertEqual(len(spec["frames"]), 3)
        self.assertEqual(len(spec["frames"][0]), size // 2 + 1)

    def test_equalizer_and_invalid_inputs(self):
        audio = AudioBuffer(8000, 1, (1.0,) * 32)
        filtered = equalize_one_pole(audio, cutoff_hz=1000, mode="lowpass")
        self.assertLess(filtered.samples[-1], 1.0)
        self.assertTrue(all(math.isfinite(x) for x in filtered.samples))
        with self.assertRaises(ValueError):
            AudioBuffer(0, 1, ())
        with self.assertRaises(ValueError):
            normalize_peak(audio, 1.0)
        with self.assertRaises(ValueError):
            resample(audio, 0)

    def test_corrupt_and_truncated_wav_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "bad.wav"
            bad.write_bytes(b"not a wave")
            with self.assertRaises(ValueError):
                read_wav(bad)
            truncated = Path(temp) / "truncated.wav"
            with wave.open(str(truncated), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(8000)
                wav.writeframes(b"\x00\x00" * 4)
            data = truncated.read_bytes()
            truncated.write_bytes(data[:-2])
            with self.assertRaises(ValueError):
                read_wav(truncated)


if __name__ == "__main__":
    unittest.main()
