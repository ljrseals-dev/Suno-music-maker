import hashlib, tempfile, unittest, wave
from pathlib import Path
from suno_music_maker.audio import inspect_wav
from suno_music_maker.checkpoint import verify_msd_musicnn_checkpoint
from suno_music_maker.compiler import compile_prompt
from suno_music_maker.models import ProjectSpec
from suno_music_maker.provenance import append_audit_record, canonical_hash

class ProjectTests(unittest.TestCase):
    def project(self):
        return ProjectSpec(title="Midnight Train", concept="A hopeful late-night journey",
            genre="soul", mood="warm and reflective", bpm=92, key="A minor",
            time_signature="4/4", vocal="lead vocal", instruments=("piano","bass"),
            exclude=("harsh distortion",), lyrics="[Verse 1]\nOriginal test lyric.", seed=42)
    def test_compiler_is_deterministic_and_preserves_lyrics(self):
        p=self.project(); first=compile_prompt(p)
        self.assertEqual(first, compile_prompt(p)); self.assertIn("92 BPM", first.style)
        self.assertIn("piano, bass", first.style); self.assertEqual(first.lyrics,p.lyrics)
        self.assertEqual(first.exclude,"harsh distortion"); self.assertEqual(len(first.project_sha256),64)
    def test_invalid_bpm_rejected(self):
        with self.assertRaises(ValueError): ProjectSpec("x","y","z","m",bpm=300)
    def test_unknown_fields_rejected(self):
        with self.assertRaises(TypeError): ProjectSpec.from_dict({"title":"x","unexpected":True})

class ProvenanceTests(unittest.TestCase):
    def test_hash_is_key_order_independent(self):
        self.assertEqual(canonical_hash({"b":2,"a":1}),canonical_hash({"a":1,"b":2}))
    def test_audit_record_contains_hashes_not_prompt_text(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"audit.jsonl"
            r=append_audit_record(p,event="prompt.compile",input_hash="a"*64,output_hash="b"*64)
            self.assertEqual(r["schema"],"suno-music-maker.audit.v1")
            self.assertNotIn("lyrics",p.read_text())

class AudioAndCheckpointTests(unittest.TestCase):
    def test_inspect_pcm_wav(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"tone.wav"
            with wave.open(str(p),"wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00"*1600)
            result=inspect_wav(p)
            self.assertEqual(result["sample_rate"],16000); self.assertEqual(result["duration_seconds"],0.1)
            self.assertEqual(len(result["sha256"]),64)
    def test_checkpoint_hash_verification(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"weights.bin"; p.write_bytes(b"not a model")
            expected=hashlib.sha256(b"not a model").hexdigest()
            self.assertTrue(verify_msd_musicnn_checkpoint(p,expected)["verified"])
            self.assertFalse(verify_msd_musicnn_checkpoint(p,"0"*64)["verified"])


from suno_music_maker.arrangement import Arrangement, Section
from suno_music_maker.lyrics import analyze_lyrics, estimate_syllables
from suno_music_maker.project_store import load_project, save_project
from suno_music_maker.theory import note_to_midi, midi_to_note, transpose_note, scale_notes, triad

class TheoryLyricsArrangementTests(unittest.TestCase):
    def test_note_roundtrip_and_transposition(self):
        self.assertEqual(midi_to_note(note_to_midi("C4")), "C4")
        self.assertEqual(transpose_note("C4", 2), "D4")
        self.assertEqual(scale_notes("C", "major"), ("C4","D4","E4","F4","G4","A4","B4"))
        self.assertEqual(triad("A", "minor"), ("A4","C5","E5"))
    def test_invalid_theory_inputs_rejected(self):
        with self.assertRaises(ValueError): note_to_midi("H4")
        with self.assertRaises(ValueError): scale_notes("C", "lydian")
    def test_lyric_estimates_are_marked_approximate(self):
        report = analyze_lyrics("Sing a melody\nCarry me home")
        self.assertEqual(report["line_count"], 2)
        self.assertEqual(report["confidence"], "low")
        self.assertGreaterEqual(estimate_syllables("melody"), 2)
    def test_arrangement_bars_and_energy(self):
        plan = Arrangement((Section("Verse", 16, 4), Section("Chorus", 8, 8)))
        self.assertEqual(plan.total_bars, 24)
        with self.assertRaises(ValueError): Section("Bad", 0, 11)

class ProjectStoreTests(unittest.TestCase):
    def test_atomic_project_round_trip(self):
        project = ProjectSpec("Title","Concept","soul","warm", instruments=("piano",))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "project.json"
            save_project(project, path)
            self.assertEqual(load_project(path), project)
    def test_malformed_project_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "project.json"
            path.write_text('{"title": "only"}')
            with self.assertRaises((TypeError, ValueError)): load_project(path)

if __name__ == "__main__":
    unittest.main()
