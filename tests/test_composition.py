import random
import struct
import tempfile
import unittest
from pathlib import Path

from suno_music_maker.composition import (
    CompositionConfig, Composer, MarkovModel, read_midi, validate_midi, write_midi,
    evaluate_song, midi_notes,
)
from suno_music_maker.composition.training import (
    ingest_midi_directory, train_pitch_model, train_interval_model, save_model, load_model,
)

class MarkovCompositionTests(unittest.TestCase):
    def test_markov_training_smoothing_and_temperature(self):
        model=MarkovModel(order=2,alpha=.1).train([[60,62,64,62,60],[60,62,65]])
        probs=model.probabilities([60,62])
        self.assertAlmostEqual(sum(p for _,p in probs),1.0)
        self.assertGreater(dict(probs)[64],0)
        self.assertEqual(model.sample([60,62],random.Random(7)),model.sample([60,62],random.Random(7)))
        with self.assertRaises(ValueError): model.probabilities([60],temperature=0)
    def test_markov_json_round_trip_preserves_integer_states(self):
        model=MarkovModel(2,.1).train([[60,62,64,62,60]])
        restored=MarkovModel.from_dict(model.to_dict())
        self.assertEqual(restored.vocabulary,model.vocabulary)
        self.assertEqual(restored.counts,model.counts)
    def test_composition_is_deterministic_for_same_seed(self):
        config=CompositionConfig(bars=16,tempo=82,key="C",mode="natural_minor",seed=1234)
        first=Composer(config).generate()
        second=Composer(config).generate()
        self.assertEqual(first.tracks,second.tracks)
        self.assertEqual(first.chords,second.chords)
        self.assertEqual(first.sections,second.sections)
        self.assertEqual(first.digest(),second.digest())
        self.assertNotEqual(Composer(CompositionConfig(bars=16,seed=1235)).generate().tracks,first.tracks)
        pop_song=Composer(CompositionConfig(bars=16,style="pop",seed=1234)).generate()
        self.assertNotEqual(pop_song.tracks,first.tracks)
    def test_complete_song_exports_and_round_trips_midi(self):
        song=Composer(CompositionConfig(bars=12,seed=42)).generate()
        self.assertEqual(len(song.tracks),4)
        self.assertTrue(song.chords)
        self.assertTrue(all(track.notes for track in song.tracks))
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"song.mid"
            write_midi(song,path)
            report=validate_midi(path,expected_tracks=4)
            self.assertEqual(report["note_track_count"],4)
            self.assertGreater(report["note_count"],0)
            parsed=read_midi(path)
            self.assertEqual(parsed.ticks_per_quarter,960)
            self.assertEqual(len(midi_notes(parsed)),4)
            with self.assertRaises(FileExistsError): write_midi(song,path)
    def test_corpus_models_condition_generation_and_record_hashes(self):
        pitch=MarkovModel(1,.1).train([[72,74,76,74,72,71,72]])
        intervals=MarkovModel(1,.1).train([[2,2,-2,-2,-1,1]])
        song=Composer(CompositionConfig(bars=12,seed=21),
                      pitch_model=pitch,interval_model=intervals).generate()
        self.assertIn("pitch",song.provenance["model_hashes"])
        self.assertIn("interval",song.provenance["model_hashes"])
        self.assertIn("corpus-interval-markov-v1",song.provenance["model_ids"])

    def test_midi_corpus_train_save_reload_and_conditioned_generation(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"corpus"
            root.mkdir()
            source=Composer(CompositionConfig(bars=8,seed=77)).generate()
            write_midi(source,root/"source.mid")
            records,report=ingest_midi_directory(root)
            self.assertEqual(report.files_loaded,1)
            self.assertGreater(report.note_count,0)
            pitch=train_pitch_model(records,order=2,alpha=.1)
            interval=train_interval_model(records,order=2,alpha=.1)
            pitch_path=Path(temp)/"pitch.json"
            interval_path=Path(temp)/"interval.json"
            save_model(pitch,pitch_path)
            save_model(interval,interval_path)
            loaded_pitch=load_model(pitch_path)
            loaded_interval=load_model(interval_path)
            generated=Composer(CompositionConfig(bars=8,seed=78),
                               pitch_model=loaded_pitch,interval_model=loaded_interval).generate()
            self.assertEqual(set(generated.provenance["model_hashes"]),{"pitch","interval"})
            self.assertGreater(sum(len(t.notes) for t in generated.tracks),0)

    def test_zero_velocity_note_on_closes_overlapping_notes(self):
        events=(b"\\x00\\x90\\x3c\\x5a" + b"\\x00\\x90\\x3c\\x50" +
                b"\\x83\\x60\\x90\\x3c\\x00" + b"\\x83\\x60\\x80\\x3c\\x00" +
                b"\\x00\\xff\\x2f\\x00")
        midi=(b"MThd"+struct.pack(">IHHH",6,0,1,480)+
              b"MTrk"+struct.pack(">I",len(events))+events)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"overlap.mid"
            path.write_bytes(midi)
            parsed=read_midi(path)
            notes=midi_notes(parsed)[0].notes
            self.assertEqual([n.duration for n in notes],[480,960])
            self.assertEqual([n.velocity for n in notes],[90,80])

    def test_song_metrics_are_descriptive(self):
        song=Composer(CompositionConfig(bars=8,seed=9)).generate()
        report=evaluate_song(song)
        self.assertGreater(report["note_count"],0)
        self.assertEqual(report["track_count"],4)
        self.assertIn("not a subjective",report["interpretation"])
    def test_invalid_configuration_is_rejected(self):
        with self.assertRaises(ValueError): CompositionConfig(bars=0)
        with self.assertRaises(ValueError): CompositionConfig(tempo=0)
        with self.assertRaises(ValueError): CompositionConfig(style="unknown")

if __name__=="__main__": unittest.main()
