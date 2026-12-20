"""MIDI corpus ingestion and dependency-free model training."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib
from typing import Any

from .core import MarkovModel
from .midi import read_midi, midi_notes, MAX_MIDI_BYTES

@dataclass(frozen=True)
class CorpusReport:
    files_seen: int
    files_loaded: int
    files_rejected: int
    note_count: int
    warnings: tuple[str,...]
    source_hashes: tuple[dict[str,str],...]

def ingest_midi_directory(directory: str | Path, *, max_files: int = 10000) -> tuple[list[dict[str,Any]],CorpusReport]:
    root=Path(directory)
    if root.is_symlink() or not root.is_dir(): raise ValueError("corpus path must be a directory and not a symlink")
    files=sorted(p for p in root.rglob("*") if p.suffix.lower() in (".mid",".midi"))
    if len(files)>max_files: raise ValueError("corpus contains more MIDI files than the configured limit")
    records=[]; warnings=[]; hashes=[]; rejected=0; note_count=0
    for path in files:
        try:
            if path.is_symlink() or not path.is_file(): raise ValueError("not a regular file")
            if path.stat().st_size>MAX_MIDI_BYTES: raise ValueError("file exceeds MIDI size limit")
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            parsed=read_midi(path); tracks=midi_notes(parsed)
            sequences=[]
            for track in tracks:
                notes=sorted(track.notes,key=lambda n:(n.start,n.pitch))
                if notes:
                    pitches=[n.pitch for n in notes]
                    intervals=[b-a for a,b in zip(pitches,pitches[1:])]
                    durations=[n.duration for n in notes]
                    onsets=[n.start%(parsed.ticks_per_quarter*4) for n in notes]
                    sequences.append({"track":track.name,"channel":track.channel,"program":track.program,
                                      "pitches":pitches,"intervals":intervals,"durations":durations,
                                      "onsets":onsets})
                    note_count+=len(notes)
            records.append({"path":path.name,"sha256":digest,"ticks_per_quarter":parsed.ticks_per_quarter,
                            "sequences":sequences})
            hashes.append({"path":path.name,"sha256":digest})
        except (OSError,ValueError) as exc:
            rejected+=1; warnings.append(f"{path.name}: {exc}")
    report=CorpusReport(len(files),len(records),rejected,note_count,tuple(warnings),tuple(hashes))
    return records,report

def train_pitch_model(records: list[dict[str,Any]], *, order: int = 2, alpha: float = .1) -> MarkovModel:
    sequences=[seq["pitches"] for record in records for seq in record["sequences"] if seq["pitches"]]
    if not sequences: raise ValueError("no note sequences available for training")
    return MarkovModel(order,alpha).train(sequences)

def train_interval_model(records: list[dict[str,Any]], *, order: int = 2, alpha: float = .1) -> MarkovModel:
    sequences=[seq["intervals"] for record in records for seq in record["sequences"] if seq["intervals"]]
    if not sequences: raise ValueError("no interval sequences available for training")
    return MarkovModel(order,alpha).train(sequences)

def save_model(model: MarkovModel, path: str | Path) -> Path:
    import json
    target=Path(path)
    if target.exists() or target.is_symlink(): raise FileExistsError("refusing to overwrite model file")
    target.write_text(json.dumps(model.to_dict(),sort_keys=True,separators=(",",":")),encoding="utf-8")
    return target

def load_model(path: str | Path, *, max_bytes: int = 16*1024*1024) -> MarkovModel:
    import json
    target=Path(path)
    if target.is_symlink() or not target.is_file() or target.stat().st_size>max_bytes:
        raise ValueError("model must be a bounded regular non-symlink file")
    return MarkovModel.from_dict(json.loads(target.read_text(encoding="utf-8")))
