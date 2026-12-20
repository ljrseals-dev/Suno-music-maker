"""Command-line entry point for the offline-first core."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from .audio import inspect_wav
from .audio_dsp import (
    convert_channels, detect_silence, dynamic_range_db, equalize_one_pole,
    fade, frequency_analysis, gain, inspect_audio, normalize_peak, read_wav,
    resample, spectrogram, trim, write_wav,
)
from .checkpoint import verify_msd_musicnn_checkpoint
from .compiler import compile_prompt
from .model_registry import load_registry, verify_model_file
from .models import ProjectSpec
from .toolchains import discover_toolchains
from .music_analysis import (analyze_music, estimate_tempo, track_beats, estimate_key,
                             track_pitch, extract_notes, estimate_chords,
                             analyze_melody, analyze_structure, audio_features,
                             compare_audio_features)
from .composition import (CompositionConfig, Composer, ContinuousComposer, CompositionState,
                           evaluate_song, write_midi, validate_midi, read_midi, midi_notes)
from .composition.training import ingest_midi_directory, train_pitch_model, train_interval_model, save_model, load_model
from .composition.training_intelligence import train_rhythm_model, train_duration_model
from .composition.intelligence import RhythmModel, DurationModel, optimize_voice_leading, plan_modulation, transform_motif


def _json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _audio_parser(sub):
    audio = sub.add_parser("audio", help="inspect, analyze and process PCM WAV audio")
    commands = audio.add_subparsers(dest="audio_command", required=True)
    inspect = commands.add_parser("inspect", help="inspect decoded PCM audio")
    inspect.add_argument("input")
    analyze = commands.add_parser("analyze", help="run deterministic signal analysis")
    analyze.add_argument("input")
    analyze.add_argument("--frame-size", type=int, default=2048)
    analyze.add_argument("--silence-threshold-dbfs", type=float, default=-60.0)
    process = commands.add_parser("process", help="apply deterministic offline DSP and export WAV")
    process.add_argument("input")
    process.add_argument("output")
    process.add_argument("--gain-db", type=float, default=0.0)
    process.add_argument("--normalize-peak-dbfs", type=float)
    process.add_argument("--fade-in", type=float, default=0.0)
    process.add_argument("--fade-out", type=float, default=0.0)
    process.add_argument("--trim-start", type=float, default=0.0)
    process.add_argument("--trim-end", type=float)
    process.add_argument("--sample-rate", type=int)
    process.add_argument("--channels", type=int, choices=(1, 2))
    process.add_argument("--eq-mode", choices=("lowpass", "highpass"))
    process.add_argument("--eq-cutoff-hz", type=float)
    process.add_argument("--sample-width", type=int, choices=(1, 2, 3, 4), default=2)
    return audio


def main() -> int:
    parser = argparse.ArgumentParser(prog="suno-music-maker")
    sub = parser.add_subparsers(dest="command", required=True)

    c = sub.add_parser("compile", help="compile project JSON into Style/Lyrics/Exclude")
    c.add_argument("project_json")
    c.add_argument("--output", "-o")

    a = sub.add_parser("inspect-wav", help="inspect PCM WAV metadata locally")
    a.add_argument("audio_file")

    _audio_parser(sub)

    k = sub.add_parser("verify-checkpoint", help="verify documented MSD MusicNN checkpoint hash")
    k.add_argument("checkpoint")
    k.add_argument("--sha256")

    d = sub.add_parser("doctor", help="discover local tools and Python capabilities without installing anything")
    d.add_argument("--json", action="store_true", dest="as_json")

    m = sub.add_parser("models", help="inspect local model registry")
    msub = m.add_subparsers(dest="models_command", required=True)
    ml = msub.add_parser("list", help="list model metadata and readiness")
    ml.add_argument("--registry", default="models/registry.json")
    mv = msub.add_parser("verify", help="verify a local model file hash without loading it")
    mv.add_argument("model_id")
    mv.add_argument("model_file")
    mv.add_argument("--registry", default="models/registry.json")
    rhythm_train = msub.add_parser("train-rhythm", help="train a symbolic rhythm Markov model from MIDI")
    rhythm_train.add_argument("--input", required=True)
    rhythm_train.add_argument("--order", type=int, default=3)
    rhythm_train.add_argument("--alpha", type=float, default=.1)
    rhythm_train.add_argument("--grid-ticks", type=int, default=120)
    rhythm_train.add_argument("--style", default="general")
    rhythm_train.add_argument("--output", required=True)
    rhythm_train.add_argument("--registry", default="models/registry.json")
    duration_train = msub.add_parser("train-duration", help="train empirical note-duration distributions from MIDI")
    duration_train.add_argument("--input", required=True)
    duration_train.add_argument("--alpha", type=float, default=1.0)
    duration_train.add_argument("--grid-ticks", type=int, default=120)
    duration_train.add_argument("--output", required=True)
    duration_train.add_argument("--registry", default="models/registry.json")
    rhythm_inspect = msub.add_parser("inspect-rhythm", help="validate and inspect a rhythm model")
    rhythm_inspect.add_argument("--input", required=True)
    rhythm_inspect.add_argument("--registry", default="models/registry.json")
    duration_inspect = msub.add_parser("inspect-duration", help="validate and inspect a duration model")
    duration_inspect.add_argument("--input", required=True)
    duration_inspect.add_argument("--registry", default="models/registry.json")

    music = sub.add_parser("music", help="deterministic offline music analysis")
    music_commands = music.add_subparsers(dest="music_command", required=True)
    for name, help_text in (
        ("analyze", "analyze tempo, key and onset activity"),
        ("tempo", "estimate tempo from onset periodicity"),
        ("beats", "estimate a uniform beat grid"),
        ("key", "estimate tonal center and mode"),
        ("pitch", "track monophonic fundamental frequency"),
        ("notes", "extract frame-quantized note events from monophonic pitch"),
        ("chords", "estimate framewise chord-template hypotheses"),
        ("melody", "analyze monophonic melody contour"),
        ("structure", "find repeated chroma windows and coarse boundaries"),
        ("features", "extract deterministic frame-level audio features"),
        ("similarity", "compare aggregate chroma of two audio files"),
    ):
        command = music_commands.add_parser(name, help=help_text)
        command.add_argument("input")
        if name == "similarity":
            command.add_argument("target")
        if name in {"tempo", "beats"}:
            command.add_argument("--min-bpm", type=float, default=50.0)
            command.add_argument("--max-bpm", type=float, default=200.0)
        if name in {"pitch", "notes"}:
            command.add_argument("--frame-size", type=int, default=2048)
            command.add_argument("--hop-size", type=int, default=512)
            command.add_argument("--min-frequency", type=float, default=65.0)
            command.add_argument("--max-frequency", type=float, default=1000.0)

    compose = sub.add_parser("compose", help="generate and inspect symbolic multi-track compositions")
    compose_sub = compose.add_subparsers(dest="compose_command", required=True)
    generate = compose_sub.add_parser("generate", help="generate a deterministic multi-track MIDI song")
    generate.add_argument("--style", choices=("rnb","neo_soul","soul","jazz","pop","ambient"), default="neo_soul")
    generate.add_argument("--tempo", type=float, default=84.0)
    generate.add_argument("--key", default="C")
    generate.add_argument("--mode", default="natural_minor")
    generate.add_argument("--bars", type=int, default=32)
    generate.add_argument("--seed", type=int, default=20261220)
    generate.add_argument("--time-signature", default="4/4")
    generate.add_argument("--swing", type=float, default=.56)
    generate.add_argument("--syncopation", type=float, default=.55)
    generate.add_argument("--harmonic-complexity", type=float, default=.65)
    generate.add_argument("--melody-density", type=float, default=.55)
    generate.add_argument("--pitch-model")
    generate.add_argument("--interval-model")
    generate.add_argument("--output", required=True)
    evaluate = compose_sub.add_parser("evaluate", help="inspect MIDI structure and compute descriptive metrics")
    evaluate.add_argument("--input", required=True)
    evaluate.add_argument("--report")
    inspect = compose_sub.add_parser("inspect", help="inspect MIDI tracks and events")
    inspect.add_argument("--input", required=True)
    train = compose_sub.add_parser("train", help="train local pitch and interval Markov models from MIDI files")
    train.add_argument("--input", required=True)
    train.add_argument("--output", required=True)
    train.add_argument("--order", type=int, default=2)
    train.add_argument("--alpha", type=float, default=.1)
    models = compose_sub.add_parser("models", help="validate and inspect a saved JSON Markov model")
    models.add_argument("--input", required=True)
    continuous = compose_sub.add_parser("continuous", help="generate deterministic continuous-composition segments")
    continuous.add_argument("--style", choices=("rnb","neo_soul","soul","jazz","pop","ambient"), default="neo_soul")
    continuous.add_argument("--tempo", type=float, default=84.0)
    continuous.add_argument("--key", default="C")
    continuous.add_argument("--mode", default="natural_minor")
    continuous.add_argument("--seed", type=int, default=20261220)
    continuous.add_argument("--time-signature", default="4/4")
    continuous.add_argument("--segment-bars", type=int, default=8)
    continuous.add_argument("--segments", type=int, default=1)
    continuous.add_argument("--max-events-per-segment", type=int, default=100000)
    continuous.add_argument("--rhythm-model")
    continuous.add_argument("--duration-model")
    continuous.add_argument("--harmonic-substitution-probability", type=float, default=0.0)
    continuous.add_argument("--enable-voice-leading", action="store_true")
    continuous.add_argument("--state")
    continuous.add_argument("--output", required=True)
    checkpoint = compose_sub.add_parser("checkpoint", help="validate and atomically rewrite a composition checkpoint")
    checkpoint.add_argument("--state", required=True)
    resume = compose_sub.add_parser("resume", help="resume a composition from a JSON checkpoint")
    resume.add_argument("--state", required=True)
    resume.add_argument("--segments", type=int, default=16)
    resume.add_argument("--segment-bars", type=int, default=8)
    resume.add_argument("--output", required=True)
    resume.add_argument("--rhythm-model")
    resume.add_argument("--duration-model")
    resume.add_argument("--harmonic-substitution-probability", type=float)
    resume.add_argument("--enable-voice-leading", action="store_true", default=None)
    inspect_state = compose_sub.add_parser("inspect-state", help="inspect a composition checkpoint without exposing RNG internals")
    inspect_state.add_argument("--state", required=True)
    for command_name in ("progression", "melody", "bass", "drums", "arrangement"):
        command = compose_sub.add_parser(command_name, help=f"generate and inspect the {command_name} layer")
        command.add_argument("--style", choices=("rnb","neo_soul","soul","jazz","pop","ambient"), default="neo_soul")
        command.add_argument("--tempo", type=float, default=84.0)
        command.add_argument("--key", default="C")
        command.add_argument("--mode", default="natural_minor")
        command.add_argument("--bars", type=int, default=32)
        command.add_argument("--seed", type=int, default=20261220)
        command.add_argument("--time-signature", default="4/4")
        command.add_argument("--swing", type=float, default=.56)
        command.add_argument("--syncopation", type=float, default=.55)
        command.add_argument("--harmonic-complexity", type=float, default=.65)
        command.add_argument("--melody-density", type=float, default=.55)
        command.add_argument("--pitch-model")
        command.add_argument("--interval-model")

    args = parser.parse_args()
    if args.command == "compose":
        if args.compose_command == "continuous":
            try:
                numerator, denominator = (int(x) for x in args.time_signature.split("/", 1))
            except (ValueError, AttributeError):
                parser.error("--time-signature must be N/D, such as 4/4")
            if args.segments < 1 or args.segment_bars < 1 or args.segments * args.segment_bars > 512:
                parser.error("--segments and --segment-bars must produce between 1 and 512 bars")
            config = CompositionConfig(
                bars=args.segments * args.segment_bars, tempo=args.tempo, key=args.key,
                mode=args.mode, style=args.style, seed=args.seed, numerator=numerator,
                denominator=denominator)
            rhythm_model = RhythmModel.load(args.rhythm_model) if args.rhythm_model else None
            duration_model = DurationModel.load(args.duration_model) if args.duration_model else None
            engine = ContinuousComposer(
                config, segment_bars=args.segment_bars,
                max_events_per_segment=args.max_events_per_segment,
                rhythm_model=rhythm_model, duration_model=duration_model,
                harmonic_substitution_probability=args.harmonic_substitution_probability,
                enable_voice_leading=args.enable_voice_leading)
            song = engine.generate_finite(args.segments * args.segment_bars)
            output = write_midi(song, args.output)
            state_path = args.state or (args.output + ".state.json")
            engine.checkpoint(state_path)
            validation = validate_midi(output, expected_tracks=len(song.tracks))
            _json({"output": str(output), "state": state_path, "bars": args.segments * args.segment_bars,
                   "segments": args.segments, "tracks": len(song.tracks), "chords": len(song.chords),
                   "validation": validation, "current_tick": engine.state.current_tick,
                   "current_bar": engine.state.current_bar, "provenance": song.provenance})
            return 0
        if args.compose_command == "checkpoint":
            state = CompositionState.load_state(args.state)
            state.checkpoint(args.state)
            _json({"state": args.state, "valid": True, "schema": state.schema,
                   "current_tick": state.current_tick, "current_bar": state.current_bar,
                   "random_state_restored": bool(state.rng_state)})
            return 0
        if args.compose_command == "inspect-state":
            state = CompositionState.load_state(args.state)
            _json({"schema": state.schema, "master_seed": state.master_seed,
                   "current_tick": state.current_tick, "current_bar": state.current_bar,
                   "current_section": state.current_section, "current_chord": state.current_chord,
                   "current_key": state.current_key, "current_mode": state.current_mode,
                   "current_tempo": state.current_tempo, "markov_model_ids": state.markov_model_ids,
                   "active_motifs": len(state.active_motifs), "instrument_states": state.instrument_states,
                   "pending_events": len(state.pending_events),
                   "configuration_sha256": state.arrangement_state.get("config_sha256")})
            return 0
        if args.compose_command == "resume":
            state = CompositionState.load_state(args.state)
            config_data = state.arrangement_state.get("config")
            if not isinstance(config_data, dict):
                parser.error("checkpoint does not contain a resumable composition configuration")
            try:
                config = CompositionConfig(**config_data)
            except (TypeError, ValueError) as exc:
                parser.error(f"checkpoint configuration is invalid: {exc}")
            if args.segments < 1 or args.segment_bars < 1 or args.segments * args.segment_bars > 512:
                parser.error("--segments and --segment-bars must produce between 1 and 512 bars")
            rhythm_model = RhythmModel.load(args.rhythm_model) if args.rhythm_model else None
            duration_model = DurationModel.load(args.duration_model) if args.duration_model else None
            harmonic_probability = (
                args.harmonic_substitution_probability
                if args.harmonic_substitution_probability is not None
                else state.arrangement_state.get("harmonic_substitution_probability", 0.0)
            )
            voice_leading = (
                args.enable_voice_leading
                if args.enable_voice_leading is not None
                else state.arrangement_state.get("enable_voice_leading", False)
            )
            engine = ContinuousComposer.resume_from_checkpoint(
                config, args.state, segment_bars=args.segment_bars,
                rhythm_model=rhythm_model, duration_model=duration_model,
                harmonic_substitution_probability=harmonic_probability,
                enable_voice_leading=voice_leading)
            song = engine.generate_finite(args.segments * args.segment_bars)
            output = write_midi(song, args.output)
            engine.checkpoint(args.state)
            validation = validate_midi(output, expected_tracks=len(song.tracks))
            _json({"output": str(output), "state": args.state,
                   "bars_generated": args.segments * args.segment_bars,
                   "start_tick": song.sections[0].start_bar * config.ticks_per_bar if song.sections else state.current_tick,
                   "end_tick": engine.state.current_tick, "validation": validation,
                   "current_bar": engine.state.current_bar})
            return 0
        if args.compose_command == "generate":
            try:
                numerator, denominator = (int(x) for x in args.time_signature.split("/", 1))
            except (ValueError, AttributeError):
                parser.error("--time-signature must be N/D, such as 4/4")
            config = CompositionConfig(
                bars=args.bars, tempo=args.tempo, key=args.key, mode=args.mode,
                style=args.style, seed=args.seed, numerator=numerator, denominator=denominator,
                swing=args.swing, syncopation=args.syncopation,
                harmonic_complexity=args.harmonic_complexity, melody_density=args.melody_density)
            pitch_model = load_model(args.pitch_model) if args.pitch_model else None
            interval_model = load_model(args.interval_model) if args.interval_model else None
            song = Composer(config, pitch_model=pitch_model, interval_model=interval_model).generate()
            output = write_midi(song, args.output)
            validation = validate_midi(output, expected_tracks=len(song.tracks))
            _json({"output": str(output), "song_sha256": song.digest(),
                   "seed": song.seed, "tracks": len(song.tracks),
                   "sections": len(song.sections), "chords": len(song.chords),
                   "validation": validation, "provenance": song.provenance})
            return 0
        if args.compose_command in ("evaluate", "inspect"):
            parsed = read_midi(args.input)
            tracks = midi_notes(parsed)
            report = {"format": parsed.format, "ticks_per_quarter": parsed.ticks_per_quarter,
                      "track_count": len(parsed.tracks), "note_track_count": len(tracks),
                      "note_count": sum(len(t.notes) for t in tracks),
                      "tracks": [{"name": t.name, "channel": t.channel, "program": t.program,
                                  "notes": len(t.notes)} for t in tracks],
                      "duration_ticks": max((n.start+n.duration for t in tracks for n in t.notes), default=0),
                      "interpretation": "Descriptive MIDI structure metrics; not a subjective music-quality score."}
            if args.compose_command == "evaluate" and args.report:
                Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")
            _json(report)
            return 0
        if args.compose_command == "train":
            records, corpus = ingest_midi_directory(args.input)
            pitch = train_pitch_model(records, order=args.order, alpha=args.alpha)
            interval = train_interval_model(records, order=args.order, alpha=args.alpha)
            target = Path(args.output)
            target.mkdir(parents=True, exist_ok=True)
            save_model(pitch, target / "pitch-model.json")
            save_model(interval, target / "interval-model.json")
            _json({"corpus": {"files_seen": corpus.files_seen, "files_loaded": corpus.files_loaded,
                              "files_rejected": corpus.files_rejected, "note_count": corpus.note_count,
                              "warnings": list(corpus.warnings), "source_hashes": list(corpus.source_hashes)},
                   "models": ["pitch-model.json", "interval-model.json"]})
            return 0
        if args.compose_command == "models":
            model = load_model(args.input)
            _json({"schema": "smm.markov.v1", "order": model.order, "alpha": model.alpha,
                   "vocabulary_size": len(model.vocabulary), "context_count": len(model.counts)})
            return 0
        if args.compose_command in ("progression", "melody", "bass", "drums", "arrangement"):
            try:
                numerator, denominator = (int(x) for x in args.time_signature.split("/", 1))
            except (ValueError, AttributeError):
                parser.error("--time-signature must be N/D, such as 4/4")
            config = CompositionConfig(
                bars=args.bars, tempo=args.tempo, key=args.key, mode=args.mode,
                style=args.style, seed=args.seed, numerator=numerator, denominator=denominator,
                swing=args.swing, syncopation=args.syncopation,
                harmonic_complexity=args.harmonic_complexity, melody_density=args.melody_density)
            pitch_model = load_model(args.pitch_model) if args.pitch_model else None
            interval_model = load_model(args.interval_model) if args.interval_model else None
            song = Composer(config, pitch_model=pitch_model, interval_model=interval_model).generate()
            if args.compose_command == "progression":
                payload = {"chords": [vars(item) for item in song.chords]}
            elif args.compose_command == "arrangement":
                payload = {"sections": [vars(item) for item in song.sections]}
            else:
                track_index = {"melody": 0, "bass": 1, "drums": 3}[args.compose_command]
                payload = {"track": song.tracks[track_index].name,
                           "notes": [vars(item) for item in song.tracks[track_index].notes]}
            payload["seed"] = song.seed
            payload["provenance"] = song.provenance
            _json(payload)
            return 0
    if args.command == "compile":
        data = json.loads(Path(args.project_json).read_text(encoding="utf-8"))
        output = json.dumps(compile_prompt(ProjectSpec.from_dict(data)).to_dict(),
                            ensure_ascii=False, indent=2) + "\n"
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            print(output, end="")
        return 0
    if args.command == "inspect-wav":
        _json(inspect_wav(args.audio_file))
        return 0
    if args.command == "audio":
        audio = read_wav(args.input)
        if args.audio_command == "inspect":
            _json(inspect_audio(audio))
            return 0
        if args.audio_command == "analyze":
            _json({
                "audio": inspect_audio(audio),
                "silence_regions": detect_silence(
                    audio, threshold_dbfs=args.silence_threshold_dbfs),
                "frequency": frequency_analysis(audio, frame_size=args.frame_size),
                "spectrogram": spectrogram(
                    audio, frame_size=args.frame_size,
                    hop_size=max(1, args.frame_size // 4)),
                "dynamic_range": dynamic_range_db(audio),
            })
            return 0
        if args.audio_command == "process":
            if args.trim_start or args.trim_end is not None:
                audio = trim(audio, args.trim_start, args.trim_end)
            if args.channels is not None:
                audio = convert_channels(audio, args.channels)
            if args.sample_rate is not None:
                audio = resample(audio, args.sample_rate)
            if args.gain_db:
                audio = gain(audio, args.gain_db)
            if args.normalize_peak_dbfs is not None:
                audio = normalize_peak(audio, args.normalize_peak_dbfs)
            if args.fade_in or args.fade_out:
                audio = fade(audio, fade_in_seconds=args.fade_in,
                             fade_out_seconds=args.fade_out)
            if args.eq_mode is not None:
                if args.eq_cutoff_hz is None:
                    parser.error("--eq-mode requires --eq-cutoff-hz")
                audio = equalize_one_pole(
                    audio, cutoff_hz=args.eq_cutoff_hz, mode=args.eq_mode)
            path = write_wav(audio, args.output, sample_width=args.sample_width)
            _json({"output": str(path), "audio": inspect_audio(audio),
                   "sample_width_bytes": args.sample_width})
            return 0
    if args.command == "music":
        audio = read_wav(args.input)
        if args.music_command == "analyze":
            _json(analyze_music(audio))
            return 0
        if args.music_command == "tempo":
            _json(estimate_tempo(audio, min_bpm=args.min_bpm, max_bpm=args.max_bpm))
            return 0
        if args.music_command == "beats":
            _json(track_beats(audio, min_bpm=args.min_bpm, max_bpm=args.max_bpm))
            return 0
        if args.music_command == "key":
            _json(estimate_key(audio))
            return 0
        if args.music_command in {"pitch", "notes"}:
            pitch = track_pitch(audio, frame_size=args.frame_size, hop_size=args.hop_size,
                                min_frequency=args.min_frequency,
                                max_frequency=args.max_frequency)
            _json(extract_notes(pitch) if args.music_command == "notes" else pitch)
            return 0
        if args.music_command == "chords":
            _json(estimate_chords(audio))
            return 0
        if args.music_command == "melody":
            _json(analyze_melody(audio))
            return 0
        if args.music_command == "structure":
            _json(analyze_structure(audio))
            return 0
        if args.music_command == "features":
            _json(audio_features(audio))
            return 0
        if args.music_command == "similarity":
            _json(compare_audio_features(audio, read_wav(args.target)))
            return 0
    if args.command == "verify-checkpoint":
        result = (verify_msd_musicnn_checkpoint(args.checkpoint, args.sha256)
                  if args.sha256 else verify_msd_musicnn_checkpoint(args.checkpoint))
        _json(result)
        return 0 if result["verified"] else 2
    if args.command == "doctor":
        report = discover_toolchains()
        _json(report)
        return 0 if report["python"]["supported"] else 2
    if args.command == "models":
        registry = load_registry(args.registry)
        if args.models_command == "list":
            _json({"schema": registry["schema"], "models": [
                {key: value for key, value in item.items()
                 if key not in {"expected_sha256"}}
                for item in registry["models"]
            ]})
            return 0
        if args.models_command == "verify":
            result = verify_model_file(registry, args.model_id, args.model_file)
            _json(result)
            return 0 if result["verified"] else 2
        if args.models_command == "train-rhythm":
            records, corpus = ingest_midi_directory(args.input)
            model = train_rhythm_model(records, order=args.order, alpha=args.alpha,
                                       grid_ticks=args.grid_ticks, style=args.style)
            model.save(args.output)
            _json({"output": args.output, "schema": "smm.rhythm-model.v1",
                   "fingerprint": model.fingerprint, "training_bars": model.training_bars,
                   "vocabulary_size": len(model.markov.vocabulary),
                   "transition_contexts": len(model.markov.counts),
                   "corpus": {"files_seen": corpus.files_seen, "files_loaded": corpus.files_loaded,
                              "files_rejected": corpus.files_rejected, "note_count": corpus.note_count,
                              "source_hashes": list(corpus.source_hashes)}})
            return 0
        if args.models_command == "train-duration":
            records, corpus = ingest_midi_directory(args.input)
            model = train_duration_model(records, grid_ticks=args.grid_ticks, alpha=args.alpha)
            model.save(args.output)
            _json({"output": args.output, "schema": "smm.duration-model.v1",
                   "fingerprint": model.fingerprint, "training_notes": model.training_notes,
                   "instruments": sorted(model.counts),
                   "corpus": {"files_seen": corpus.files_seen, "files_loaded": corpus.files_loaded,
                              "files_rejected": corpus.files_rejected, "note_count": corpus.note_count,
                              "source_hashes": list(corpus.source_hashes)}})
            return 0
        if args.models_command == "inspect-rhythm":
            model = RhythmModel.load(args.input)
            _json({"schema": "smm.rhythm-model.v1", "fingerprint": model.fingerprint,
                   "order": model.order, "alpha": model.alpha, "training_bars": model.training_bars,
                   "vocabulary_size": len(model.markov.vocabulary),
                   "transition_contexts": len(model.markov.counts), "style": model.style})
            return 0
        if args.models_command == "inspect-duration":
            model = DurationModel.load(args.input)
            _json({"schema": "smm.duration-model.v1", "fingerprint": model.fingerprint,
                   "training_notes": model.training_notes, "grid_ticks": model.grid_ticks,
                   "instruments": sorted(model.counts)})
            return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
