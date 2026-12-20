"""Offline-first symbolic composition core (SMM-02-R2-C).

All time is integer ticks. The module uses only the Python standard library.
The generator is deterministic for a fixed configuration and engine version.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
import random
from typing import Any, Iterable, Sequence

TICKS_PER_QUARTER = 960
SCHEMA_VERSION = "smm.song.v1"
ENGINE_VERSION = "0.2.0"
PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MODES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "natural_minor": (0, 2, 3, 5, 7, 8, 10),
    "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
    "melodic_minor": (0, 2, 3, 5, 7, 9, 11),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "locrian": (0, 1, 3, 5, 6, 8, 10),
    "minor_pentatonic": (0, 3, 5, 7, 10),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "blues": (0, 3, 5, 6, 7, 10),
}
CHORDS = {
    "maj": (0, 4, 7), "min": (0, 3, 7), "dim": (0, 3, 6),
    "aug": (0, 4, 8), "sus2": (0, 2, 7), "sus4": (0, 5, 7),
    "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11),
    "min7": (0, 3, 7, 10), "min9": (0, 3, 7, 10, 14),
    "maj9": (0, 4, 7, 11, 14), "9": (0, 4, 7, 10, 14),
    "11": (0, 4, 7, 10, 14, 17), "13": (0, 4, 7, 10, 14, 21),
    "m7b5": (0, 3, 6, 10), "dim7": (0, 3, 6, 9),
}

def _integer(value: Any, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in [{low}, {high}]")
    return value

def midi_to_hz(note: int) -> float:
    _integer(note, "MIDI note", 0, 127)
    return 440.0 * (2.0 ** ((note - 69) / 12.0))

def parse_key(key: str) -> int:
    if not isinstance(key, str) or not key.strip():
        raise ValueError("key must be a note name")
    names = {name: i for i, name in enumerate(PITCH_NAMES)}
    names.update({"Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10,
                  "B#": 0, "Cb": 11, "E#": 5, "Fb": 4})
    token = key.strip()
    if token not in names:
        raise ValueError(f"unsupported key spelling: {key}")
    return names[token]

def scale_pitches(key_pc: int, mode: str) -> tuple[int, ...]:
    _integer(key_pc, "key_pc", 0, 11)
    if mode not in MODES:
        raise ValueError(f"unsupported mode: {mode}")
    return tuple((key_pc + step) % 12 for step in MODES[mode])

@dataclass(frozen=True)
class NoteEvent:
    start: int
    duration: int
    pitch: int
    velocity: int = 90
    channel: int = 0
    instrument: str = "piano"
    articulation: str = "normal"
    section: str = ""
    def __post_init__(self):
        _integer(self.start, "start", 0, 2**53)
        _integer(self.duration, "duration", 1, 2**31)
        _integer(self.pitch, "pitch", 0, 127)
        _integer(self.velocity, "velocity", 1, 127)
        _integer(self.channel, "channel", 0, 15)

@dataclass(frozen=True)
class ChordEvent:
    start: int
    duration: int
    root_pc: int
    quality: str
    symbol: str
    section: str = ""
    def __post_init__(self):
        _integer(self.start, "start", 0, 2**53)
        _integer(self.duration, "duration", 1, 2**31)
        _integer(self.root_pc, "root_pc", 0, 11)
        if self.quality not in CHORDS:
            raise ValueError(f"unsupported chord quality: {self.quality}")

@dataclass(frozen=True)
class TempoEvent:
    tick: int
    bpm: float
    def __post_init__(self):
        _integer(self.tick, "tick", 0, 2**53)
        if not math.isfinite(self.bpm) or not 20 <= self.bpm <= 300:
            raise ValueError("tempo must be finite and between 20 and 300 BPM")

@dataclass(frozen=True)
class TimeSignatureEvent:
    tick: int
    numerator: int
    denominator: int
    def __post_init__(self):
        _integer(self.tick, "tick", 0, 2**53)
        _integer(self.numerator, "numerator", 1, 32)
        if self.denominator not in (1, 2, 4, 8, 16, 32):
            raise ValueError("unsupported time-signature denominator")

@dataclass(frozen=True)
class ProgramEvent:
    tick: int
    program: int
    channel: int = 0
    def __post_init__(self):
        _integer(self.tick, "tick", 0, 2**53)
        _integer(self.program, "program", 0, 127)
        _integer(self.channel, "channel", 0, 15)

@dataclass(frozen=True)
class Section:
    name: str
    start_bar: int
    bars: int
    energy: float
    density: float
    def __post_init__(self):
        if not self.name or self.start_bar < 0 or self.bars < 1:
            raise ValueError("section name, start_bar and bars are invalid")
        if not (0 <= self.energy <= 1 and 0 <= self.density <= 1):
            raise ValueError("section energy and density must be within [0, 1]")

@dataclass(frozen=True)
class Track:
    name: str
    channel: int
    program: int
    notes: tuple[NoteEvent, ...] = ()
    def __post_init__(self):
        if not self.name:
            raise ValueError("track name is required")
        _integer(self.channel, "channel", 0, 15)
        _integer(self.program, "program", 0, 127)
        if any(n.channel != self.channel for n in self.notes):
            raise ValueError("all notes must use the track channel")


@dataclass(frozen=True)
class KeySignatureEvent:
    """MIDI-representable tonal metadata; full mode remains in composition provenance."""
    tick: int
    key: str
    mode: str

    def __post_init__(self):
        _integer(self.tick, "key-signature tick", 0, 2**53)
        parse_key(self.key)
        if self.mode not in MODES:
            raise ValueError("unsupported key-signature mode")

@dataclass(frozen=True)
class Song:
    title: str
    ticks_per_quarter: int
    tempo_map: tuple[TempoEvent, ...]
    time_signatures: tuple[TimeSignatureEvent, ...]
    key: str
    mode: str
    sections: tuple[Section, ...]
    chords: tuple[ChordEvent, ...]
    tracks: tuple[Track, ...]
    seed: int
    provenance: dict[str, Any] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION
    key_signatures: tuple[KeySignatureEvent, ...] = ()
    def __post_init__(self):
        _integer(self.ticks_per_quarter, "ticks_per_quarter", 24, 9600)
        _integer(self.seed, "seed", 0, 2**63 - 1)
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError("unsupported song schema version")
        if self.mode not in MODES:
            raise ValueError("unsupported song mode")
        if not self.tracks:
            raise ValueError("song must contain at least one track")
        if any(not isinstance(event, KeySignatureEvent) for event in self.key_signatures):
            raise ValueError("key_signatures must contain KeySignatureEvent records")
        if tuple(sorted(self.key_signatures, key=lambda event: event.tick)) != self.key_signatures:
            raise ValueError("key-signature events must be ordered by tick")
        for track in self.tracks:
            for note in track.notes:
                if note.start + note.duration > 2**53:
                    raise ValueError("note end exceeds supported tick range")
        for left, right in zip(self.sections, self.sections[1:]):
            if right.start_bar < left.start_bar + left.bars:
                raise ValueError("sections overlap or are out of order")
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
    def canonical_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    def digest(self) -> str:
        payload = self.to_dict()
        provenance = dict(payload.get("provenance", {}))
        provenance.pop("generated_at_utc", None)
        payload["provenance"] = provenance
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

class MarkovModel:
    """Variable-order transition model with additive smoothing and backoff."""
    def __init__(self, order: int = 1, alpha: float = 0.1):
        _integer(order, "order", 1, 8)
        if not math.isfinite(alpha) or alpha < 0:
            raise ValueError("alpha must be finite and non-negative")
        self.order, self.alpha = order, alpha
        self.vocabulary: tuple[Any, ...] = ()
        self.counts: dict[tuple[Any, ...], dict[Any, int]] = {}
    def train(self, sequences: Iterable[Sequence[Any]]) -> "MarkovModel":
        counts: dict[tuple[Any, ...], dict[Any, int]] = {}
        vocab: list[Any] = []
        seen = set()
        for sequence in sequences:
            seq = tuple(sequence)
            for item in seq:
                try: hash(item)
                except TypeError as exc: raise ValueError("Markov states must be hashable") from exc
                if item not in seen: seen.add(item); vocab.append(item)
            for index in range(1, len(seq)):
                for order in range(1, min(self.order, index) + 1):
                    context = seq[index-order:index]
                    row = counts.setdefault(context, {})
                    row[seq[index]] = row.get(seq[index], 0) + 1
        self.vocabulary = tuple(vocab)
        self.counts = counts
        return self
    def probabilities(self, context: Sequence[Any], temperature: float = 1.0) -> tuple[tuple[Any, float], ...]:
        if not math.isfinite(temperature) or temperature <= 0:
            raise ValueError("temperature must be positive and finite")
        if not self.vocabulary:
            raise ValueError("cannot sample an empty Markov model")
        ctx = tuple(context[-self.order:])
        row = None
        for order in range(min(len(ctx), self.order), 0, -1):
            row = self.counts.get(ctx[-order:])
            if row: break
        if not row:
            row = {state: 1 for state in self.vocabulary}
        weights = [float(row.get(state, 0)) + self.alpha for state in self.vocabulary]
        if not any(weights):
            weights = [1.0] * len(weights)
        if temperature != 1.0:
            weights = [0.0 if w == 0 else math.exp(max(-700.0, min(700.0, math.log(w) / temperature)))
                       for w in weights]
        total = math.fsum(weights)
        return tuple((state, weight / total) for state, weight in zip(self.vocabulary, weights))
    def sample(self, context: Sequence[Any], rng: random.Random, temperature: float = 1.0) -> Any:
        options = self.probabilities(context, temperature)
        draw, cumulative = rng.random(), 0.0
        for state, probability in options:
            cumulative += probability
            if draw < cumulative: return state
        return options[-1][0]
    def to_dict(self) -> dict[str, Any]:
        return {"schema":"smm.markov.v1","order":self.order,"alpha":self.alpha,
                "vocabulary":list(self.vocabulary),
                "counts":[{"context":list(k),"next":[[state,count] for state,count in v.items()]} for k,v in sorted(self.counts.items(),key=lambda x:repr(x[0]))]}
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MarkovModel":
        if not isinstance(data, dict) or data.get("schema") != "smm.markov.v1":
            raise ValueError("invalid Markov model schema")
        model=cls(data["order"],data["alpha"])
        vocab=data["vocabulary"]
        if not isinstance(vocab,list) or len(vocab)>100000: raise ValueError("invalid vocabulary")
        if len(set(map(repr,vocab))) != len(vocab): raise ValueError("duplicate vocabulary state")
        model.vocabulary=tuple(vocab)
        rows={}
        for item in data["counts"]:
            context=tuple(item["context"]); pairs=item["next"]
            if not 1 <= len(context) <= model.order or not isinstance(pairs,list): raise ValueError("invalid transition row")
            row={}
            for pair in pairs:
                if not isinstance(pair,list) or len(pair)!=2: raise ValueError("invalid transition pair")
                state,count=pair
                if state not in model.vocabulary or isinstance(count,bool) or not isinstance(count,int) or count<0:
                    raise ValueError("invalid transition counts")
                row[state]=count
            rows[context]=row
        model.counts=rows
        return model

@dataclass(frozen=True)
class CompositionConfig:
    bars: int = 32
    tempo: float = 84.0
    key: str = "C"
    mode: str = "natural_minor"
    style: str = "neo_soul"
    seed: int = 20261220
    numerator: int = 4
    denominator: int = 4
    swing: float = 0.56
    syncopation: float = 0.55
    harmonic_complexity: float = 0.65
    melody_density: float = 0.55
    humanization: float = 0.0
    def __post_init__(self):
        _integer(self.bars,"bars",1,512)
        _integer(self.seed,"seed",0,2**63-1)
        _integer(self.numerator,"numerator",1,32)
        if self.denominator not in (2,4,8,16): raise ValueError("denominator must be 2, 4, 8 or 16")
        if not math.isfinite(self.tempo) or not 40 <= self.tempo <= 220: raise ValueError("tempo must be 40..220 BPM")
        if self.mode not in MODES: raise ValueError(f"unsupported mode: {self.mode}")
        if self.style not in ("rnb","neo_soul","soul","jazz","pop","ambient"): raise ValueError("unsupported style")
        for name in ("swing","syncopation","harmonic_complexity","melody_density","humanization"):
            value=getattr(self,name)
            if not math.isfinite(value) or not 0 <= value <= 1: raise ValueError(f"{name} must be in [0, 1]")
    @property
    def ticks_per_bar(self) -> int:
        return TICKS_PER_QUARTER * self.numerator * 4 // self.denominator

class Composer:
    """Hierarchical, deterministic symbolic song composer."""
    def __init__(self, config: CompositionConfig, *, pitch_model: MarkovModel | None = None,
                 interval_model: MarkovModel | None = None):
        self.config=config
        self.root=parse_key(config.key)
        self.scale=scale_pitches(self.root,config.mode)
        self._rng=random.Random(config.seed)
        self.pitch_model=pitch_model
        self.interval_model=interval_model
        self.model_hashes={}
        for label,model in (("pitch",pitch_model),("interval",interval_model)):
            if model is not None:
                raw=json.dumps(model.to_dict(),sort_keys=True,separators=(",",":")).encode("utf-8")
                self.model_hashes[label]=hashlib.sha256(raw).hexdigest()
    def _sections(self) -> tuple[Section,...]:
        c=self.config
        templates=[("intro",4,.25,.30),("verse",8,.48,.45),("chorus",8,.88,.72),
                   ("verse",8,.50,.48),("chorus",8,.92,.78),("bridge",4,.62,.52),
                   ("final_chorus",8,1.0,.85),("outro",4,.28,.25)]
        sections=[]; cursor=0
        for name,bars,energy,density in templates:
            if cursor>=c.bars: break
            take=min(bars,c.bars-cursor)
            sections.append(Section(name,cursor,take,energy,density)); cursor+=take
        if cursor<c.bars:
            sections.append(Section("vamp",cursor,c.bars-cursor,.72,.65))
        return tuple(sections)
    def _quality(self, degree: int) -> str:
        c=self.config
        minor = c.mode in ("natural_minor","harmonic_minor","melodic_minor","dorian","phrygian","locrian")
        if c.style == "pop":
            choices=("min","dim","maj","min","maj","maj","dim") if minor else ("maj","min","min","maj","maj","min","dim")
        elif c.style == "ambient":
            choices=("min9","sus2","maj9","sus4","min9","maj9","sus2")
        elif c.style == "jazz":
            choices=("min9","9","maj9","13","min9","maj9","m7b5")
        elif minor:
            choices=("min7","min9","maj7","7","min7","maj9","m7b5")
        else:
            choices=("maj7","min7","min7","maj7","7","min7","m7b5")
        if c.harmonic_complexity < .3:
            choices=tuple("min" if q.startswith("min") else "maj" if q.startswith("maj") else q
                          for q in choices)
        return choices[degree % 7]
    def _progression(self, section: Section, rng: random.Random) -> list[ChordEvent]:
        c=self.config; tpb=c.ticks_per_bar
        # A functional but non-fixed walk over scale degrees; cadence is section-conditioned.
        transitions={
            0:(0,3,4,5),1:(3,4,5,0),2:(5,3,0,4),3:(0,4,5,1),
            4:(0,5,3,1),5:(3,4,0,2),6:(4,0,2,5)}
        degree=0 if section.name in ("intro","outro") else rng.choice((0,3,5))
        result=[]
        for bar in range(section.start_bar,section.start_bar+section.bars):
            if bar==section.start_bar+section.bars-1 and section.name in ("chorus","final_chorus","outro"):
                degree=0
            scale_degree=self.scale[degree % len(self.scale)]
            root=(self.root+scale_degree)%12
            quality=self._quality(degree)
            symbol=PITCH_NAMES[root]+quality
            result.append(ChordEvent(bar*tpb,tpb,root,quality,symbol,section.name))
            degree=rng.choice(transitions[degree % 7])
        return result
    def _voice(self, chord: ChordEvent, low: int, high: int) -> tuple[int,...]:
        pcs=tuple((chord.root_pc+x)%12 for x in CHORDS[chord.quality])
        candidates=[]
        for pitch in range(low,high+1):
            if pitch%12 in pcs: candidates.append(pitch)
        # Keep a compact ascending voicing, root position with octave/register constraints.
        chosen=[]
        for pc in pcs:
            opts=[p for p in candidates if p%12==pc and (not chosen or p>chosen[-1])]
            if opts: chosen.append(min(opts,key=lambda p:abs(p-(60+pc-chord.root_pc))))
        return tuple(chosen or candidates[:3])
    def _generate_melody(self, chords: Sequence[ChordEvent], sections: Sequence[Section], rng: random.Random) -> tuple[NoteEvent,...]:
        c=self.config; tpb=c.ticks_per_bar; beat= TICKS_PER_QUARTER*4//c.denominator
        notes=[]; last=72; motif=[]; history_pitches=[last]; history_intervals=[]
        for chord in chords:
            section=next(s for s in sections if s.name==chord.section and s.start_bar*tpb <= chord.start < (s.start_bar+s.bars)*tpb)
            steps= max(1, round(c.numerator*2*c.melody_density))
            grid=tpb//max(1,c.numerator*2)
            for step in range(c.numerator*2):
                if rng.random()>min(.95,section.density*c.melody_density*1.8): continue
                start=chord.start+step*grid
                if step % 2 and c.style in ("neo_soul","rnb","jazz") and rng.random()<c.syncopation*.35:
                    start += grid//4
                tones=[(chord.root_pc+x)%12 for x in CHORDS[chord.quality]]
                chord_bias={"neo_soul":.78,"rnb":.72,"soul":.68,"jazz":.74,"pop":.58,"ambient":.62}[c.style]
                pool=tones if rng.random()<chord_bias else list(self.scale)
                target=rng.choice(pool)
                candidates=[p for p in range(60,85) if p%12==target and abs(p-last)<=7]
                if not candidates: candidates=[p for p in range(60,85) if p%12==target]
                pitch=min(candidates,key=lambda p:abs(p-last))
                if self.interval_model is not None:
                    sampled_interval=self.interval_model.sample(history_intervals,rng)
                    proposed=last+sampled_interval if isinstance(sampled_interval,int) else last
                    if -12 <= sampled_interval <= 12 and proposed in candidates:
                        pitch=proposed
                elif self.pitch_model is not None:
                    sampled_pitch=self.pitch_model.sample(history_pitches,rng)
                    if isinstance(sampled_pitch,int) and sampled_pitch in candidates:
                        pitch=sampled_pitch
                duration=max(60,grid*rng.choice((1,1,2)))
                if start+duration>chord.start+chord.duration: duration=chord.start+chord.duration-start
                velocity=max(48,min(112,78+round(section.energy*20)+rng.randint(-7,7)))
                notes.append(NoteEvent(start,duration,pitch,velocity,0,"lead",section=section.name))
                motif.append(pitch); history_intervals.append(pitch-last)
                history_pitches.append(pitch); last=pitch
        return tuple(notes)
    def _generate_bass(self, chords: Sequence[ChordEvent], rng: random.Random) -> tuple[NoteEvent,...]:
        c=self.config; tpb=c.ticks_per_bar; notes=[]
        for chord in chords:
            root=36+chord.root_pc
            fifth= root+7
            beat=TICKS_PER_QUARTER*4//c.denominator
            positions=[0,2*beat]
            if c.style in ("neo_soul","rnb") and c.syncopation>.35:
                positions=[0,beat+beat//2,2*beat,3*beat+beat//2]
            elif c.style=="jazz":
                positions=[i*beat for i in range(c.numerator)]
            elif c.style=="ambient":
                positions=[0]
            for i,pos in enumerate(positions):
                pitch=root if i%2==0 else fifth
                start=chord.start+min(pos,tpb-1)
                duration=min(beat, chord.start+tpb-start)
                notes.append(NoteEvent(start,duration,pitch,88+rng.randint(-8,8),1,"bass",section=chord.section))
        return tuple(notes)
    def _generate_drums(self, sections: Sequence[Section], rng: random.Random) -> tuple[NoteEvent,...]:
        c=self.config; tpb=c.ticks_per_bar; beat=TICKS_PER_QUARTER*4//c.denominator
        notes=[]
        for section in sections:
            for bar in range(section.start_bar,section.start_bar+section.bars):
                base=bar*tpb
                for beat_index in range(c.numerator):
                    pos=beat_index*beat
                    kick_probability={"neo_soul":.62,"rnb":.58,"soul":.52,"jazz":.48,"pop":.72,"ambient":.25}[c.style]
                    if beat_index==0 or (beat_index%2==0 and rng.random()<kick_probability):
                        notes.append(NoteEvent(base+pos,beat//2,36,92+rng.randint(-10,8),9,"drums",section=section.name))
                    if (beat_index in (1,3) and c.numerator==4) or (c.style=="jazz" and beat_index%2==1):
                        notes.append(NoteEvent(base+pos,beat//2,38,80+rng.randint(-8,8),9,"drums",section=section.name))
                subdivision=beat//2
                hat_density={"neo_soul":.95,"rnb":.88,"soul":.72,"jazz":.82,"pop":.78,"ambient":.38}[c.style]
                for index in range(c.numerator*2):
                    if rng.random()<hat_density*(1.0 if section.density>.5 else .72):
                        shift=round(subdivision*c.swing) if index%2 else 0
                        start=base+index*subdivision+shift
                        if start<base+tpb:
                            notes.append(NoteEvent(start, max(30,subdivision//2),42,
                                max(35,min(110,65+round(section.energy*18)+rng.randint(-12,12))),9,"drums",section=section.name))
        return tuple(sorted(notes,key=lambda n:(n.start,n.pitch)))
    def generate(self) -> Song:
        c=self.config; sections=self._sections()
        rng_h=random.Random(c.seed ^ 0x4841524D)
        rng_m=random.Random(c.seed ^ 0x4D454C4F)
        rng_b=random.Random(c.seed ^ 0x42415353)
        rng_d=random.Random(c.seed ^ 0x4452554D)
        chords=tuple(ch for section in sections for ch in self._progression(section,rng_h))
        melody=self._generate_melody(chords,sections,rng_m)
        bass=self._generate_bass(chords,rng_b)
        drums=self._generate_drums(sections,rng_d)
        piano=[]
        for chord in chords:
            pitches=self._voice(chord,48,79)
            for pitch in pitches:
                piano.append(NoteEvent(chord.start,TICKS_PER_QUARTER*2,pitch,68,2,"piano",section=chord.section))
        tracks=(
            Track("Lead",0,81,tuple(sorted(melody,key=lambda n:(n.start,n.pitch)))),
            Track("Bass",1,33,tuple(sorted(bass,key=lambda n:(n.start,n.pitch)))),
            Track("Piano",2,0,tuple(sorted(piano,key=lambda n:(n.start,n.pitch)))),
            Track("Drums",9,0,drums),
        )
        provenance={"engine":"Suno Music Maker symbolic composer","engine_version":ENGINE_VERSION,
                    "schema_version":SCHEMA_VERSION,"seed":c.seed,"style":c.style,
                    "parameters":asdict(c),
                    "model_ids":["builtin-functional-harmony-v1","builtin-groove-v1"]+
                        (["corpus-pitch-markov-v1"] if self.pitch_model is not None else [])+
                        (["corpus-interval-markov-v1"] if self.interval_model is not None else []),
                    "model_hashes":dict(self.model_hashes),"source_corpus":[],"generated_at_utc":datetime.now(timezone.utc).isoformat(),
                    "note":"Built-in procedural models; no external corpus or trained model was used."}
        return Song("Generated composition",TICKS_PER_QUARTER,
                    (TempoEvent(0,c.tempo),),
                    (TimeSignatureEvent(0,c.numerator,c.denominator),),
                    c.key,c.mode,sections,chords,tracks,c.seed,provenance)

def evaluate_song(song: Song) -> dict[str, Any]:
    all_notes=[n for track in song.tracks for n in track.notes]
    pitches=[n.pitch for n in all_notes]
    intervals=[b-a for a,b in zip(pitches,pitches[1:])]
    starts=[n.start for n in all_notes]
    duration=max((n.start+n.duration for n in all_notes),default=0)
    histogram={str(i):pitches.count(i) for i in sorted(set(pitches))}
    chord_tones=set()
    for chord in song.chords:
        chord_tones.update((chord.root_pc+x)%12 for x in CHORDS[chord.quality])
    chord_alignment=sum(1 for n in song.tracks[0].notes if n.pitch%12 in chord_tones)/max(1,len(song.tracks[0].notes))
    return {"metrics_schema":"smm.composition.metrics.v1","note_count":len(all_notes),
            "track_count":len(song.tracks),"duration_ticks":duration,
            "pitch_histogram":histogram,
            "mean_absolute_semitone_interval":sum(abs(x) for x in intervals)/len(intervals) if intervals else 0.0,
            "melody_chord_pitch_class_overlap":round(chord_alignment,6),
            "onset_density_per_bar":round(len(starts)/max(1,duration/(song.ticks_per_quarter*4)),6),
            "section_count":len(song.sections),
            "interpretation":"Descriptive symbolic metrics; not a subjective music-quality score."}
